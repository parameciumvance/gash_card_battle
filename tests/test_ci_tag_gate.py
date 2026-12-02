"""跳過重複測試的判斷 tools/ci_tag_gate.py(docker-deployment「CI 測試與建置分流」「發布前的測試關卡」,
ci-faster-full-suite)。查詢結果都是假的,不連網路。只有確定時才跳過,其他情況一律照常測試。
"""
import subprocess
import sys

import pytest

from tools import ci_tag_gate as gate

SHA = "a" * 40
OTHER = "b" * 40
TAG_OBJECT = "c" * 40
ENV = {"GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/heads/main", "GITHUB_SHA": SHA,
       "GITHUB_SERVER_URL": "https://github.com", "GITHUB_REPOSITORY": "owner/repo"}


def line(sha, ref):
    return f"{sha}\trefs/tags/{ref}\n"


LIGHT = line(SHA, "v1.5.0")


def decide(output, **env):
    return gate.decide({**ENV, **env}, lambda url: output)[0]


# ---------------------------------------------------------------- 跳過

@pytest.mark.parametrize("ref", ["refs/heads/main", "refs/heads/dev"])
@pytest.mark.parametrize("output", [
    LIGHT,
    line(OTHER, "v1.4.0") + LIGHT,
    line(TAG_OBJECT, "v1.5.0") + line(SHA, "v1.5.0^{}"),                     # annotated tag:比對 ^{} 的 commit
])
def test_skips_branch_push_with_version_tag(ref, output):
    assert decide(output, GITHUB_REF=ref) is True


def test_queries_this_repository():
    urls = []
    gate.decide(ENV, lambda url: urls.append(url) or LIGHT)
    assert urls == ["https://github.com/owner/repo"]


# ---------------------------------------------------------------- 照常測試

@pytest.mark.parametrize("output", [
    "",                                                                      # 沒有 tag
    line(OTHER, "v1.5.0"),                                                   # 指向其他 commit
    line(SHA, "v1.5.0") + line(OTHER, "v1.5.0^{}"),                          # 只有 tag 物件的 SHA 相同
    line(SHA, "nightly"),                                                    # 不是 v*
    "not a ref listing\n",
    LIGHT + "broken line\n",                                                 # 部分無法解析
])
def test_runs_when_tag_not_confirmed(output):
    assert decide(output) is False


@pytest.mark.parametrize("error", [
    subprocess.CalledProcessError(128, "git"), subprocess.TimeoutExpired("git", 30), FileNotFoundError("git"),
])
def test_runs_when_query_fails(error):
    def query(url):
        raise error
    assert gate.decide(ENV, query)[0] is False


@pytest.mark.parametrize("key", list(ENV))
def test_runs_when_environment_missing(key):
    env = {k: v for k, v in ENV.items() if k != key}
    assert gate.decide(env, lambda url: LIGHT)[0] is False


@pytest.mark.parametrize("event,ref", [
    ("push", "refs/tags/v1.5.0"),                                            # Deploy:發布前一定要測試
    ("pull_request", "refs/pull/1/merge"),
    ("pull_request", "refs/heads/main"),
    ("push", "refs/heads/feature"),
    ("workflow_dispatch", "refs/heads/main"),
])
def test_other_runs_never_skip_nor_query(event, ref):
    def query(url):
        raise AssertionError("不應查詢")
    assert gate.decide({**ENV, "GITHUB_EVENT_NAME": event, "GITHUB_REF": ref}, query)[0] is False


# ---------------------------------------------------------------- 指令

@pytest.mark.parametrize("output,expected", [(LIGHT, "skip=true\n"), ("", "skip=false\n")])
def test_main_writes_output(tmp_path, capsys, output, expected):
    out = tmp_path / "output"
    out.write_text("earlier=1\n", encoding="utf-8")
    assert gate.main({**ENV, "GITHUB_OUTPUT": str(out)}, lambda url: output) == 0
    assert out.read_text(encoding="utf-8") == "earlier=1\n" + expected        # 附加,不覆蓋其他輸出
    assert expected.strip() in capsys.readouterr().out


def test_main_exits_zero_on_unexpected_error(tmp_path):
    def query(url):
        raise RuntimeError("boom")
    out = tmp_path / "output"
    assert gate.main({**ENV, "GITHUB_OUTPUT": str(out)}, query) == 0
    assert out.read_text(encoding="utf-8") == "skip=false\n"


def test_query_has_time_limit_and_checks_exit_code(monkeypatch):
    seen = {}

    def run(cmd, **kwargs):
        seen.update(kwargs, cmd=cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=LIGHT)
    monkeypatch.setattr(gate.subprocess, "run", run)
    assert gate.list_version_tags("https://github.com/owner/repo") == LIGHT
    assert seen["cmd"] == ["git", "ls-remote", "--tags", "https://github.com/owner/repo", "refs/tags/v*"]
    assert seen["timeout"] == 30 and seen["check"] is True
    assert seen["env"]["GIT_TERMINAL_PROMPT"] == "0"                         # 需要登入時直接失敗,不等輸入


def test_command_line_runs_without_project_dependencies(tmp_path):
    # CI 的 gate job 不安裝相依:以 -I -S 執行(只有標準函式庫);不符合條件時不連網路
    out = tmp_path / "output"
    res = subprocess.run([sys.executable, "-I", "-S", str(gate.__file__)], capture_output=True, text=True,
                         env={**ENV, "GITHUB_REF": "refs/tags/v1.5.0", "GITHUB_OUTPUT": str(out)})
    assert res.returncode == 0, res.stderr
    assert out.read_text(encoding="utf-8") == "skip=false\n"
