# -*- coding: utf-8 -*-
"""把 dist_v547_addonly/SnapTool 打包为带版本号的 zip + 两个 7z 分卷。

分卷大小与既往发行保持一致：60 MiB = 62914560 字节。
归档内部统一用相对路径 SnapTool/...，不含绝对路径。
"""
from __future__ import annotations

import os
from pathlib import Path

import py7zr

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "dist_v547_addonly" / "SnapTool"
OUT = ROOT / "dist"
VER = "VA54.7"
VOL = 60 * 1024 * 1024  # 62914560

ZIP_PATH = OUT / f"SnapTool-win-x64-{VER}.zip"
SEVENZ_TMP = OUT / f"SnapTool-win-x64-{VER}.7z.tmp"
SEVENZ_PARTS = [
    OUT / f"SnapTool-win-x64-{VER}.7z.001",
    OUT / f"SnapTool-win-x64-{VER}.7z.002",
]


def rel_files():
    for p in sorted(SRC.rglob("*")):
        if p.is_file():
            yield p, Path("SnapTool") / p.relative_to(SRC)


def make_zip():
    import zipfile
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=9) as zf:
        for p, arc in rel_files():
            zf.write(p, arc.as_posix())
    print(f"zip: {ZIP_PATH}  {ZIP_PATH.stat().st_size} bytes  "
          f"{sum(1 for _ in rel_files())} entries")


def make_7z_parts():
    if SEVENZ_TMP.exists():
        SEVENZ_TMP.unlink()
    with py7zr.SevenZipFile(SEVENZ_TMP, "w",
                            filters=[{"id": py7zr.FILTER_LZMA2,
                                      "preset": 9}]) as zf:
        for p, arc in rel_files():
            zf.write(p, arc.as_posix())

    size = SEVENZ_TMP.stat().st_size
    if size > VOL * len(SEVENZ_PARTS):
        raise RuntimeError(
            f"7z {size} bytes 超过 {len(SEVENZ_PARTS)} 个分卷容量 "
            f"{VOL * len(SEVENZ_PARTS)}，请增加分卷数")

    with SEVENZ_TMP.open("rb") as f:
        for i, part in enumerate(SEVENZ_PARTS):
            data = f.read(VOL)
            if part.exists():
                part.unlink()
            part.write_bytes(data)
            print(f"7z part {i + 1}: {part.name}  {len(data)} bytes")
    SEVENZ_TMP.unlink()
    print(f"7z total: {size} bytes")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    make_zip()
    make_7z_parts()
