# -*- coding: utf-8 -*-
"""移动端系统浏览器调用。

登录统一交给系统浏览器：不内嵌 WebView，不做按环境的 Cookie 隔离
（这是与桌面端 Chrome Profile 隔离最显著的差异，已明确接受）。
"""
from __future__ import annotations

import webbrowser

from kivy.utils import platform


def open_in_system_browser(url: str) -> tuple[bool, str]:
    """用系统浏览器打开 URL，返回 (是否成功, 给用户的提示)。"""
    if not url:
        return False, "该环境未配置 URL"

    try:
        if platform == "android":
            from jnius import autoclass

            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
            PythonActivity.mActivity.startActivity(intent)
            return True, ""

        # iOS 仅预留：webbrowser 在 iOS 上走 UIApplication，后续按需细化。
        webbrowser.open(url)
        return True, ""
    except Exception as exc:
        return False, f"打开系统浏览器失败：{exc}"
