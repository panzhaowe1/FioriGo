# -*- coding: utf-8 -*-
"""主题定义与偏好读写（小彩蛋功能）。

四套主题：classic / slate / midnight / mist。每套只覆盖 ui.py 里的颜色常量，
不触碰布局、字号、DPI 逻辑。切换后提示重启生效，避免动态换肤的复杂度。

偏好文件：%LOCALAPPDATA%\\FioriGo\\theme.json（按 Windows 用户隔离，且可写）。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULT_THEME = "slate"

# 每套主题给出需要覆盖的 ui 颜色常量。未列出的键沿用 ui.py 模块级默认值。
# 标题栏相关键（TITLEBAR_* / BRAND_BLOCK）由 ui.py 读取，这里一并给出。
_THEMES: dict[str, dict[str, str]] = {
    "classic": {
        "BG": "#FAFBFC",
        "STAGE_BG": "#FFFFFF",
        "STAGE_EDGE": "#FAFAFA",
        "ENV_BAR_BG": "#F5F6F8",
        "CARD_BG": "#FFFFFF",
        "FOOTER_BG": "#FFFFFF",
        "BORDER": "#E5E7EB",
        "HAIRLINE": "#E8EBF0",
        "TEXT": "#1F2933",
        "MUTED": "#8A94A6",
        "WARN_BG": "#FEF7E0",
        "WARN_FG": "#B06000",
        "ERROR_BG": "#FCE8E6",
        "ERROR_FG": "#C5221F",
        "TITLEBAR_BG": "#FFFFFF",
        "TITLEBAR_FG": "#8A94A6",
        "TITLEBAR_BTN_FG": "#8A94A6",
        "TITLEBAR_ACTIVE": "#F5F6F8",
        "BRAND_BLOCK": "",  # 空 = 不显示产品色块
    },
    "slate": {
        "BG": "#FAFBFC",
        "STAGE_BG": "#FFFFFF",
        "STAGE_EDGE": "#F7F8FA",
        "ENV_BAR_BG": "#F2F4F7",
        "CARD_BG": "#FFFFFF",
        "FOOTER_BG": "#FFFFFF",
        "BORDER": "#B8C2CC",
        "HAIRLINE": "#D5DCE4",
        "TEXT": "#1F2933",
        "MUTED": "#6B7686",
        "WARN_BG": "#FEF7E0",
        "WARN_FG": "#B06000",
        "ERROR_BG": "#FCE8E6",
        "ERROR_FG": "#C5221F",
        "TITLEBAR_BG": "#2B3440",
        "TITLEBAR_FG": "#E8EBF0",
        "TITLEBAR_BTN_FG": "#C8D0DA",
        "TITLEBAR_ACTIVE": "#3B4757",
        "BRAND_BLOCK": "#2F6FEB",
    },
    "midnight": {
        "BG": "#1E2430",
        "STAGE_BG": "#252C3A",
        "STAGE_EDGE": "#212837",
        "ENV_BAR_BG": "#2B3342",
        "CARD_BG": "#252C3A",
        "FOOTER_BG": "#1E2430",
        "BORDER": "#3C4659",
        "HAIRLINE": "#333D4E",
        "TEXT": "#E6EAF0",
        "MUTED": "#98A4B8",
        "WARN_BG": "#3A3020",
        "WARN_FG": "#F0C674",
        "ERROR_BG": "#3A2326",
        "ERROR_FG": "#FF8A80",
        "TITLEBAR_BG": "#151A23",
        "TITLEBAR_FG": "#D7DEE8",
        "TITLEBAR_BTN_FG": "#98A4B8",
        "TITLEBAR_ACTIVE": "#2A3341",
        "BRAND_BLOCK": "#2F6FEB",
    },
    "mist": {
        "BG": "#F4F6FA",
        "STAGE_BG": "#FFFFFF",
        "STAGE_EDGE": "#F0F3F8",
        "ENV_BAR_BG": "#EDF1F6",
        "CARD_BG": "#FFFFFF",
        "FOOTER_BG": "#F7F9FC",
        "BORDER": "#AEB9C6",
        "HAIRLINE": "#DCE3EC",
        "TEXT": "#1F2933",
        "MUTED": "#6B7686",
        "WARN_BG": "#FEF7E0",
        "WARN_FG": "#B06000",
        "ERROR_BG": "#FCE8E6",
        "ERROR_FG": "#C5221F",
        "TITLEBAR_BG": "#3A4655",
        "TITLEBAR_FG": "#E8EBF0",
        "TITLEBAR_BTN_FG": "#C8D0DA",
        "TITLEBAR_ACTIVE": "#4A5869",
        "BRAND_BLOCK": "#2F6FEB",
    },
}

THEME_NAMES = tuple(_THEMES)


def theme_names() -> tuple[str, ...]:
    return THEME_NAMES


def _prefs_path() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "FioriGo" / "theme.json"
    return Path.home() / ".fiorigo" / "theme.json"


def load_theme() -> str:
    """读取偏好；文件缺失/损坏/未知主题时返回默认。"""
    try:
        data = json.loads(_prefs_path().read_text(encoding="utf-8"))
        name = str(data.get("theme", "")).lower()
        if name in _THEMES:
            return name
    except (OSError, ValueError, TypeError):
        pass
    return DEFAULT_THEME


def save_theme(name: str) -> bool:
    """保存偏好。失败（无写权限等）返回 False，不影响运行。"""
    if name not in _THEMES:
        return False
    try:
        path = _prefs_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"theme": name}, ensure_ascii=False), encoding="utf-8")
        return True
    except OSError:
        return False


def apply_theme_to(module, name: str) -> None:
    """把主题的色值写入 ui 模块的全局常量；未知主题按默认处理。

    用 setattr 修改模块级变量，ui.py 里所有引用这些常量的地方无需改动。
    """
    palette = _THEMES.get(name, _THEMES[DEFAULT_THEME])
    for key, value in palette.items():
        setattr(module, key, value)
    # STATUS_COLORS 里的 MUTED 跟随主题，避免深色主题下未配置状态点过暗
    muted = palette["MUTED"]
    status = dict(getattr(module, "STATUS_COLORS", {}))
    status["unconfigured"] = muted
    status["checking"] = muted
    status["unknown"] = muted
    setattr(module, "STATUS_COLORS", status)
    setattr(module, "CURRENT_THEME", name)
