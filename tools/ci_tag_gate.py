"""判斷 CI 能不能跳過這次測試(docker-deployment「CI 測試與建置分流」「發布前的測試關卡」)。

分支和版號 tag 一起推送時,同一個 commit 由 Deploy 跑全套測試,main / dev 不必重複。
只有「push 到 main / dev,而且遠端有 v* tag 指向這個 commit」都確定時才輸出 skip=true;
其他情況(查詢失敗、輸出無法解析、缺少環境變數、未預期的錯誤)一律輸出 skip=false,照常測試。

Deploy 以 workflow_call 呼叫同一份 test.yml:event 也是 push,但 ref 是 refs/tags/v*,不在 BRANCH_REFS,
所以發布前的測試一定會執行。改條件時不可放寬到 tag,否則會沒測試就建置。

只用標準函式庫,CI 的 gate job 不安裝專案相依。結果附加到 GITHUB_OUTPUT,一律以 0 結束。
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable, Mapping

BRANCH_REFS = ("refs/heads/main", "refs/heads/dev")
QUERY_TIMEOUT = 30
LINE_RE = re.compile(r"([0-9a-f]{40})\trefs/tags/(\S+)")
PEELED = "^{}"


def list_version_tags(url: str) -> str:
    """遠端的 v* tag(git ls-remote 的輸出);annotated tag 另有一行 `<tag>^{}`,是它指向的 commit。"""
    return subprocess.run(["git", "ls-remote", "--tags", url, "refs/tags/v*"], check=True, capture_output=True,
                          text=True, timeout=QUERY_TIMEOUT,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}).stdout


def tag_commits(output: str) -> dict[str, str]:
    """{版號 tag: 指向的 commit};有任何一行無法解析時丟出 ValueError。"""
    direct: dict[str, str] = {}
    peeled: dict[str, str] = {}
    for line in output.splitlines():
        m = LINE_RE.fullmatch(line)
        if m is None:
            raise ValueError(f"無法解析的輸出:{line!r}")
        sha, name = m.groups()
        if name.endswith(PEELED):
            peeled[name.removesuffix(PEELED)] = sha
        else:
            direct[name] = sha
    return {name: sha for name, sha in {**direct, **peeled}.items() if name.startswith("v")}


def decide(env: Mapping[str, str], query: Callable[[str], str] = list_version_tags) -> tuple[bool, str]:
    """(是否跳過, 原因)。"""
    event, ref, sha = (env.get(k, "") for k in ("GITHUB_EVENT_NAME", "GITHUB_REF", "GITHUB_SHA"))
    server, repo = env.get("GITHUB_SERVER_URL", ""), env.get("GITHUB_REPOSITORY", "")
    if event != "push" or ref not in BRANCH_REFS:
        return False, f"不是推送到 main / dev(event={event!r}、ref={ref!r})"
    if not (sha and server and repo):
        return False, "缺少 commit 或 repo 的環境變數"
    try:
        tags = tag_commits(query(f"{server}/{repo}"))
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        return False, f"無法確認遠端的 tag:{exc}"
    matched = sorted(name for name, commit in tags.items() if commit == sha)
    if not matched:
        return False, f"沒有指向 {sha} 的版號 tag"
    return True, f"{', '.join(matched)} 指向 {sha},由 Deploy 測試"


def main(env: Mapping[str, str] = os.environ, query: Callable[[str], str] = list_version_tags) -> int:
    try:
        skip, reason = decide(env, query)
    except Exception as exc:  # noqa: BLE001 — 檢查本身出錯時照常測試
        skip, reason = False, f"檢查出錯:{exc!r}"
    result = f"skip={'true' if skip else 'false'}"
    print(f"{result}:{reason}")
    if env.get("GITHUB_OUTPUT"):
        with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(result + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
