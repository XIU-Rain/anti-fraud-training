"""验诈局 · 内容归档打包（D7）。

把"对外会交出去的内容"收进一个提交包目录，并为每个文件生成清单：
路径、内容版本（git tag 优先、否则 commit）、SHA-256、用途、状态。

三条硬规则：
1. 打包前先扫隐私（真实手机号/银行卡/身份证/网址/二维码占位/API Key），命中即中止，不做包；
2. 被排除的东西（.env、*.db、.venv、__pycache__、secrets.toml）不可能被误收；
3. 清单里的版本只从 git 取，不手写。

用法：
    python scripts/archive_content.py                 # 打包到 dist/content_package
    python scripts/archive_content.py --out <目录>     # 指定输出目录
    python scripts/archive_content.py --check-only     # 只做隐私预检，不产出包
    python scripts/archive_content.py --allow-missing  # 缺项也继续（默认继续，缺口写进清单）
退出码：0 成功；2 隐私命中（已中止，未产出包）；3 目录不可写。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "dist" / "content_package"

EXCLUDE_DIR_NAMES = {".git", ".venv", "venv", "__pycache__", ".mypy_cache", ".pytest_cache", "node_modules", "dist"}
EXCLUDE_SUFFIXES = {".db", ".sqlite3", ".pyc", ".log"}
EXCLUDE_FILE_NAMES = {".env", ".env.local", "secrets.toml", ".DS_Store", ".gitkeep"}
EXCLUDE_PATTERNS = (re.compile(r"^\.env\..*$"),)

# 提交包该收哪些东西：required 缺了算缺口；content 是内容线素材，未交付时也是缺口但不编造
INVENTORY: tuple[tuple[str, str, str, bool], ...] = (
    ("data/scenarios.json", "场景数据", "required", False),
    ("data/knowledge.json", "反诈知识卡", "required", False),
    ("tests/gold.jsonl", "Gold 标注", "required", False),
    ("prompts", "提示词（版本化）", "required", True),
    ("docs/content_changelog.md", "内容版本变更记录", "required", False),
    ("docs/facts.md", "事实清单", "required", False),
    ("content/feed", "一天信息流素材", "content", True),
    ("content/summary", "总结文案", "content", True),
    ("content/report", "报告文案", "content", True),
    ("content/qa", "Q&A", "content", True),
    ("content/pitch.md", "演示口径", "content", False),
)

PURPOSE = {
    "data/scenarios.json": "场景定义（对局配置与标准答案）",
    "data/knowledge.json": "反诈知识卡（对局结束后的科普）",
    "tests/gold.jsonl": "Judge 标注金标（20 条）",
    "prompts": "提示词与版本登记",
    "docs/content_changelog.md": "内容版本追溯",
    "docs/facts.md": "对外数字的单一来源",
    "content/feed": "一天信息流素材",
    "content/summary": "总结文案",
    "content/report": "报告文案",
    "content/qa": "Q&A",
    "content/pitch.md": "演示口径",
}

# ---- 隐私模式：与 scripts/scan_privacy.py 保持同一套（两处都改才一致） ----
PRIVACY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("银行卡号", re.compile(r"(?<!\d)\d{16,19}(?!\d)")),
    ("身份证号", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("API Key", re.compile(r"\b(?:sk|ak|AIza|ghp|gho|ghs)_[A-Za-z0-9_\-]{12,}")),
    ("网址/二维码占位", re.compile(r"https?://[^\s\"'<>）)]*|二维码占位")),
    ("邮箱", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
)
TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".txt", ".csv", ".yaml", ".yml", ".py", ".html"}


@dataclass
class Entry:
    rel_path: str
    category: str
    purpose: str
    status: str = "ok"
    sha256: str = ""
    bytes_: int = 0
    note: str = ""
    extra: dict = field(default_factory=dict)


def git(*args: str) -> str:
    completed = subprocess.run(
        ["git", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    return completed.stdout.strip() if completed.returncode == 0 else ""


def version_info() -> dict:
    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    tags = [t for t in git("tag", "--points-at", "HEAD").splitlines() if t.strip()]
    branch = git("rev-parse", "--abbrev-ref", "HEAD") or "unknown"
    return {
        "commit": commit,
        "branch": branch,
        "git_tag": tags[0] if tags else "",
        "version": tags[0] if tags else f"untagged@{commit}",
        "tagged": bool(tags),
    }


def is_excluded(path: Path) -> bool:
    if any(part in EXCLUDE_DIR_NAMES for part in path.parts):
        return True
    if path.suffix.lower() in EXCLUDE_SUFFIXES:
        return True
    if path.name in EXCLUDE_FILE_NAMES:
        return True
    return any(pattern.match(path.name) for pattern in EXCLUDE_PATTERNS)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect(src: str, is_dir: bool, base: Path | None = None) -> tuple[list[Path], bool]:
    """按仓库内相对路径找文件；base 用来支持 --from 指定的镜像目录。"""
    base = base or ROOT
    target = base / src
    if not target.exists():
        return [], False
    if not is_dir:
        return ([target] if target.is_file() else []), True
    files = sorted(p for p in target.rglob("*") if p.is_file() and not is_excluded(p.relative_to(base)))
    return files, True


def scan_text(text: str) -> list[tuple[str, int, str]]:
    hits: list[tuple[str, int, str]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for kind, pattern in PRIVACY_PATTERNS:
            for match in pattern.finditer(line):
                hits.append((kind, line_no, match.group(0)[:60]))
    return hits


def precheck_privacy(files: list[Path], base: Path | None = None) -> list[dict]:
    base = base or ROOT
    report: list[dict] = []
    for path in files:
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:  # 读不了当失败，不能默默跳过
            report.append({"file": _rel(path, base), "kind": "读取失败", "line": 0, "snippet": str(exc)})
            continue
        for kind, line_no, snippet in scan_text(text):
            report.append({"file": _rel(path, base), "kind": kind, "line": line_no, "snippet": snippet})
    return report


def _rel(path: Path, base: Path) -> str:
    try:
        return str(path.relative_to(base)).replace("\\", "/")
    except ValueError:
        return str(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="内容归档打包")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出目录，默认 dist/content_package")
    parser.add_argument("--check-only", action="store_true", help="只做隐私预检")
    parser.add_argument("--allow-missing", action="store_true", help="缺项也继续（缺口仍写进清单）")
    parser.add_argument("--force", action="store_true", help="输出目录非空时先清空")
    parser.add_argument("--from", dest="from_dir", default="",
                        help="以该目录为源码根（内部按仓库相对路径摆放），默认仓库根")
    args = parser.parse_args()

    out_dir = Path(args.out).resolve()
    base = Path(args.from_dir).resolve() if args.from_dir else ROOT
    version = version_info()
    entries: list[Entry] = []
    missing: list[dict] = []
    all_files: list[Path] = []

    for src, _label, category, is_dir in INVENTORY:
        found, exists = collect(src, is_dir, base)
        if not exists or not found:
            missing.append({"source": src, "category": category, "reason": "文件或目录不存在" if not exists else "目录为空"})
            entries.append(Entry(rel_path=src, category=category, purpose=PURPOSE.get(src, ""), status="missing",
                                 note="未交付" if category == "content" else "文件缺失"))
            continue
        for path in found:
            all_files.append(path)
            entries.append(Entry(rel_path=_rel(path, base), category=category,
                                 purpose=PURPOSE.get(src, "")))

    print(f"待归档 {len(all_files)} 个文件；缺口 {len(missing)} 项（来自 {len(INVENTORY)} 个来源）")
    if missing:
        for item in missing:
            print(f"  ! 缺 {item['source']}（{item['category']}）：{item['reason']}")

    hits = precheck_privacy(all_files, base)
    report_dir = ROOT / "dist"
    report_dir.mkdir(parents=True, exist_ok=True)
    precheck_path = report_dir / "privacy_precheck.json"
    precheck_path.write_text(
        json.dumps({"generated_at": datetime.now().isoformat(timespec="seconds"), "hits": hits}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"隐私预检：{len(hits)} 处命中 → {precheck_path}")
    if hits:
        for item in hits[:20]:
            print(f"  x {item['file']}:{item['line']} [{item['kind']}] {item['snippet']}")
        print("已中止：命中隐私，未生成提交包。按上面位置改完再跑。")
        return 2
    if args.check_only:
        print("仅预检，未生成提交包。")
        return 0

    if out_dir.exists():
        if args.force:
            shutil.rmtree(out_dir)
        elif any(out_dir.iterdir()):
            print(f"输出目录非空：{out_dir}；加 --force 覆盖，或换 --out。")
            return 3
    out_dir.mkdir(parents=True, exist_ok=True)

    for entry, path in zip([e for e in entries if e.status == "ok"], all_files):
        target = out_dir / "files" / entry.rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        entry.sha256 = sha256_of(target)
        entry.bytes_ = target.stat().st_size

    counts = {
        "scenarios": _count_json_list(ROOT / "data" / "scenarios.json", "scenarios"),
        "knowledge_cards": _count_json_list(ROOT / "data" / "knowledge.json", "cards"),
        "gold": _count_lines(ROOT / "tests" / "gold.jsonl"),
        "prompt_files": len(list((ROOT / "prompts").glob("*_v*.md"))) if (ROOT / "prompts").exists() else 0,
    }
    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "version": version,
        "counts": counts,
        "entries": [entry.__dict__ for entry in entries],
        "missing": missing,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "MANIFEST.md").write_text(_render_manifest(manifest), encoding="utf-8")
    print(f"提交包已生成：{out_dir}")
    print(f"清单：manifest.json / MANIFEST.md（{len([e for e in entries if e.status == 'ok'])} 项，版本 {version['version']}）")
    return 0


def _count_json_list(path: Path, key: str) -> int:
    if not path.exists():
        return 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return 0
    if isinstance(data, list):
        return len(data)  # develop 的 knowledge.json 顶层即列表，无 "cards" 键
    value = data.get(key, []) if isinstance(data, dict) else []
    return len(value) if isinstance(value, list) else 0


def _count_lines(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def _render_manifest(manifest: dict) -> str:
    version = manifest["version"]
    lines = [
        "# 内容提交包清单",
        "",
        f"- 生成时间：{manifest['generated_at']}",
        f"- 分支：`{version['branch']}`　提交：`{version['commit']}`　版本：`{version['version']}`",
        f"- 计数：场景 {manifest['counts']['scenarios']} 条；知识卡 {manifest['counts']['knowledge_cards']} 张；"
        f"Gold {manifest['counts']['gold']} 条；提示词 {manifest['counts']['prompt_files']} 个",
        "",
        "| 路径 | 用途 | 版本 | 大小 | SHA-256（前 12） | 状态 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for entry in manifest["entries"]:
        lines.append(
            f"| `{entry['rel_path']}` | {entry['purpose'] or entry['category']} | `{version['version']}` | "
            f"{entry['bytes_']} | `{entry['sha256'][:12]}` | {entry['status']} |"
        )
    if manifest["missing"]:
        lines += ["", "## 缺口", ""]
        for item in manifest["missing"]:
            lines.append(f"- `{item['source']}`（{item['category']}）：{item['reason']}")
    lines += ["", "> 版本以 git tag 为准；未打 tag 时记为 `untagged@<commit>`。清单里的 SHA-256 是打包后文件的。"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())


