# -*- coding: utf-8 -*-

"""
Chrome 检测与启动。

- 调用本机已安装 Google Chrome，不内嵌内核、不打包浏览器；
- 普通窗口启动，保留地址栏；
- 窗口模式由 config.WINDOW_MODE 控制：
    normal     = 普通窗口，沿用 ui.py 传入的尺寸/位置
    maximized  = 最大化窗口（推荐，保留地址栏和标签页）
    fullscreen = 全屏（F11 效果，隐藏地址栏）
    kiosk      = 信息亭模式，完全全屏且无浏览器 UI
- shared 模式复用本机 Chrome 默认 Profile；
- isolated 模式每套环境使用独立 --user-data-dir。

注意：当 Chrome 已在运行时，Windows 上新的启动参数通常会被忽略，
Chrome 只会把 URL 交给已运行的实例作为新标签页打开。
因此 maximized/fullscreen 在“冷启动”时最可靠。
"""

from __future__ import annotations

import os
import shutil
import subprocess

from pathlib import Path

from shared.config import WINDOW_MODE


CHROME_EXE = "chrome.exe"

CHROME_COMMON_FLAGS = [
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-session-crashed-bubble",
    # ↓ 性能：削减 Chrome 自身后台网络活动，不影响页面资源缓存
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--disable-default-apps",
    "--no-pings",
    "--metrics-recording-only",
    "--disable-features=OptimizationHints,MediaRouter",
]

_WINDOW_FLAGS = {
    "normal": [],
    "maximized": ["--start-maximized"],
    "fullscreen": ["--start-fullscreen"],
    "kiosk": ["--kiosk", "--start-fullscreen"],
}


def _candidate_paths() -> list[Path]:
    result: list[Path] = []
    seen: set[str] = set()

    def add(value: object) -> None:
        if not value:
            return

        text = str(value).strip().strip('"')

        if not text:
            return

        path = Path(text)
        key = str(path).lower()

        if key not in seen:
            seen.add(key)
            result.append(path)

    # Windows 注册表 App Paths
    try:
        import winreg  # Windows only

        locations = (
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe",
            ),
            (
                winreg.HKEY_CURRENT_USER,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe",
            ),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe",
            ),
        )

        for hive, subkey in locations:
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    add(winreg.QueryValueEx(key, "")[0])
            except OSError:
                continue

    except ImportError:
        pass

    # 常见安装路径
    for env_name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env_name)

        if base:
            add(Path(base) / "Google" / "Chrome" / "Application" / CHROME_EXE)

    user_profile = os.environ.get("USERPROFILE") or str(Path.home())

    add(
        Path(user_profile)
        / "AppData"
        / "Local"
        / "Google"
        / "Chrome"
        / "Application"
        / CHROME_EXE
    )

    found = shutil.which(CHROME_EXE) or shutil.which("chrome")
    add(found)

    return result


def find_chrome() -> Path | None:
    """返回本机 Chrome 可执行文件路径；未安装返回 None。"""
    for path in _candidate_paths():
        try:
            if path.is_file():
                return path
        except OSError:
            continue

    return None


def open_system(
    chrome: Path,
    url: str,
    profile_dir: Path | None,
    window_position: tuple[int, int] | None = None,
    window_size: tuple[int, int] | None = None,
) -> tuple[bool, str]:
    """
    用 Chrome 打开 URL。

    profile_dir is None:
        使用本机 Chrome 默认 Profile，复用现有登录态，速度最快。

    profile_dir is not None:
        使用独立 --user-data-dir，实现环境间登录态隔离。
    """
    if not url:
        return False, "该环境未配置 URL，请先编辑 systems.json"

    args = [str(chrome)]

    if profile_dir is not None:
        try:
            profile_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return False, f"无法创建 Chrome Profile 目录：{exc}"

        args.append(f"--user-data-dir={profile_dir}")

    args.extend(CHROME_COMMON_FLAGS)

    mode = str(WINDOW_MODE or "normal").strip().lower()
    window_flags = _WINDOW_FLAGS.get(mode, _WINDOW_FLAGS["normal"])

    if window_flags:
        args.extend(window_flags)
    else:
        # normal 模式沿用 ui.py 传入的尺寸/位置
        if window_size:
            args.append(f"--window-size={window_size[0]},{window_size[1]}")

        if window_position:
            args.append(f"--window-position={window_position[0]},{window_position[1]}")

    args.append(url)

    flags = 0

    if os.name == "nt":
        flags = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )

    try:
        subprocess.Popen(args, creationflags=flags, close_fds=True)
        return True, ""
    except OSError as exc:
        return False, f"启动 Chrome 失败：{exc}"