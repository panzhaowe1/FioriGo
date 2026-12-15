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

import os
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


def _build_env() -> dict[str, str]:
    """构造打包子进程环境变量。

    fspack 编译 C loader 时会调用 gcc/windres。若这些可执行文件位于含空格的
    路径（如 winget 把 WinLibs 装到 ``C:\\Program Files\\WinGet\\...``），gcc
    内部拼链接命令会把路径按空格截断，报 ``cannot find C:/Program``。
    因此这里优先挑选路径“不含空格”的 gcc/windres，把它们所在目录放到 PATH
    最前面；找不到时保留原 PATH 不动。
    另外，fspack 生成 NSIS 安装包依赖 ``makensis.exe``，winget 安装的 NSIS Bin
    不一定在 PATH 中，这里一并补进去。
    """
    env = os.environ.copy()
    if sys.platform != "win32":
        return env

    preferred_dirs: list[str] = []
    for name in ("gcc.exe", "windres.exe"):
        candidates: list[str] = []
        seen: set[str] = set()
        # 收集 PATH 上所有同名可执行文件
        for part in env.get("PATH", "").split(os.pathsep):
            if not part:
                continue
            candidate = os.path.join(part, name)
            if os.path.isfile(candidate):
                real = os.path.realpath(candidate)
                if real.lower() not in seen:
                    seen.add(real.lower())
                    candidates.append(candidate)
        # 额外探测常见无空格安装位置（MSYS2 UCRT64）
        for extra in (r"C:\msys64\ucrt64\bin", r"C:\msys64\mingw64\bin"):
            candidate = os.path.join(extra, name)
            if os.path.isfile(candidate):
                real = os.path.realpath(candidate)
                if real.lower() not in seen:
                    seen.add(real.lower())
                    candidates.append(candidate)
        # 优先无空格路径
        clean = next((c for c in candidates if " " not in c), None)
        if clean:
            clean_dir = os.path.dirname(clean)
            if clean_dir.lower() not in {d.lower() for d in preferred_dirs}:
                preferred_dirs.append(clean_dir)

    # fspack 生成 NSIS 安装包时调用 makensis.exe；winget 安装的 NSIS Bin
    # 默认不在 PATH 中，显式补进去（makensis 由 fspack 以完整路径/引号调用，
    # 路径含空格不会触发 gcc 那种命令拼接被截断的问题）。
    nsis_dirs: list[str] = []
    for extra in (r"C:\Program Files (x86)\NSIS\Bin", r"C:\Program Files\NSIS\Bin"):
        if os.path.isfile(os.path.join(extra, "makensis.exe")):
            nsis_dirs.append(extra)

    all_prepended = preferred_dirs + nsis_dirs
    if all_prepended:
        # 去重且保持顺序，放到 PATH 前面
        ordered: list[str] = []
        for d in all_prepended + env.get("PATH", "").split(os.pathsep):
            if d and d.lower() not in {x.lower() for x in ordered}:
                ordered.append(d)
        env["PATH"] = os.pathsep.join(ordered)
        if preferred_dirs:
            print("打包使用无空格工具链目录:", ", ".join(preferred_dirs))
        if nsis_dirs:
            print("补充 NSIS 工具目录:", ", ".join(nsis_dirs))
        print()
    return env


# 运行时资源：fspack 会把整个项目复制进 dist/src，但 app_dir() 在打包态
# 指向 exe 所在的 dist/ 根目录。这里把程序真正要读的配置和图标补到根目录，
# 保证双击 exe 时能加载到系统列表和图标。
DIST_RUNTIME_FILES = (
    "systems.json",
    "clients.json",
    "identities.json",
    "layout.json",
    "app.ico",
)
DIST_RUNTIME_DIRS = ("assets",)


def _copy_runtime_resources() -> None:
    dist = ROOT / "dist"
    if not dist.is_dir():
        return
    for name in DIST_RUNTIME_FILES:
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, dist / name)
    for name in DIST_RUNTIME_DIRS:
        src = ROOT / name
        dst = dist / name
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)


def build_exe() -> int:
    cmd = _fspack() + [
        "b", str(ROOT),
        "--target", TARGET,
        "--py-version", PY_VERSION,
    ]
    print("构建 exe:\n", " ".join(cmd), "\n")
    rc = subprocess.run(cmd, cwd=ROOT, check=False, env=_build_env()).returncode
    if rc == 0:
        _copy_runtime_resources()
    return rc


def build_installer() -> int:
    cmd = _fspack() + [
        "p", str(ROOT),
        "--format", "nsis",
        "--no-build",
    ]
    print("生成 NSIS 安装包:\n", " ".join(cmd), "\n")
    return subprocess.run(cmd, cwd=ROOT, check=False, env=_build_env()).returncode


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
