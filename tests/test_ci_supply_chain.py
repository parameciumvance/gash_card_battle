"""CI 與映像檔的供應鏈設定(docker-deployment「CI 的權限與相依鎖定」,ci-supply-chain)。

靜態檢查:token 最小權限、action 釘 commit SHA、相依依 hash 安裝、映像檔釘 digest、Dependabot 涵蓋這些來源。
"""
import re
import tomllib
from pathlib import Path

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / ".github/workflows").glob("*.yml"))
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# ---------------------------------------------------------------- workflow

@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_workflow_declares_top_level_permissions(path):
    # 頂層權限:測試唯讀、部署預設不給(建置 job 自己打開);repo 預設也是唯讀,這裡再寫明
    text = path.read_text(encoding="utf-8")
    top = re.search(r"^permissions:(.*)$", text, re.M)
    assert top, f"{path.name} 沒有頂層 permissions"
    block = text[top.start():].split("\n\n", 1)[0]
    assert "write" not in block


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_actions_pinned_to_commit_sha(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*(?:-\s*)?uses:\s*(\S+)(.*)$", line)
        if not m or m.group(1).startswith("./"):
            continue
        ref = m.group(1).rsplit("@", 1)
        assert len(ref) == 2 and SHA_RE.match(ref[1]), f"{path.name}: {line.strip()} 不是 commit SHA"
        assert re.search(r"#\s*v\d+\.\d+\.\d+", m.group(2)), f"{path.name}: {line.strip()} 缺少版本號註解"


def test_only_build_job_can_write():
    deploy = read(".github/workflows/deploy.yml")
    assert re.search(r"^permissions: \{\}$", deploy, re.M)
    writes = re.findall(r"^\s+(\w+): write", deploy, re.M)
    assert sorted(writes) == ["contents", "packages"]                       # 只在 build-and-push


def test_ci_installs_from_hashed_lock():
    test = read(".github/workflows/test.yml")
    assert "pip install --require-hashes -r requirements-dev.lock" in test
    assert "pip install --no-deps --no-build-isolation -e ." in test
    assert 'pip install -e ".[dev]"' not in test


# ---------------------------------------------------------------- 全套測試與跳過重複測試(ci-faster-full-suite)

def jobs(rel: str) -> dict:
    return yaml.safe_load(read(rel))["jobs"]


def test_gate_always_runs_and_failure_does_not_skip_tests():
    # gate 失敗或沒有輸出時照常測試;gate 不以 if 跳過(Deploy 呼叫時也執行,build-and-push 不受跳過的 job 影響)
    test_jobs = jobs(".github/workflows/test.yml")
    gate, test = test_jobs["gate"], test_jobs["test"]
    assert "if" not in gate and gate["timeout-minutes"] <= 5
    assert gate["outputs"] == {"skip": "${{ steps.gate.outputs.skip }}"}
    step = next(s for s in gate["steps"] if s.get("id") == "gate")
    assert step["run"] == "python3 tools/ci_tag_gate.py" and "if" not in step
    assert test["needs"] == "gate"
    assert test["if"] == "${{ !cancelled() && needs.gate.outputs.skip != 'true' }}"


def test_deploy_still_requires_tests():
    deploy = jobs(".github/workflows/deploy.yml")
    assert deploy["test"]["uses"] == "./.github/workflows/test.yml" and "if" not in deploy["test"]
    assert deploy["build-and-push"]["needs"] == "test" and "if" not in deploy["build-and-push"]


def test_full_suite_split_into_two_complementary_jobs():
    # 兩部分在各自的機器同時執行。每個 part 剛好有一個 pytest 步驟:part 名稱對不上時,步驟全部略過也會顯示通過
    test = jobs(".github/workflows/test.yml")["test"]
    assert test["timeout-minutes"] == 45
    assert test["strategy"] == {"fail-fast": False, "matrix": {"part": ["engine", "browser"]}}   # 一邊失敗,另一邊照常跑完
    runs = {s["if"]: s["run"] for s in test["steps"] if re.match(r"pytest\b", s.get("run", ""))}
    assert runs == {"matrix.part == 'engine'": 'pytest -m "not browser" -n 4 --dist loadfile',
                    "matrix.part == 'browser'": "pytest -m browser"}
    assert not any(s.get("continue-on-error") for s in test["steps"]) and "continue-on-error" not in test


def test_browser_part_installs_chromium_and_uploads_screenshots():
    steps = jobs(".github/workflows/test.yml")["test"]["steps"]
    install = next(s for s in steps if "playwright install" in s.get("run", ""))
    assert install["if"] == "matrix.part == 'browser'"
    upload = next(s for s in steps if "upload-artifact" in s.get("uses", ""))
    assert upload["if"] == "failure() && matrix.part == 'browser'"


# ---------------------------------------------------------------- lock 檔

def pins(rel: str) -> dict[str, str]:
    """lock 檔的 {套件: 版本};每個版本都要帶 hash。"""
    out = {}
    blocks = re.split(r"\n(?=[A-Za-z0-9])", read(rel))
    for block in blocks:
        m = re.match(r"([A-Za-z0-9_.\-]+)==([^\s\\]+)", block)
        if not m:
            continue
        assert "--hash=sha256:" in block, f"{rel}: {m.group(1)} 沒有 hash"
        out[canonicalize_name(m.group(1))] = m.group(2)
    return out


def project():
    return tomllib.loads(read("pyproject.toml"))


@pytest.mark.parametrize("rel, extras", [("requirements.lock", ()), ("requirements-dev.lock", ("dev",))])
def test_lock_covers_pyproject(rel, extras):
    # pyproject 的每個相依(含建置用的 setuptools)都在 lock 裡,版本符合範圍;改了 pyproject 忘了重產 lock 會失敗
    proj = project()
    reqs = list(proj["project"]["dependencies"]) + list(proj["build-system"]["requires"])
    for extra in extras:
        reqs += proj["project"]["optional-dependencies"][extra]
    locked = pins(rel)
    for spec in reqs:
        req = Requirement(spec)
        name = canonicalize_name(req.name)
        assert name in locked, f"{rel} 缺少 {req.name}"
        assert req.specifier.contains(locked[name], prereleases=True), f"{rel}: {name}=={locked[name]} 不符合 {spec}"


def test_production_lock_has_no_dev_packages():
    dev_only = {canonicalize_name(Requirement(s).name) for s in project()["project"]["optional-dependencies"]["dev"]}
    assert not dev_only & set(pins("requirements.lock"))


# ---------------------------------------------------------------- 映像檔

def test_dockerfile_pins_base_and_installs_with_hashes():
    docker = read("Dockerfile")
    assert re.search(r"^FROM \S+@sha256:[0-9a-f]{64}$", docker, re.M)
    assert "pip install --no-cache-dir --require-hashes -r requirements.lock" in docker
    assert "pip install --no-cache-dir --no-deps --no-build-isolation -e ." in docker


def test_watchtower_pinned_cloudflared_auto():
    # watchtower 掛 Docker socket:釘版本與 digest;cloudflared 維持 :latest 自動更新(使用者決定)
    compose = read("docker-compose.yml")
    assert re.search(r"image: ghcr\.io/nicholas-fedor/watchtower:[\w.]+@sha256:[0-9a-f]{64}$", compose, re.M)
    assert "image: cloudflare/cloudflared:latest" in compose


# ---------------------------------------------------------------- Dependabot

def test_dependabot_covers_pinned_sources():
    text = read(".github/dependabot.yml")
    ecosystems = re.findall(r"package-ecosystem:\s*([\w-]+)", text)
    assert sorted(ecosystems) == ["docker", "docker-compose", "github-actions", "pip"]
    assert text.count("target-branch: dev") == len(ecosystems)
