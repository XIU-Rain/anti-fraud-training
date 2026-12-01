r"""scripts/test_llm.py —— LLM 连通测试。

用法（PowerShell，仓库根目录）：
    .\.venv\Scripts\python.exe scripts\test_llm.py

成功输出 model / elapsed / reply；失败输出 model / elapsed / error 和最小修复步骤。
本脚本不会伪造成功结果：没有 Key 或网络不通时，按实际错误退出（退出码 1）。
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from core.llm import LLMError, chat  # noqa: E402

TEST_MESSAGE = "回复pong"


def _fix_hint() -> str:
    """缺少 Key / 网络不通时，给出所需变量与最小修复步骤。"""
    return (
        "所需环境变量：LLM_API_KEY、LLM_BASE_URL、LLM_MODEL\n"
        "最小修复步骤：\n"
        "  1) Copy-Item .env.example .env\n"
        "  2) notepad .env   # 填入上面三个变量，保存\n"
        "  3) python -m pip install -r requirements.txt\n"
        "  4) python scripts\\test_llm.py"
    )


def main() -> int:
    model = os.getenv("LLM_MODEL", "").strip() or "(未设置)"
    print(f"model={model}")

    started = time.perf_counter()
    try:
        reply = chat(TEST_MESSAGE, history=None)
    except LLMError as exc:
        elapsed = time.perf_counter() - started
        print(f"elapsed={elapsed:.2f}s")
        print(f"error={exc}")
        print()
        print(_fix_hint())
        return 1

    elapsed = time.perf_counter() - started
    print(f"elapsed={elapsed:.2f}s")
    print(f"reply={reply.strip()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
