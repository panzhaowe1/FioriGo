# -*- coding: utf-8 -*-
"""FioriGo 打包脚本 B：PyInstaller（win7 不支持，需 Win8+）。

前置：pip install pyinstaller（见 requirements-build-pyinstaller.txt）

用法：
    python build_pyinstaller.py            # 构建 onedir 程序（默认，启动快）
    python build_pyinstaller.py onefile    # 构建单文件 exe（启动稍慢，便于分发）
    python build_pyinstaller.py clean      # 清理旧产物与构建缓存

与 build_fsp.py 完全独立：本脚本只写 dist_pyinstaller/ 与 build_pyinstaller/，
不触碰 fspack 的 dist/，两套产物可共存、互不影响。

产物：
    onedir  : dist_pyinstaller/FioriGo_v0114/FioriGo_v0114.exe + _internal/
    onefile : dist_pyinstaller/FioriGo_v0114.exe（单文件）

说明：
    - 入口 desktop/main.py 使用包导入（from shared.xxx / from desktop.xxx），
      用 --paths 项目根让 PyInstaller 解析 shared/ 与 desktop/ 两个包；
    - --noconsole：GUI 子系统，双击不弹黑色控制台窗口；
    - 不声明 DPI 感知，Windows 按系统缩放整体位图缩放界面，不受 DPI 变化影响；
    - PyInstaller 6.x + Python 3.12 不支持 Win7，目标机需 Win8+。
"""
from __future__ import annotations

import shutil
import subprocess
import sys

from build_common import EXE_NAME, ROOT, copy_runtime_resources, require_windows

DIST = ROOT / "dist_pyinstaller"


def _pyinstaller() -> tuple[list[str], str]:
    """返回 (调用前缀, 说明)。

    模块入口名是 ``PyInstaller``（大写 P），小写 ``pyinstaller`` 没有 __main__，
    用 ``-m pyinstaller`` 会误报“未安装”。这里以能否 import 为准，并用当前
    解释器执行 ``-m PyInstaller``，兼容 --user 安装（Scripts 不在 PATH）的情况。
    """
    probe = subprocess.run(
        [sys.executable, "-c", "import PyInstaller"],
        cwd=ROOT,
        check=False,
    )
    if probe.returncode == 0:
        return [sys.executable, "-m", "PyInstaller"], "当前解释器 -m PyInstaller"
    found = shutil.which("pyinstaller")
    if found:
        return [found], found
    print("未找到 PyInstaller。请先执行：pip install -r requirements-build-pyinstaller.txt")
    raise SystemExit(1)


def clean() -> None:
    for target in (DIST, ROOT / "build_pyinstaller"):
        if target.is_dir():
            shutil.rmtree(target)
            print("已删除目录:", target)
        elif target.is_file():
            target.unlink()
            print("已删除文件:", target)


def build(onefile: bool = False) -> int:
    pi_cmd, pi_desc = _pyinstaller()
    print("使用 PyInstaller:", pi_desc)
    icon = ROOT / "app.ico"
    cmd = list(pi_cmd)
    cmd += [
        "--noconfirm",
        "--clean",
        "--onefile" if onefile else "--onedir",
        "--noconsole",                # GUI 程序：不弹黑色控制台窗口（等价 fspack 的 -mwindows）
        "--name", EXE_NAME,
        "--distpath", str(DIST),          # 产物独立到 dist_pyinstaller/，不碰 fspack 的 dist/
        "--workpath", str(ROOT / "build_pyinstaller"),  # 构建缓存也隔离
        "--specpath", str(ROOT / "build_pyinstaller"),
        "--paths", str(ROOT),
    ]
    if icon.is_file():
        cmd += ["--icon", str(icon)]
    if onefile:
        # 单文件要把图标与资源内嵌进 exe（Windows 下 --add-data 分隔符是分号）
        cmd += ["--add-data", f"{icon};."] if icon.is_file() else []
        assets = ROOT / "assets"
        if assets.is_dir():
            cmd += ["--add-data", f"{assets};assets"]
    cmd += [str(ROOT / "desktop" / "main.py")]

    print(f"构建 PyInstaller {'onefile' if onefile else 'onedir'}:\n", " ".join(cmd), "\n")
    rc = subprocess.run(cmd, cwd=ROOT, check=False).returncode
    if rc == 0:
        if onefile:
            # onefile 的 exe 直接在 dist_pyinstaller/ 根，配置放同目录供用户编辑
            copy_runtime_resources(DIST)
        else:
            # onedir 的 exe 在 dist_pyinstaller/<EXE_NAME>/ 内，app_dir() 指向该目录
            copy_runtime_resources(DIST / EXE_NAME)
    return rc


def main() -> int:
    require_windows()
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    if mode == "clean":
        clean()
        return 0
    rc = build(onefile=(mode == "onefile"))
    if rc != 0:
        return rc
    print(f"完成。产物在 {DIST.relative_to(ROOT)}/。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
