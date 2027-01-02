# -*- coding: utf-8 -*-
"""把 dist_v561final/SnapTool 打包为带版本号的 zip + 60MiB 7z 分卷。

分卷数量按实际大小自动计算；归档内部统一用相对路径 SnapTool/...。
"""
from __future__ import annotations

import math
from pathlib import Path
import py7zr

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "dist_v561final" / "SnapTool"
OUT = ROOT / "dist"
VER = "VA56.1"
VOL = 60 * 1024 * 1024  # 62914560

ZIP_PATH = OUT / f"SnapTool-win-x64-{VER}.zip"
SEVENZ_TMP = OUT / f"SnapTool-win-x64-{VER}.7z.tmp"


def rel_files():
    for p in sorted(SRC.rglob("*")):
        if p.is_file():
            yield p, Path("SnapTool") / p.relative_to(SRC)


def make_zip():
    import zipfile
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as zf:
        for p, arc in rel_files():
            zf.write(p, arc.as_posix())
    print(f"zip: {ZIP_PATH}  {ZIP_PATH.stat().st_size} bytes  "
          f"{sum(1 for _ in rel_files())} entries", flush=True)


def make_7z_parts():
    if SEVENZ_TMP.exists():
        SEVENZ_TMP.unlink()
    with py7zr.SevenZipFile(SEVENZ_TMP, "w",
                            filters=[{"id": py7zr.FILTER_LZMA2,
                                      "preset": 6}]) as zf:
        for p, arc in rel_files():
            zf.write(p, arc.as_posix())
    size = SEVENZ_TMP.stat().st_size
    n = max(1, math.ceil(size / VOL))
    with SEVENZ_TMP.open("rb") as f:
        for i in range(n):
            part = OUT / f"SnapTool-win-x64-{VER}.7z.{i + 1:03d}"
            data = f.read(VOL)
            if part.exists():
                part.unlink()
            part.write_bytes(data)
            print(f"7z part {i + 1}/{n}: {part.name}  {len(data)} bytes", flush=True)
    SEVENZ_TMP.unlink()
    print(f"7z total: {size} bytes", flush=True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    make_zip()
    make_7z_parts()
