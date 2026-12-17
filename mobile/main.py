# -*- coding: utf-8 -*-
"""FioriGo 移动端入口（Kivy，Android 优先）。

安全底线与桌面端一致：不保存、不代填、不传输任何账号密码，登录交给系统浏览器。
与桌面端不同，移动端不做 Chrome Profile 隔离——整机共用一个系统浏览器登录态。
"""
from __future__ import annotations

import json
import sys
from functools import partial
from pathlib import Path

# 源码态从仓库根解析 shared 包；Android 打包时需把 shared/ 复制进 mobile/。
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kivy.app import App
from kivy.factory import Factory
from kivy.properties import ListProperty, StringProperty
from kivy.resources import resource_find
from kivy.uix.boxlayout import BoxLayout

from shared.config import APP_VERSION
from shared.paths import user_data_dir

from browser import open_in_system_browser

CONFIG_NAME = "systems.json"
BUNDLED_CONFIG = "assets/systems.example.json"


def _extract_systems(raw: object) -> list[tuple[str, str]]:
    """从配置对象里取出 (环境名, URL) 列表，跳过无效项。"""
    if not isinstance(raw, dict):
        return []
    systems = raw.get("systems")
    if not isinstance(systems, dict):
        return []
    result: list[tuple[str, str]] = []
    for name, url in systems.items():
        text = str(url).strip()
        if text.startswith(("http://", "https://")):
            result.append((str(name), text))
    return result


def _load_systems() -> list[tuple[str, str]]:
    """优先读可写数据目录的用户配置，缺失时回退到随包携带的示例配置。"""
    path = Path(user_data_dir()) / CONFIG_NAME
    if path.is_file():
        try:
            return _extract_systems(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    bundled = resource_find(BUNDLED_CONFIG)
    if bundled:
        try:
            raw = json.loads(Path(bundled).read_text(encoding="utf-8"))
            return _extract_systems(raw)
        except (OSError, ValueError):
            pass
    return []


class RootWidget(BoxLayout):
    """根布局：顶部标题 + 状态说明 + 环境卡片列表。"""

    systems = ListProperty([])
    status = StringProperty(f"v{APP_VERSION} · 点击环境用系统浏览器打开")

    def on_systems(self, instance, value) -> None:
        cards = self.ids.cards
        cards.clear_widgets()
        if not value:
            self.status = "未找到环境配置，请检查 systems.json"
            return
        for name, url in value:
            card = Factory.SystemCard(text=name)
            card.bind(on_press=partial(self._on_card_pressed, url))
            cards.add_widget(card)

    def _on_card_pressed(self, url: str, *args) -> None:
        ok, message = open_in_system_browser(url)
        if not ok:
            self.status = message
        else:
            self.status = f"已交给系统浏览器：{url}"


class FioriGoMobileApp(App):
    title = f"飞驰 FioriGo v{APP_VERSION}"
    kv_file = "ui.kv"

    def build(self):
        root = RootWidget()
        root.systems = _load_systems()
        return root


if __name__ == "__main__":
    FioriGoMobileApp().run()
