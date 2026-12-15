# -*- coding: utf-8 -*-
"""FioriGo 打包脚本 B：PyInstaller（onedir，win7 不支持，需 Win8+）。

前置：pip install pyinstaller（见 requirements-build-pyinstaller.txt）

用法：
    python build_pyinstaller.py          # 构建 onedir 程序
    python build_pyinstaller.py clean    # 清理旧产物与构建缓存

与 build_fsp.py 完全独立：本脚本只写 dist_pyinstaller/ 与 build/，
不触碰 fspack 的 dist/，两套产物可共存、互不影响。

产物：
    dist_pyinstaller/FioriGo_v019.exe
    dist_pyinstaller/_internal/...（onedir 运行时）

说明：
    - 入口 src/main.py 使用平铺导入（from config import ...），用 --paths src
      让 PyInstaller 能解析到 src/ 下的本地模块；
    - 不声明 DPI 感知，Windows 按系统缩放整体位图缩放界面，不受 DPI 变化影响；
    - PyInstaller 6.x + Python 3.12 不支持 Win7，目标机需 Win8+。
"""
from __future__ import annotations

import shutil
import subprocess
import sys

from build_common import EXE_NAME, ROOT, copy_runtime_resources, require_windows

DIST = ROOT / "dist_pyinstaller"


def _pyinstaller() -> str:
    found = shutil.which("pyinstaller")
    if found:
        return found
    # 退而求其次：优先当前解释器的 -m pyinstaller
    cmd = [sys.executable, "-m", "pyinstaller", "--version"]
    if subprocess.run(cmd, cwd=ROOT, check=False).returncode == 0:
        return sys.executable
    print("未找到 PyInstaller。请先执行：pip install pyinstaller")
    raise SystemExit(1)


def clean() -> None:
    for target in (DIST, ROOT / "build", ROOT / f"{EXE_NAME}.spec"):
        if target.is_dir():
            shutil.rmtree(target)
            print("已删除目录:", target)
        elif target.is_file():
            target.unlink()
            print("已删除文件:", target)


def build() -> int:
    pi = _pyinstaller()
    icon = ROOT / "app.ico"
    cmd = [pi]
    if pi == sys.executable:
        cmd += ["-m", "pyinstaller"]
    cmd += [
        "--noconfirm",
        "--clean",
        "--onedir",
        "--name", EXE_NAME,
        "--paths", str(ROOT / "src"),
    ]
    if icon.is_file():
        cmd += ["--icon", str(icon)]
    cmd += [str(ROOT / "src" / "main.py")]

    print("构建 PyInstaller onedir:\n", " ".join(cmd), "\n")
    rc = subprocess.run(cmd, cwd=ROOT, check=False).returncode
    if rc == 0:
        # app_dir() 在冻结态指向 exe 所在目录，把运行时配置/图标补进去
        copy_runtime_resources(DIST)
    return rc


def main() -> int:
    require_windows()
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    if mode == "clean":
        clean()
        return 0
    rc = build()
    if rc != 0:
        return rc
    print(f"完成。产物在 {DIST.relative_to(ROOT)}/。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
