# -*- coding: utf-8 -*-
"""D7-A 提交包构建（只读仓库，产物在仓库外）。

用 `git archive` 从指定 ref 导出干净快照，保证提交包与 tag 完全一致：
不含 .git、.env、data/app.db、__pycache__、.venv，也不含未提交改动。

产物（默认输出到仓库同级的 _release/）：
    验诈局_反诈教育_队长XIU-Rain_<日期>_<版本>.zip
    同名 .sha256 校验文件
    RELEASE.txt  版本、commit、文件数、大小、SHA-256、构建时间

用法：
    python scripts/build_submission.py                     # 默认 ref=v1.0
    python scripts/build_submission.py --ref v1.1
    python scripts/build_submission.py --ref v1.1 --version v1.1
    python scripts/build_submission.py --backup "D:/yanzhaju/backup" "X:/U盘"
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(os.path.dirname(BASE_DIR), "_release")


def git(*args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=BASE_DIR, capture_output=True, text=True, encoding="utf-8"
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败：{proc.stderr.strip()}")
    return proc.stdout.strip()


def sha256_of(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="D7-A 提交包构建")
    parser.add_argument("--ref", default="v1.0", help="导出的 git ref（默认 v1.0）")
    parser.add_argument("--version", default="", help="版本号（默认从 ref 推导，如 v1.1）")
    parser.add_argument("--out-dir", default=DEFAULT_OUT, help="输出目录")
    parser.add_argument("--name", default="", help="包名（不含扩展名）")
    parser.add_argument("--backup", nargs="*", default=[], help="额外备份目录（可多个）")
    args = parser.parse_args()

    try:
        commit = git("rev-parse", f"{args.ref}^{{commit}}")
        commit_date = git("log", "-1", "--format=%ad", "--date=short", args.ref)
        describe = git("describe", "--tags", "--always", args.ref)
    except RuntimeError as exc:
        print(f"[FAIL] {exc}")
        return 1

    today = datetime.now().strftime("%Y%m%d")
    version = args.version or (args.ref if args.ref.startswith("v") else "v1.0")
    prefix = f"yanzhaju-{version}/"
    name = args.name or f"验诈局_反诈教育_队长XIU-Rain_{today}_{version}"
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    zip_path = os.path.join(out_dir, name + ".zip")

    if os.path.exists(zip_path):
        os.remove(zip_path)

    archive = subprocess.run(
        ["git", "archive", "--format=zip", f"--prefix={prefix}", "-o", zip_path, args.ref],
        cwd=BASE_DIR, capture_output=True, text=True, encoding="utf-8",
    )
    if archive.returncode != 0:
        print(f"[FAIL] git archive 失败：{archive.stderr.strip()}")
        return 1

    size = os.path.getsize(zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        files = [n for n in zf.namelist() if not n.endswith("/")]
    digest = sha256_of(zip_path)

    checksum_path = zip_path + ".sha256"
    with open(checksum_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"{digest}  {os.path.basename(zip_path)}\n")

    release_lines = [
        "验诈局 · 反诈情景模拟训练 — 提交包发布记录",
        "=" * 56,
        f"包名      : {os.path.basename(zip_path)}",
        f"git ref   : {args.ref}",
        f"commit    : {commit}",
        f"commit 日 : {commit_date}",
        f"describe  : {describe}",
        f"文件数    : {len(files)}",
        f"大小      : {size} 字节（{size / 1024 / 1024:.2f} MiB）",
        f"SHA-256   : {digest}",
        f"构建时间  : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "校验命令  : certutil -hashfile <包名>.zip SHA256   （或 shasum -a 256）",
    ]
    release_path = os.path.join(out_dir, "RELEASE.txt")
    with open(release_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(release_lines) + "\n")

    print("\n".join(release_lines))

    for backup in args.backup:
        backup = os.path.abspath(backup)
        os.makedirs(backup, exist_ok=True)
        for src in (zip_path, checksum_path, release_path):
            shutil.copy2(src, os.path.join(backup, os.path.basename(src)))
        print(f"[OK] 已备份到 {backup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
