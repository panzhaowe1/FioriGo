# -*- coding: utf-8 -*-
"""两套打包脚本（build_fsp.py / build_pyinstaller.py）的公共配置与工具。

只放与具体打包器无关的内容：版本、路径、运行时资源清单与复制逻辑。
具体的构建命令各脚本自己负责，互不依赖。
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

APP_VERSION = "0.1.11"
VERSION_TAG = "v0111"
EXE_NAME = f"FioriGo_{VERSION_TAG}"
PY_VERSION = "3.12.10"

# 程序运行时从 exe 同目录读取的配置与图标。fspack / PyInstaller 的 onedir
# 布局都可能把源码收进子目录，而 app_dir() 指向 exe 所在根目录，故构建后
# 统一把资源补到目标 dist 根目录。
RUNTIME_FILES = (
    "systems.json",
    "clients.json",
    "identities.json",
    "layout.json",
    "app.ico",
)
RUNTIME_DIRS = ("assets",)


def copy_runtime_resources(dist: Path) -> None:
    """把运行时配置/图标复制到 dist 根目录，缺失的源文件静默跳过。"""
    if not dist.is_dir():
        return
    for name in RUNTIME_FILES:
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, dist / name)
    for name in RUNTIME_DIRS:
        src = ROOT / name
        dst = dist / name
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)


def require_windows() -> None:
    """这两个脚本都只产出 Windows exe。"""
    if sys.platform != "win32":
        print("打包脚本仅支持 Windows。")
        raise SystemExit(1)
