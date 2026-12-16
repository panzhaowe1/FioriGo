# -*- coding: utf-8 -*-
"""FioriGo 配置与数据模型。
安全底线：本程序不保存、代填、传输任何账号密码。
登录态完全由 Chrome Profile 目录承载；程序只决定「用哪个 profile 开哪个 URL」。
"""

from __future__ import annotations

import json
import os
import re
import sys

from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path

# ---------------- 全局常量 ----------------

APP_NAME = "FioriGo"
APP_NAME_CN = "飞驰"
APP_VERSION = "0.1.12"
APP_VERSION_TAG = "v0112"
HEALTH_TIMEOUT = 4.0
WINDOW_MODE = "maximized"          # normal / maximized / fullscreen / kiosk
PROFILE_MODE = "isolated"          # shared / isolated；多登录态必须 isolated
DEFAULT_IDENTITY = "__default__"
SYSTEMS_FILE = "systems.json"
STATE_FILE = "identities.json"
PROFILES_DIR = "profiles"
AUTHOR = "Eric PAN 潘钊炜"

# ---------------- 路径 ----------------

def app_dir() -> str:
    """与 exe 同目录的应用根目录；开发态返回项目根目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def systems_path() -> str:
    return os.path.join(app_dir(), SYSTEMS_FILE)


def state_path() -> str:
    return os.path.join(app_dir(), STATE_FILE)


def app_icon_path() -> str:
    """🔧 修复：打包态 ico 在 _MEIPASS 根目录，开发态在项目根。"""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", app_dir())
        p = os.path.join(base, "app.ico")
        if os.path.exists(p):
            return p
    return os.path.join(app_dir(), "app.ico")


def icon_dir() -> Path:
    """环境图标目录。

    ui.py 里是 `base / f"{system.key}.png"`，所以必须返回 Path，不能返回 str。
    同时兼容两种目录位置，图标缺失时也不崩溃（ui.py 内部有 is_file() 检查）。
    """
    if getattr(sys, "frozen", False):
        candidates = [
            Path(app_dir()) / "assets" / "icons",
            Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
            / "assets" / "icons",
        ]
    else:
        here = Path(__file__).resolve().parent
        candidates = [
            here.parent / "assets" / "icons",   # 项目根目录/assets/icons
            here / "assets" / "icons",          # src/assets/icons
        ]
    for p in candidates:
        if p.is_dir():
            return p
    return candidates[0]


def log_dir() -> str:
    return os.path.join(os.path.expanduser("~"), "FioriGo_logon_logs")


def _safe_name(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]", "_", str(value)) or "_"


def profile_dir_for_identity(system_name: str, identity_id: str,
                             explicit: Optional[str] = None) -> str:
    """生成该身份的隔离 profile 绝对路径；显式指定优先。"""
    if explicit:
        p = explicit
    elif identity_id == DEFAULT_IDENTITY:
        p = os.path.join(PROFILES_DIR, f"{_safe_name(system_name)}_default")
    else:
        p = os.path.join(PROFILES_DIR,
                         f"{_safe_name(system_name)}_{_safe_name(identity_id)}")
    return p if os.path.isabs(p) else os.path.join(app_dir(), p)


def effective_profile(system_name: str, identity_id: str,
                      explicit: Optional[str] = None) -> Optional[str]:
    """shared 模式返回 None（不传 --user-data-dir）；isolated 返回目录。"""
    if PROFILE_MODE == "shared":
        return None
    return profile_dir_for_identity(system_name, identity_id, explicit)


# 🆕 新增：环境名 -> 图标文件名，供 bak 的 key / icon_key 共用
def _icon_key(name: str) -> str:
    return str(name).strip().lower().replace(" ", "_")


# ---------------- 数据模型 ----------------

@dataclass
class IdentityDef:
    id: str
    label: str
    profile: Optional[str] = None


@dataclass
class SystemDef:
    name: str
    url: str
    identities: list = field(default_factory=list)
    explicit_profile: Optional[str] = None

    # 🆕 新增：bak 的 _load_icons() 用 system.key 拼图标文件名
    @property
    def key(self) -> str:
        return _icon_key(self.name)


@dataclass
class LaunchEntry:
    system: str
    identity_id: str
    label: str
    title: str
    url: str
    profile_dir: Optional[str] = None

    # 🆕 新增：以下四个 property 补齐 bak 卡片代码用到的字段
    @property
    def icon_key(self) -> str:
        return _icon_key(self.system)

    @property
    def env_name(self) -> str:
        return self.system

    @property
    def description(self) -> str:
        m = re.match(r"https?://([^/]+)", self.url or "")
        return m.group(1) if m else self.title

    @property
    def identity_display(self) -> str:
        return self.label


# ---------------- 状态读写（identities.json，程序自维护） ----------------

def load_state() -> tuple[dict, str]:
    """返回 (state_dict, warning)。文件缺失或损坏时不崩溃。"""
    p = state_path()
    if not os.path.exists(p):
        return {}, ""
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}, f"{STATE_FILE} 根节点不是对象，已忽略"
        return data, ""
    except Exception as exc:
        return {}, f"无法读取 {STATE_FILE}：{exc}"


# ⚠️ 补全：原子写，避免半截文件
def save_state(state: dict) -> None:
    p = state_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


# ⚠️ 补全：systems.json 里 identities 字段 -> IdentityDef 列表
def _identities_from_mapping(mapping) -> list:
    if not mapping:
        return []
    if isinstance(mapping, dict):
        iterable = [
            ({"id": k, "label": v} if not isinstance(v, dict) else {"id": k, **v})
            for k, v in mapping.items()
        ]
    elif isinstance(mapping, list):
        iterable = mapping
    else:
        return []
    out = []
    for item in iterable:
        if not isinstance(item, dict):
            continue
        iid = str(item.get("id") or "")
        if not iid:
            continue
        out.append(IdentityDef(iid, str(item.get("label") or iid), item.get("profile")))
    return out


# ---------------- 配置装配 ----------------

def _normalize_legacy_systems(raw):
    """兼容旧版 systems.json 的外层结构：
    1) 真实环境可能包在顶层 "systems" 键里；
    2) 顶层 "_xxx" 是说明文字，不是环境。
    """
    if not isinstance(raw, dict):
        return raw
    if isinstance(raw.get("systems"), dict):
        raw = raw["systems"]
    return {k: v for k, v in raw.items() if not str(k).startswith("_")}


def load_client_urls() -> dict:
    """读取 systems.json 顶层的 clients 段：按客户定制环境地址。

    结构：
      {
        "systems": { "CBC": "兜底URL", ... },
        "clients": { "customer_a": { "CBC": "客户专属URL", ... }, ... }
      }
    返回 {(client_id, env_key_lower): url}；未定制的客户/环境不返回，
    由调用方回退到全局 systems 段。
    """
    result: dict = {}
    path = systems_path()
    if not os.path.exists(path):
        return result
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return result
    if not isinstance(raw, dict):
        return result
    clients = raw.get("clients") or {}
    if not isinstance(clients, dict):
        return result
    for cid, envs in clients.items():
        if not isinstance(envs, dict):
            continue
        for name, url in envs.items():
            if isinstance(url, str) and url.strip():
                result[(str(cid).strip().lower(), str(name).strip().lower())] = url.strip()
    return result


def load_config() -> tuple[list, list, str]:
    """返回 (systems, entries, warning)。
    规则：
    - systems.json 只提供环境名与 URL，是静态配置；
    - identities.json 是身份槽位的事实来源，由程序维护；
    - 首次运行若某环境无槽位，自动补 __default__，老配置开箱即用。
    """
    warnings = []
    raw = {}
    sp = systems_path()
    if os.path.exists(sp):
        try:
            with open(sp, "r", encoding="utf-8") as f:
                raw = json.load(f)
            raw = _normalize_legacy_systems(raw)
            if not isinstance(raw, dict):
                raw = {}
                warnings.append(f"{SYSTEMS_FILE} 根节点不是对象，已忽略")
        except Exception as exc:
            warnings.append(f"无法读取 {SYSTEMS_FILE}：{exc}")
    else:
        warnings.append(f"未找到 {SYSTEMS_FILE}，请使用示例文件填写环境地址")

    state, state_warn = load_state()
    if state_warn:
        warnings.append(state_warn)

    systems = []
    need_write = False

    for name, cfg in raw.items():
        if isinstance(cfg, str):
            url, explicit_profile, static_ids = cfg, None, {}
        elif isinstance(cfg, dict):
            url = str(cfg.get("url", ""))
            explicit_profile = cfg.get("profile") or None
            static_ids = cfg.get("identities") or {}
        else:
            warnings.append(f"环境 {name} 配置格式无法识别，已跳过")
            continue

        if not url:
            warnings.append(f"环境 {name} 未配置 url，已跳过")
            continue

        static_defs = _identities_from_mapping(static_ids)

        if isinstance(state.get(name), list) and state[name]:
            slots = state[name]
        else:
            if not static_defs:
                static_defs = [IdentityDef(DEFAULT_IDENTITY, "默认", None)]
            slots = [{"id": d.id, "label": d.label, "profile": d.profile}
                     for d in static_defs]
            state[name] = slots
            need_write = True

        norm = []
        for s in slots:
            if not isinstance(s, dict):
                continue
            iid = str(s.get("id") or DEFAULT_IDENTITY)
            norm.append({
                "id": iid,
                "label": str(s.get("label") or iid),
                "profile": s.get("profile") or None,
            })

        state[name] = norm
        systems.append(SystemDef(
            name=str(name),
            url=url,
            identities=[IdentityDef(x["id"], x["label"], x["profile"]) for x in norm],
            explicit_profile=explicit_profile,
        ))

    if need_write:
        try:
            save_state(state)
        except Exception as exc:
            warnings.append(f"无法写入 {STATE_FILE}：{exc}")

    return systems, build_entries(systems), "；".join(warnings)


def build_entries(systems: list) -> list:
    entries = []
    for s in systems:
        for ident in s.identities:
            entries.append(LaunchEntry(
                system=s.name,
                identity_id=ident.id,
                label=ident.label,
                title=f"{s.name} · {ident.label}",
                url=s.url,
                profile_dir=effective_profile(
                    s.name, ident.id, ident.profile or s.explicit_profile),
            ))
    return entries
