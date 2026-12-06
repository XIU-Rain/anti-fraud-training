# -*- coding: utf-8 -*-
"""D7-A 发布自检（只读，纯标准库）。

提交前最后一道自动检查，覆盖 D7-A 第 6 步「最终 Review」里能自动化的部分：

1. 密钥：仓库里有没有 sk- 开头的 Key、写死的 api_key/token/password；
2. 禁止入库：.env、*.db、secrets.toml、__pycache__、.venv 有没有被 git 跟踪；
3. 工作区：是否有未提交改动、当前 HEAD 与标签是否对得上；
4. 隐私：data/app.db 的昵称与对话里有没有手机号/邮箱/身份证号；
5. 依赖：requirements.txt 是否全部固定版本；
6. 文档：README 是否写了启动、建库、重置、测试四条命令。

用法：
    python scripts/verify_release.py              # 人读表格，FAIL 时退出码 1
    python scripts/verify_release.py --json out.json
    python scripts/verify_release.py --tag v1.0   # 校验指定标签存在且指向 HEAD

退出码：0 = 无 FAIL（WARN 不影响）；1 = 有 FAIL。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FAIL, WARN, PASS = "FAIL", "WARN", "PASS"

# 明显的占位符/示例值，出现在文档里不算密钥
PLACEHOLDER = re.compile(
    r"你的|your|xxx|placeholder|example|demo|offline|fake|test|待填|<|>|\*{3,}",
    re.IGNORECASE,
)
SECRET_PATTERNS = [
    ("sk- Key", re.compile(r"sk-[A-Za-z0-9_\-]{16,}")),
    ("写死的 api_key/token", re.compile(
        r"""(?i)\b(?:api[_-]?key|secret|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*["'][^"'\s]{12,}["']"""
    )),
    ("写死的 password", re.compile(r"""(?i)\bpassword\b\s*[:=]\s*["'][^"'\s]{6,}["']""")),
]
FORBIDDEN_TRACKED = [
    (re.compile(r"(^|/)\.env$"), ".env"),
    (re.compile(r"(^|/)secrets\.toml$"), "secrets.toml"),
    (re.compile(r"\.db$"), "*.db"),
    (re.compile(r"(^|/)__pycache__/"), "__pycache__"),
    (re.compile(r"(^|/)\.venv/"), ".venv"),
    (re.compile(r"\.pyc$"), "*.pyc"),
]
TEXT_EXT = {
    ".py", ".md", ".json", ".jsonl", ".toml", ".txt", ".yml", ".yaml",
    ".cfg", ".ini", ".sh", ".ps1", ".css", ".html", ".example",
}
PRIVACY_PATTERNS = [
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("邮箱", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
    ("身份证号", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
]
README_COMMANDS = ["streamlit run app.py", "scripts.init_db", "reset_demo", "pytest"]


def run_git(*args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=BASE_DIR, capture_output=True, text=True, encoding="utf-8"
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败：{proc.stderr.strip()}")
    return proc.stdout.strip()


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=BASE_DIR, capture_output=True
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def check_secrets(files: list[str]) -> list[dict]:
    hits: list[dict] = []
    for rel in files:
        if os.path.splitext(rel)[1].lower() not in TEXT_EXT:
            continue
        path = os.path.join(BASE_DIR, rel)
        try:
            text = open(path, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for name, pattern in SECRET_PATTERNS:
                for match in pattern.finditer(line):
                    token = match.group(0)
                    if PLACEHOLDER.search(token) or PLACEHOLDER.search(line):
                        continue
                    hits.append({"file": rel, "line": lineno, "kind": name,
                                 "preview": token[:40]})
    return hits


def check_forbidden(files: list[str]) -> list[str]:
    bad = []
    for rel in files:
        for pattern, label in FORBIDDEN_TRACKED:
            if pattern.search(rel):
                bad.append(f"{rel}（命中 {label}）")
                break
    return bad


def check_privacy() -> list[str]:
    db = os.path.join(BASE_DIR, "data", "app.db")
    if not os.path.exists(db):
        return []
    hits: list[str] = []
    conn = sqlite3.connect(db)
    try:
        for (nickname,) in conn.execute("select nickname from users"):
            for name, pattern in PRIVACY_PATTERNS:
                if nickname and pattern.search(nickname):
                    hits.append(f"users.nickname={nickname!r} 含{name}")
        for (content,) in conn.execute("select content from messages"):
            for name, pattern in PRIVACY_PATTERNS:
                if content and pattern.search(content):
                    hits.append(f"messages.content 含{name}：{content[:30]!r}")
    finally:
        conn.close()
    return hits


def check_requirements() -> list[str]:
    path = os.path.join(BASE_DIR, "requirements.txt")
    if not os.path.exists(path):
        return ["requirements.txt 不存在"]
    unpinned = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "==" not in line:
            unpinned.append(line)
    return unpinned


def check_readme() -> list[str]:
    path = os.path.join(BASE_DIR, "README.md")
    if not os.path.exists(path):
        return ["README.md 不存在"]
    text = open(path, encoding="utf-8").read()
    return [f"README 缺命令：{cmd}" for cmd in README_COMMANDS if cmd not in text]


def main() -> int:
    parser = argparse.ArgumentParser(description="D7-A 发布自检")
    parser.add_argument("--json", help="把结果写成 JSON")
    parser.add_argument("--tag", default="v1.0", help="要求该标签存在并指向 HEAD（默认 v1.0）")
    args = parser.parse_args()

    results: list[dict] = []

    def add(level: str, item: str, detail: str) -> None:
        results.append({"level": level, "item": item, "detail": detail})

    files = tracked_files()
    add(PASS, "git 跟踪文件", f"{len(files)} 个")

    dirty = run_git("status", "--porcelain")
    if dirty:
        add(WARN, "工作区", f"有 {len(dirty.splitlines())} 个未提交改动")
    else:
        add(PASS, "工作区", "干净")

    secrets = check_secrets(files)
    if secrets:
        detail = "；".join(f"{h['file']}:{h['line']} {h['kind']}" for h in secrets[:5])
        add(FAIL, "密钥扫描", detail)
    else:
        add(PASS, "密钥扫描", "未发现 Key / 硬编码 token / password")

    forbidden = check_forbidden(files)
    add(FAIL if forbidden else PASS, "禁止入库文件",
        "；".join(forbidden[:5]) if forbidden else "无 .env / *.db / secrets.toml / __pycache__")

    privacy = check_privacy()
    add(FAIL if privacy else PASS, "隐私（data/app.db）",
        "；".join(privacy[:5]) if privacy else "昵称与对话无手机号/邮箱/身份证号")

    unpinned = check_requirements()
    add(WARN if unpinned else PASS, "依赖固定",
        "未固定版本：" + "、".join(unpinned) if unpinned else "requirements.txt 全部固定版本")

    readme_gaps = check_readme()
    add(WARN if readme_gaps else PASS, "README 四步",
        "；".join(readme_gaps) if readme_gaps else "启动/建库/重置/测试命令齐全")

    head = run_git("rev-parse", "HEAD")
    try:
        tag_commit = run_git("rev-list", "-n", "1", args.tag)
    except RuntimeError:
        tag_commit = ""
    if not tag_commit:
        add(WARN, f"标签 {args.tag}", "标签不存在（提交前打 tag）")
    elif tag_commit != head:
        add(WARN, f"标签 {args.tag}", f"指向 {tag_commit[:8]}，HEAD 是 {head[:8]}")
    else:
        add(PASS, f"标签 {args.tag}", f"指向 HEAD（{head[:8]}）")

    width = max(len(r["item"]) for r in results) + 2
    print("\n== D7-A 发布自检 ==")
    for r in results:
        print(f"[{r['level']:4}] {r['item']:<{width}} {r['detail']}")

    fails = sum(1 for r in results if r["level"] == FAIL)
    warns = sum(1 for r in results if r["level"] == WARN)
    print(f"\n结论：{len(results)} 项，FAIL {fails}，WARN {warns}")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"head": head, "tag": args.tag, "results": results}, fh,
                      ensure_ascii=False, indent=2)
        print(f"已写入 {args.json}")

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
