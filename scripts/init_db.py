# -*- coding: utf-8 -*-
"""建库脚本：删掉 data/app.db 后一键重建三张表。用法：python -m scripts.init_db"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db import DB_PATH, init_db


def main():
    init_db(rebuild=True)
    print("已重建数据库：{}".format(DB_PATH))


if __name__ == "__main__":
    main()