"""内容表述安全检查：扫描对外文案里的绝对化表述与真实账号/链接/电话/二维码。

只读、只报告，**不修改原文**。命中位置按 `文件:行号` 给出，并附建议改法：
    100% / 完全防止 / 保证不被骗 / 杜绝  ->  "提升识别能力" / "降低风险"
    真实手机号、网址、QQ、微信、邮箱、身份证、银行卡  ->  删掉，改成"通过官方渠道核实"

默认扫描：仓库根目录 *.md、docs/ 下的 *.md 与 *.txt（Q&A、事实清单、PPT 文本、演示口径都在这里）。
代码块（``` 围栏内）默认跳过，避免把示例 JSON 当文案。

用法：
    python scripts/check_content_claims.py
    python scripts/check_content_claims.py --paths docs README.md --report-only
    python scripts/check_content_claims.py --out docs/content_claims_report.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "docs" / "content_claims_report.json"
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", ".mock_tmp"}
DEFAULT_GLOBS = ("*.md", "docs/**/*.md", "docs/**/*.txt")

# (类型, 正则, 建议改法)
PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("百分比绝对化", re.compile(r"100\s*[%％]|百分之百"), "删掉百分比，改成“显著提升识别能力”；确实有实测数据时写“N=xx 的测试中 xx%”"),
    ("完全防止类", re.compile(r"完全防止|彻底防止|完全杜绝|彻底杜绝"), "改成“降低被骗风险”"),
    ("保证不被骗类", re.compile(r"保证不被骗|绝对不会被骗|永远不会被骗|百分百安全"), "改成“提升识别与应对能力”"),
    ("绝对化词语", re.compile(r"杜绝|零风险|万无一失|绝对安全|一定能|包治|绝不上当"), "改成“减少/降低风险”，不承诺结果"),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "删掉号码，改成“通过官方渠道核实”或“拨打 96110”"),
    ("网址/二维码链接", re.compile(r"https?://\S+|www\.\S+|\b\w+\.(?:com|cn|net|org)\b"), "删掉具体网址，改成“从官方 App 内进入”"),
    ("QQ 号", re.compile(r"(?:QQ|qq|扣扣)\s*[:：]?\s*\d{5,12}"), "删掉账号，改成“不脱离官方平台沟通”"),
    ("微信号", re.compile(r"(?:微信|vx|VX|Vx)\s*(?:号|：|:)\s*[A-Za-z0-9_-]{5,}"), "删掉账号，改成“不私下加好友”"),
    ("邮箱", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "删掉邮箱，改成“通过官方客服渠道”"),
    ("身份证号", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"), "删掉证件号"),
    ("银行卡号", re.compile(r"(?<!\d)\d{16,19}(?!\d)"), "删掉卡号"),
    ("真实二维码图片", re.compile(r"!\[[^\]]*\]\([^)]*(?:qr|QR|二维码)[^)]*\)"), "删掉二维码图片，改成文字步骤"),
)

ALLOWED_NUMBERS = {"96110", "110", "12381", "12355", "12377", "12315"}

# 配置示例里合法出现的服务地址（文档要教人填 LLM_BASE_URL，不算“真实链接”）
ALLOWED_URL_HOSTS = ("api.deepseek.com", "api.openai.com", "localhost", "127.0.0.1", "0.0.0.0")


class Hit(dict):
    """一条命中：file / line / column / type / snippet / suggestion。"""


def iter_files(paths: list[str] | None) -> list[Path]:
    files: list[Path] = []
    if paths:
        for raw in paths:
            target = Path(raw)
            if not target.is_absolute():
                target = ROOT / target
            if target.is_file():
                files.append(target)
            elif target.is_dir():
                for pattern in ("*.md", "*.txt"):
                    files.extend(sorted(target.rglob(pattern)))
        return [f for f in files if f.suffix.lower() in {".md", ".txt"}]

    for pattern in DEFAULT_GLOBS:
        for file in sorted(ROOT.glob(pattern)):
            if file.is_file():
                files.append(file)
    unique: list[Path] = []
    seen: set[Path] = set()
    for file in files:
        resolved = file.resolve()
        if resolved in seen or any(part in SKIP_DIRS for part in file.parts):
            continue
        seen.add(resolved)
        unique.append(file)
    return unique


def scan_file(path: Path) -> list[Hit]:
    hits: list[Hit] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return hits
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for kind, pattern, suggestion in PATTERNS:
            for match in pattern.finditer(line):
                snippet = match.group(0)
                if snippet.strip() in ALLOWED_NUMBERS:
                    continue
                if kind == "网址/二维码链接":
                    # 正则从域名中段开始匹配，只看 snippet 会把 api.deepseek.com 误判；看前后文更准
                    context = line[max(0, match.start() - 24): match.end() + 24]
                    if any(host in context for host in ALLOWED_URL_HOSTS):
                        continue
                hits.append(
                    Hit(
                        file=str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                        line=number,
                        column=match.start() + 1,
                        type=kind,
                        snippet=snippet,
                        suggestion=suggestion,
                    )
                )
    return hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="扫描对外文案的绝对化表述与真实账号/链接/电话")
    parser.add_argument("--paths", nargs="*", default=None, help="要扫描的文件或目录（默认根目录 *.md + docs 下的 md/txt）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="报告 JSON 路径（默认 docs/content_claims_report.json）")
    parser.add_argument("--report-only", action="store_true", help="只报告，退出码恒为 0")
    args = parser.parse_args(argv)

    files = iter_files(args.paths)
    if not files:
        print("[提示] 没有找到可扫描的文案文件（*.md / *.txt）。若文案尚未交付，属于正常情况。")
        return 0

    hits: list[Hit] = []
    for file in files:
        hits.extend(scan_file(file))

    by_type: dict[str, int] = {}
    for hit in hits:
        by_type[hit["type"]] = by_type.get(hit["type"], 0) + 1

    print(f"扫描文件：{len(files)} 个")
    for file in files:
        print(f"  - {file.relative_to(ROOT) if file.is_relative_to(ROOT) else file}")
    print()
    if not hits:
        print("未发现绝对化表述或真实账号/链接/电话。")
    else:
        print(f"共命中 {len(hits)} 处：")
        for hit in hits:
            print(f"  [{hit['type']}] {hit['file']}:{hit['line']}:{hit['column']}  “{hit['snippet']}”")
            print(f"      建议：{hit['suggestion']}")
        print()
        print("按类型统计：" + "、".join(f"{k} {v} 处" for k, v in sorted(by_type.items(), key=lambda kv: -kv[1])))

    report = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scanned_files": [str(f.relative_to(ROOT)) if f.is_relative_to(ROOT) else str(f) for f in files],
        "hits": hits,
        "by_type": by_type,
        "verdict": "有命中，需改文案" if hits else "未命中",
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"报告：{out_path}（只读扫描，原文未改动）")

    if args.report_only:
        return 0
    if hits:
        print("\n结论：有命中，提 PR 前先按建议改文案；改了重跑一次。")
        return 1
    print("\n结论：通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
