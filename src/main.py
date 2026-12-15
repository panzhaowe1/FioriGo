# -*- coding: utf-8 -*-
"""FioriGo 入口。

安全底线：不保存、代填、传输任何账号密码；仅调用本地 Chrome 打开 URL。
多用户登录必须 PROFILE_MODE="isolated"，profile 按 客户×环境×身份 隔离。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# fspack 只按入口脚本自身的 import 推断 AppType；显式导入 tkinter 让打包
# loader 识别为 GUI 并以 -mwindows 子系统链接，避免运行时弹出黑色控制台窗口。
import tkinter  # noqa: F401

# fspack 打包后，入口由 runpy 从 dist/src/src/main.py 加载，而生成的 wrapper
# 只把 dist/src 放进 sys.path；这里显式把本文件所在的 src/ 放到最前，保证
# config / chrome / logger / ui 这些平铺导入在打包环境里也能解析。
_LOCAL_SRC = str(Path(__file__).resolve().parent)
if _LOCAL_SRC not in sys.path:
    sys.path.insert(0, _LOCAL_SRC)

from config import APP_VERSION, PROFILE_MODE, load_config, load_client_urls, app_dir  # noqa: E402
from chrome import find_chrome  # noqa: E402
from logger import setup_logging  # noqa: E402
from ui import App  # noqa: E402

# 环境显示名：底层 key 不变，只换「给用户看的马甲」
ENV_LABEL = {
    "cbc": "CBC",
    "starter": "S 系统",
    "customizing": "C 系统",
    "quality": "Q 系统",
    "development": "D 系统",
    "production": "P 系统",
}


def _read_json(path: Path, default):
    try:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return default


def _write_json(path: Path, data) -> None:
    try:
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


def _first(obj, names, default=""):
    for name in names:
        value = getattr(obj, name, None)
        if value is not None and value != "":
            return value
    return default


def _as_path(value, base: Path):
    if not value:
        return None
    p = value if isinstance(value, Path) else Path(value)
    return p if p.is_absolute() else base / p


def _human_desc(env_key: str, fallback: str) -> str:
    return ENV_LABEL.get((env_key or "").strip().lower(), f"{fallback} 环境")


def _adapt_entries(entries, systems, clients, base: Path):
    """补齐 ui 需要的字段；profile 按 客户×环境×身份 隔离。"""
    name_to_key = {
        str(getattr(s, "name", "")).strip().lower():
        str(getattr(s, "key", "")).strip().lower()
        for s in systems
    }
    env_to_client = {}
    for c in clients:
        for raw in c.get("environments", []):
            ek = name_to_key.get(str(raw).strip().lower(), str(raw).strip().lower())
            env_to_client.setdefault(ek, c["id"])

    for entry in entries:
        env_key = _first(entry, ("env_key", "system_key", "system", "env"), "")
        identity_id = _first(entry, ("identity_id", "identity", "id"), "")
        key = _first(entry, ("key",), "")
        env_name = _first(entry, ("env_name", "env_display", "name"), env_key)

        fixes = {
            "key": key or f"{env_key}_{identity_id}",
            "env_key": env_key,
            "env_name": env_name,
            "identity_display": _first(
                entry, ("identity_display", "identity_label", "label"),
                str(identity_id or "默认"),
            ),
            "url": _first(entry, ("url", "launch_url"), ""),
            "icon_key": _first(entry, ("icon_key",), env_key),
            "desc_text": _human_desc(env_key, env_name),
        }
        for name, value in fixes.items():
            try:
                object.__setattr__(entry, name, value)
            except Exception:
                pass

        # 每个「客户×环境×身份」独立 profile 目录，杜绝登录态串味
        cid = getattr(entry, "client_id", None) or env_to_client.get(
            str(env_key).lower(), "default"
        )
        try:
            object.__setattr__(entry, "client_id", cid)
            object.__setattr__(
                entry, "profile_dir",
                base / "profiles" / f"{cid}_{env_key}_{identity_id or 'default'}",
            )
        except Exception:
            pass
    return entries


def main() -> None:
    base = Path(app_dir())
    systems, entries, warning = load_config()
    log = setup_logging()

    chrome_path = find_chrome()
    chrome_error = "" if chrome_path else "未检测到本机 Google Chrome，请先安装 Chrome。"
    if chrome_path:
        chrome_path = Path(chrome_path)

    clients_data = _read_json(base / "clients.json", {})
    clients = clients_data.get("clients") or []
    if not clients:
        clients = [{
            "id": "default",
            "name": "默认客户",
            "icon": None,
            "environments": [getattr(s, "name", "") for s in systems],
        }]

    layout = _read_json(base / "layout.json", {})
    entries = _adapt_entries(entries, systems, clients, base)
    client_urls = load_client_urls()

    def save_layout(data) -> None:
        _write_json(base / "layout.json", data)

    log.info(
        "启动 v%s | 客户 %d | 环境 %d | 启动项 %d | 模式 %s",
        APP_VERSION, len(clients), len(systems), len(entries), PROFILE_MODE,
    )

    app = App(
        systems, entries, chrome_path, chrome_error, warning, log,
        clients=clients, layout=layout, env_labels=ENV_LABEL,
        client_urls=client_urls, on_layout_change=save_layout,
    )
    app.mainloop()


if __name__ == "__main__":
    main()