# -*- coding: utf-8 -*-
"""跨平台目录约定（桌面端 / 移动端共用）。

- 桌面端：配置与状态跟随 exe 或项目根目录；日志写入用户主目录。
- 移动端（Kivy / Android）：只读资源与可写数据分离，日志写入应用私有目录。

本模块只依赖标准库，Kivy 未安装时也能被 shared/config.py 安全导入。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def is_android() -> bool:
    """Android 上 sys.platform 为 'android'。"""
    return str(sys.platform).lower().startswith("android")


def is_mobile() -> bool:
    return is_android() or str(sys.platform).lower() == "ios"


def project_root() -> Path:
    """源码态项目根目录：shared/ 位于其下一层。"""
    return Path(__file__).resolve().parent.parent


def app_root() -> Path:
    """运行时只读资源根目录。

    打包态（PyInstaller / fspack）指向 exe 所在目录；源码态指向项目根；
    Android 上 Kivy 的资源由 p4a 解包到应用私有目录，工作目录即该目录。
    """
    if getattr(sys, "frozen", False):
        return Path(os.path.dirname(os.path.abspath(sys.executable)))
    if is_mobile():
        return Path.cwd()
    return project_root()


def user_data_dir() -> Path:
    """可写用户数据目录（配置、状态、隔离 profile）。

    桌面端沿用「与 exe 同目录」的历史行为；移动端可用 FIORIGO_DATA_DIR
    覆盖，默认落在应用私有工作目录。
    """
    if is_mobile():
        override = os.environ.get("FIORIGO_DATA_DIR")
        return Path(override) if override else Path.cwd()
    return app_root()


def log_dir() -> str:
    """可写日志目录，返回字符串以兼容既有调用方。"""
    if is_mobile():
        return str(user_data_dir() / "logs")
    return os.path.join(os.path.expanduser("~"), "FioriGo_logon_logs")


def icon_dir() -> Path:
    """环境图标目录；兼容打包态 _MEIPASS 与源码态项目根。"""
    if getattr(sys, "frozen", False):
        candidates = [
            app_root() / "assets" / "icons",
            Path(getattr(sys, "_MEIPASS", app_root())) / "assets" / "icons",
        ]
    elif is_mobile():
        candidates = [app_root() / "assets" / "icons"]
    else:
        candidates = [project_root() / "assets" / "icons"]

    for path in candidates:
        if path.is_dir():
            return path
    return candidates[0]
