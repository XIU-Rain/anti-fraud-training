# -*- coding: utf-8 -*-
"""建库脚本：确保表与索引存在（已有数据默认保留）。

用法：
    python -m scripts.init_db            # 建表 + 索引，已有库自动跳过
    python -m scripts.init_db --rebuild  # 删库重建（会清空全部数据，慎用）
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db import DB_PATH, init_db


def main():
    parser = argparse.ArgumentParser(description="初始化数据库（默认不删数据）")
    parser.add_argument("--rebuild", action="store_true", help="删掉现有 data/app.db 后重建")
    args = parser.parse_args()

    init_db(rebuild=args.rebuild)
    if args.rebuild:
        print("已重建数据库：{}".format(DB_PATH))
    else:
        print("数据库已就绪（未删除现有数据）：{}".format(DB_PATH))


if __name__ == "__main__":
    main()
