# -*- coding: utf-8 -*-
"""FioriGo 打包脚本（基于 fspack）。

前置：pip install -r requirements-build.txt

用法：
    python build.py            # 构建 exe 并生成 NSIS 安装包
    python build.py exe        # 只构建 exe（dist/FioriGo_v018.exe + runtime）
    python build.py installer  # 只生成安装包（复用已构建的 exe）

产物：
    dist/FioriGo_v018.exe
    dist/release/FioriGo-0.1.8-py3.12.x-windows-x86_64-slim-setup.exe
    dist/release/win7-compat-report.txt

说明：
    - Python 3.12 走 fspack 的 Win7 重编译 DLL 路径，支持 Win7 SP1 及以上；
      目标机需已装 UCRT（KB2999226），NSIS 安装包会检测并提示；
    - 未配置代码签名证书，故不做签名；fspack 已自动嵌入 PE 版本信息以降低误报，
      若仍被拦截，可将 exe 提交微软/杀软白名单或后续补签证书。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PY_VERSION = "3.12.10"   # fspack 3.12 短版本解析为 3.12.10（最后一个带 Win7 重编译 DLL 的 3.12）；显式锁定避免歧义
TARGET = "windows"


def _fspack() -> list[str]:
    """返回 fspack 可执行命令（绝对路径）。

    注意：真正执行的是 PATH 上的 ``fsp.exe``，而不是当前 Python 解释器里的
    ``fspack`` 包。旧版用 ``import fspack`` 判断，遇到 ``py`` 启动器指向
    另一个解释器（如 3.14）而 fspack 装在 3.12 时，会误报“未安装”。
    因此这里直接探测可执行文件，检查对象与实际执行对象保持一致。
    """
    exe = "fsp.exe" if sys.platform == "win32" else "fsp"
    found = shutil.which(exe)
    if not found:
        print(
            f"未在 PATH 找到 {exe}。请先执行：pip install -r requirements-build.txt，"
            "并确保其 Scripts 目录在 PATH 中（构建用的解释器需与安装 fspack 的解释器一致）。"
        )
        raise SystemExit(1)
    return [found]


def build_exe() -> int:
    cmd = _fspack() + [
        "b", str(ROOT),
        "--target", TARGET,
        "--py-version", PY_VERSION,
    ]
    print("构建 exe:\n", " ".join(cmd), "\n")
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode


def build_installer() -> int:
    cmd = _fspack() + [
        "p", str(ROOT),
        "--format", "nsis",
        "--no-build",
    ]
    print("生成 NSIS 安装包:\n", " ".join(cmd), "\n")
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode


def main() -> int:
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    if mode in ("all", "exe"):
        rc = build_exe()
        if rc != 0:
            return rc
    if mode in ("all", "installer"):
        rc = build_installer()
        if rc != 0:
            return rc
    print("完成。产物在 dist/ 与 dist/release/。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
