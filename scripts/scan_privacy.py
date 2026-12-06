"""验诈局 · 提交包隐私扫描（D7）。

只读扫描，只报告、不改原文。默认扫 dist/content_package 里的文本文件，也支持传任意路径。

检测：真实手机号、银行卡号、身份证号、API Key（sk-/AKIA/AIza/ghp_ 等）、网址、二维码占位、邮箱、QQ/微信账号。
公开热线（96110 / 110 / 12381 等）与本地地址（localhost / 127.0.0.1）走白名单，不算命中。

用法：
    python scripts/scan_privacy.py                          # 扫默认提交包
    python scripts/scan_privacy.py --paths prompts data     # 扫指定文件或目录
    python scripts/scan_privacy.py --paths dist/content_package --out dist/privacy_report.json
退出码：0 无命中；1 有命中（需人工处理）；2 路径不存在。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PACKAGE = ROOT / "dist" / "content_package"
DEFAULT_OUT = ROOT / "dist" / "privacy_report.json"

TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".txt", ".csv", ".yaml", ".yml", ".py", ".html", ".toml", ".ini", ".xml"}

ALLOWED_NUMBERS = {"96110", "110", "12381", "12355", "12377", "12315"}
ALLOWED_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0")
# 规范文档地址与本机/示例域名：不是"真实对外链接"，不该报。
ALLOWED_DOMAINS = ("json-schema.org", "example.com", "example.org")
ALLOWED_DOMAIN_SUFFIXES = (".local", ".example", ".test", ".invalid")


def _allowed_url(url: str) -> bool:
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return False
    if not host:
        return False
    if host in ALLOWED_HOSTS or host in ALLOWED_DOMAINS:
        return True
    return any(host.endswith(suffix) for suffix in ALLOWED_DOMAIN_SUFFIXES)

PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "换成 138****0000 或删除"),
    ("银行卡号", re.compile(r"(?<!\d)\d{16,19}(?!\d)"), "删除，或只留后四位"),
    ("身份证号", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"), "删除，需要展示就用脱敏示例"),
    ("API Key", re.compile(r"\b(?:sk|ak|AIza|ghp|gho|ghs)_[A-Za-z0-9_\-]{12,}"), "删除，轮换该 Key"),
    ("网址", re.compile(r"https?://[^\s\"'<>）)]*"), "改成「从官方 App 内进入」，或确认是公开官网"),
    ("二维码占位", re.compile(r"二维码占位|!\[[^\]]*\]\([^)]*qrcode[^)]*\)"), "换成「扫码入口」说明，别放真码"),
    ("邮箱", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "删除或换成 xxx@example.com"),
    ("QQ 号", re.compile(r"QQ\s?[:：]?\s?\d{5,12}"), "删除真实账号"),
    ("微信号", re.compile(r"(?:微信号?|vx|VX|wechat)\s?[:：]?\s?[A-Za-z][-_A-Za-z0-9]{5,19}"), "删除真实账号"),
)


def scan_file(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [{"file": str(path), "line": 0, "column": 0, "type": "读取失败", "snippet": str(exc)}]

    hits: list[dict] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for kind, pattern, advice in PATTERNS:
            for match in pattern.finditer(line):
                snippet = match.group(0)
                if snippet.strip() in ALLOWED_NUMBERS:
                    continue
                if kind == "网址" and _allowed_url(snippet):
                    continue
                hits.append({
                    "file": str(path), "line": line_no, "column": match.start() + 1,
                    "type": kind, "snippet": snippet[:80], "advice": advice,
                })
    return hits


def collect(paths: list[str]) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    missing: list[str] = []
    for raw in paths:
        path = Path(raw)
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists():
            missing.append(str(path))
            continue
        if path.is_file():
            files.append(path)
            continue
        files.extend(p for p in sorted(path.rglob("*")) if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES)
    return files, missing


def main() -> int:
    parser = argparse.ArgumentParser(description="提交包隐私扫描")
    parser.add_argument("--paths", nargs="+", default=[str(DEFAULT_PACKAGE)])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    files, missing = collect(args.paths)
    if missing:
        for item in missing:
            print(f"！路径不存在：{item}")
        return 2
    if not files:
        print(f"没有可扫描的文本文件：{args.paths}\n先跑 python scripts\\archive_content.py")
        return 2

    hits: list[dict] = []
    for path in files:
        hits.extend(scan_file(path))

    print(f"扫描文件：{len(files)} 个")
    by_type: dict[str, int] = {}
    for hit in hits:
        by_type[hit["type"]] = by_type.get(hit["type"], 0) + 1
        if not args.quiet:
            print(f"  x {Path(hit['file']).relative_to(ROOT) if Path(hit['file']).is_relative_to(ROOT) else hit['file']}"
                  f":{hit['line']}:{hit['column']} [{hit['type']}] {hit['snippet']} → {hit['advice']}")
    for kind, count in by_type.items():
        print(f"  - {kind}：{count} 处")

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "scanned_files": len(files),
        "hits": hits,
        "by_type": by_type,
        "verdict": "有命中，需人工处理" if hits else "无命中",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print()
    print("未发现真实个人信息或 Key。" if not hits else f"共命中 {len(hits)} 处，见上；只报告，原文未改。")
    print(f"报告：{out}")
    print(f"结论：{report['verdict']}")
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())



