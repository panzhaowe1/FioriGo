# -*- coding: utf-8 -*-
"""
FioriGo — 极简客户/环境导航 UI

设计原则：
- 横幅是中性舞台，颜色由客户 LOGO 自带；顶部 2px 签名线是唯一品牌色出口
- 客户身份只在顶部出现一次（LOGO 自带字标时不再叠加文字），详情卡只说环境
- 蓝色只表示「当前」，状态色只表示健康，工具区全中性
- 点击环境图标/详情卡即按当前身份打开系统
- 环境胶囊最多 3 个，hover 显示 ⠿ 手柄可拖拽排序，其余收进「更多」下拉
"""
from __future__ import annotations

import os
import queue
import random
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any
from urllib.parse import urlsplit

from shared.config import APP_VERSION, APP_NAME_CN, AUTHOR, app_icon_path
from shared.health import check_one, HealthResult, STATUS_OK
from shared.paths import icon_dir, log_dir
from PIL import Image, ImageTk

# ---------------- 视觉常量：唯一「素白」方案 ----------------
# 不再提供主题切换；颜色固定，保证任何背景下方角窗口边线连续、无深色主题黑边。
TITLEBAR_BG = "#F7F8FA"
TITLEBAR_FG = "#6B7686"
TITLEBAR_BTN_FG = "#8A94A6"
TITLEBAR_ACTIVE = "#ECEFF3"

WIN_W = 390
WIN_H = 280
PAD = 12
TITLEBAR_H = 30          # 自绘标题栏高度
# 不再用 SetWindowRgn 裁圆角：区域裁剪会切断 1px 边框并吃掉原生阴影。
# 保持方角，由 DWM 负责轻量投影。

OPEN_CHECK_TIMEOUT = 2.0    # 打开前即时检查的超时：同步执行，短一些避免卡界面

ACCENT = "#2F6FEB"          # 产品蓝：只表示「当前」与关灯游戏的亮点
BG = "#FAFBFC"
STAGE_BG = "#FFFFFF"        # 展示区中心：纯白
STAGE_EDGE = "#F7F8FA"      # 展示区边缘：极浅灰，形成中心亮/边缘暗的画廊纵深
ENV_BAR_BG = "#F2F4F7"      # 环境选择区：灰底控件条
CARD_BG = "#FFFFFF"         # 详情区
FOOTER_BG = "#FFFFFF"
BORDER = "#D6DEE7"
HAIRLINE = "#D5DCE4"
TEXT = "#1F2933"
MUTED = "#6B7686"

WARN_BG = "#FEF7E0"
WARN_FG = "#B06000"
ERROR_BG = "#FCE8E6"
ERROR_FG = "#C5221F"

# 健康状态点：交通灯式红绿——饱和清晰但不刺眼
STATUS_GREEN = "#16A34A"   # 正常：亮绿
STATUS_RED = "#D92D20"     # 非正常：亮红（含 warn，统一红灯）

STATUS_COLORS = {
    "ok": STATUS_GREEN,
    "warn": STATUS_RED,
    "warning": STATUS_RED,
    "error": STATUS_RED,
    "unreachable": STATUS_RED,
    "network": STATUS_RED,
    "ssl": STATUS_RED,
    "unconfigured": MUTED,
    "checking": MUTED,
    "unknown": MUTED,
}

DOT_FONT = ("Microsoft YaHei UI", 11, "bold")   # 状态灯圆点：放大加粗，一眼可辨

ENV_HINT = {
    "cbc": "配置中心",
    "starter": "演示环境",
    "customizing": "练习环境",
    "quality": "验证环境",
    "development": "开发环境",
    "production": "生产环境",
}

FONT_BRAND = ("Microsoft YaHei UI", 13, "bold")
FONT_TITLE = ("Microsoft YaHei UI", 14, "bold")   # 详情标题：明确的主层级
FONT_STATUS = ("Microsoft YaHei UI", 10)          # 状态副标题
FONT_BODY = ("Microsoft YaHei UI", 10)
FONT_FOOTER = ("Microsoft YaHei UI", 9)           # 页脚按钮
FONT_META = ("Microsoft YaHei UI", 8)             # 版本/作者：最小字号，退到背景层
FONT_PILL = ("Microsoft YaHei UI", 10, "bold")
FONT_TITLE_BAR = ("Microsoft YaHei UI", 9)

DRAG_THRESHOLD = 5
PINNED_COUNT = 3


def fit_logo(img, target_h=26, max_w=130):
    w, h = img.size
    if w <= 0 or h <= 0:
        return img.copy()
    scale = min(target_h / h, max_w / w)
    return img.resize(
        (max(1, round(w * scale)), max(1, round(h * scale))),
        Image.Resampling.LANCZOS,
    )


def _stage_gradient(width: int, height: int) -> ImageTk.PhotoImage:
    """中心纯白、两侧极浅灰的横向渐变，让居中 LOGO 两侧的留白有纵深而非空缺。"""
    strip = Image.new("RGB", (max(1, width), 1))
    px = strip.load()
    edge = tuple(int(STAGE_EDGE[i:i + 2], 16) for i in (1, 3, 5))
    center = tuple(int(STAGE_BG[i:i + 2], 16) for i in (1, 3, 5))
    for x in range(strip.width):
        d = abs((x + 0.5) / strip.width - 0.5) * 2      # 0 中心 → 1 边缘
        t = d ** 1.6
        c = tuple(round(center[i] * (1 - t) + edge[i] * t) for i in range(3))
        px[x, 0] = c
    img = strip.resize((strip.width, max(1, height)))
    return ImageTk.PhotoImage(img)


def _wing_image(width: int, color: str, mirror: bool = False) -> ImageTk.PhotoImage:
    """一条向中心渐显的细线，用于横幅两侧装饰，营造众星捧月的仪式感。

    mirror=True 时左右翻转，使右侧翼线从中心（粗）向边缘（细）渐隐。
    """
    w = max(1, width)
    img = Image.new("RGBA", (w, 3), (0, 0, 0, 0))
    src = img.load()
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    for x in range(w):
        t = (x + 1) / w            # 越靠近中心越实
        if mirror:
            t = 1 - t
        src[x, 1] = (r, g, b, round(20 + 112 * t))
        src[x, 0] = (r, g, b, round(6 + 24 * t))
        src[x, 2] = (r, g, b, round(6 + 24 * t))
    return ImageTk.PhotoImage(img)


def _brand_color_from_logo(path: Path) -> str:
    """从 LOGO 取主色并与白色混合 20%，作为 2px 品牌签名线颜色。失败退中性灰。"""
    try:
        img = Image.open(path).convert("RGBA")
    except (OSError, ValueError):
        return MUTED
    img.thumbnail((64, 64))
    samples: list[tuple[int, int, int]] = []
    for r, g, b, a in img.getdata():
        if a < 160:
            continue
        hi, lo = max(r, g, b), min(r, g, b)
        if hi - lo < 28 or hi > 246 or hi < 56:   # 跳过灰/白/黑与抗锯齿边
            continue
        samples.append((r, g, b))
    if not samples:
        return MUTED
    n = len(samples)
    rgb = tuple(sum(p[i] for p in samples) // n for i in range(3))
    soft = tuple(round(c * 0.8 + 255 * 0.2) for c in rgb)
    return "#%02X%02X%02X" % soft


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _safe_url(url: str) -> str:
    try:
        parts = urlsplit(url or "")
        return f"{parts.scheme}://{parts.netloc}{parts.path}".rstrip("/")
    except Exception:
        return (url or "")[:80]


class LightsOutGame(tk.Toplevel):
    """5 次点击「作者」唤出的 4x4 关灯小游戏。"""

    SIZE = 4

    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master)
        self.withdraw()
        self.resizable(False, False)
        self.overrideredirect(True)
        self.attributes("-toolwindow", True)
        self.configure(bg=BORDER)
        self._drag_origin = None
        self._game_best = getattr(master, "_game_best", None)
        self.board: list[list[int]] = []
        self.buttons: list[list[tk.Button]] = []
        self.moves = 0
        self._build()
        self.update_idletasks()
        # 完整覆盖主窗口：位置与尺寸都对齐，不让底层工具窗口露出来。
        x, y = master.winfo_rootx(), master.winfo_rooty()
        w, h = max(1, master.winfo_width()), max(1, master.winfo_height())
        self.wm_geometry(f"{w}x{h}+{x}+{y}")
        self.deiconify()
        self.attributes("-topmost", True)
        self.lift()
        self._new_game()

    def _build(self) -> None:
        # 与工具窗口同构：贴顶标题栏 + 1px 外框的主体，远景下像同一个应用的另一页。
        head = tk.Frame(self, bg=TITLEBAR_BG, height=TITLEBAR_H)
        head.pack(fill="x", side="top")
        head.pack_propagate(False)
        title = tk.Label(
            head, text="摸摸鱼 · 玩一玩", font=FONT_TITLE_BAR,
            bg=TITLEBAR_BG, fg=TITLEBAR_FG,
        )
        title.pack(side="left", padx=(14, 0))
        # 标题栏不放关闭按钮：右上角正对工具窗的关闭位置，容易误触退出程序。
        # 唯一的关闭入口放在页脚右侧，远离工具窗的关闭区。
        for widget in (head, title):
            widget.bind("<ButtonPress-1>", self._press)
            widget.bind("<B1-Motion>", self._drag)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=1, pady=(0, 1))

        # 顶部 2px 签名线：颜色跟随工具窗口当前客户，保持同一套视觉签名。
        sig_color = MUTED
        master_sig = getattr(self.master, "signature", None)
        if master_sig is not None and master_sig.winfo_exists():
            try:
                sig_color = master_sig.cget("bg")
            except tk.TclError:
                pass
        sig = tk.Frame(body, bg=sig_color, height=2)
        sig.pack(fill="x", side="top")
        sig.pack_propagate(False)

        # 不设展示区：任何「摸鱼」字样都会暴露偷感，大号占位也浪费空间。
        # 签名线之下直接进入灰底玩法条，整体更像工具窗口的一页。

        # 玩法说明放在灰底控件条，与标题拉开层级，不再挤成一行。
        band = tk.Frame(body, bg=ENV_BAR_BG, height=30)
        band.pack(fill="x", padx=PAD, pady=(4, 4))
        band.pack_propagate(False)
        tk.Label(
            band, text="●", font=DOT_FONT, fg=ACCENT, bg=ENV_BAR_BG,
        ).pack(side="left", padx=(10, 4))
        tk.Label(
            band, text="玩法", font=FONT_PILL, fg=TEXT, bg=ENV_BAR_BG,
        ).pack(side="left")
        tk.Label(
            band, text="  点击圆点翻转自身与上下左右 · 全部熄灭即通关",
            font=FONT_FOOTER, fg=MUTED, bg=ENV_BAR_BG,
        ).pack(side="left")

        # 页脚与工具窗口同构：左「新一局」/ 中成绩 / 右「关闭」；这里是唯一的关闭入口。
        footer = tk.Frame(body, bg=FOOTER_BG, height=32)
        footer.pack(side="bottom", fill="x")
        footer.pack_propagate(False)
        tk.Frame(footer, bg=HAIRLINE, height=1).pack(fill="x", side="top")
        tk.Button(
            footer, text="↻ 新一局", font=FONT_META,
            bg=FOOTER_BG, fg=MUTED, activebackground=ENV_BAR_BG,
            activeforeground=TEXT, relief="flat", bd=0, cursor="hand2",
            command=self._new_game,
        ).pack(side="left", padx=(10, 4), pady=5)
        self.status = tk.StringVar()
        meta = tk.Frame(footer, bg=FOOTER_BG)
        meta.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(
            meta, textvariable=self.status, font=FONT_META,
            fg=MUTED, bg=FOOTER_BG,
        ).pack(side="left")
        tk.Button(
            footer, text="关闭", font=FONT_META,
            bg=FOOTER_BG, fg=MUTED, activebackground=ENV_BAR_BG,
            activeforeground=TEXT, relief="flat", bd=0, cursor="hand2",
            command=self.destroy,
        ).pack(side="right", padx=(4, 10), pady=5)

        # 网格铺满剩余白卡；点数随窗口高度自适应，窗口再大也不会空成一片。
        grid_area = tk.Frame(body, bg=CARD_BG)
        grid_area.pack(fill="both", expand=True, padx=PAD, pady=(4, 6))
        chrome_h = TITLEBAR_H + 2 + (30 + 8) + 32 + 3
        avail = max(60, self.master.winfo_height() - chrome_h)
        gap = 8
        cell = (avail - 3 * gap) // 4
        if cell < 18:
            gap = 4
            cell = (avail - 3 * gap) // 4
        cell = max(14, min(38, cell))
        span = cell + gap
        dot_font = max(11, cell - 16)
        for r in range(self.SIZE):
            row: list[tk.Button] = []
            for c in range(self.SIZE):
                btn = tk.Button(
                    grid_area, text="●", font=("Microsoft YaHei UI", dot_font),
                    bg=CARD_BG, fg="#E3E8EE",
                    activebackground=ENV_BAR_BG, activeforeground=ACCENT,
                    relief="flat", bd=0, highlightthickness=0, cursor="hand2",
                    command=lambda rr=r, cc=c: self._toggle(rr, cc),
                )
                btn.place(
                    relx=0.5, x=(c - 1.5) * span,
                    rely=(r + 0.5) / self.SIZE, anchor="center",
                    width=cell, height=cell,
                )
                row.append(btn)
            self.buttons.append(row)

        self.bind("<Escape>", lambda e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _press(self, event) -> None:
        self._drag_origin = (event.x_root, event.y_root, self.winfo_x(), self.winfo_y())

    def _drag(self, event) -> None:
        if not self._drag_origin:
            return
        dx = event.x_root - self._drag_origin[0]
        dy = event.y_root - self._drag_origin[1]
        self.geometry(f"+{self._drag_origin[2] + dx}+{self._drag_origin[3] + dy}")

    def _flip(self, r: int, c: int) -> None:
        for rr, cc in ((r, c), (r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if 0 <= rr < self.SIZE and 0 <= cc < self.SIZE:
                self.board[rr][cc] ^= 1

    def _render(self) -> None:
        for r, row in enumerate(self.board):
            for c, on in enumerate(row):
                self.buttons[r][c].configure(
                    fg=ACCENT if on else "#E3E8EE",
                    activeforeground=ACCENT if on else "#C7D0DA",
                )

    def _toggle(self, r: int, c: int) -> None:
        self._flip(r, c)
        self.moves += 1
        self._render()
        if not any(any(row) for row in self.board):
            text = f"全灭！用了 {self.moves} 步"
            if self._game_best is None or self.moves < self._game_best:
                self._game_best = self.moves
                self.master._game_best = self.moves
                text += " · 新纪录"
            self.status.set(text)
            for row in self.buttons:
                for btn in row:
                    btn.configure(state="disabled")

    def _new_game(self) -> None:
        self.board = [[0 for _ in range(self.SIZE)] for _ in range(self.SIZE)]
        for _ in range(14):
            self._flip(random.randrange(self.SIZE), random.randrange(self.SIZE))
        if not any(any(row) for row in self.board):
            self._flip(0, 0)
        self.moves = 0
        for row in self.buttons:
            for btn in row:
                btn.configure(state="normal")
        best = self._game_best if self._game_best is not None else "—"
        self.status.set(f"步数 0 · 最佳 {best}")
        self._render()

    def destroy(self) -> None:
        master = self.master
        try:
            if getattr(master, "_game", None) is self:
                master._game = None
        finally:
            super().destroy()
            try:
                master.lift()
                master.focus_force()
            except Exception:
                pass


class App(tk.Tk):
    def __init__(
        self,
        systems,
        entries,
        chrome_path,
        chrome_error,
        warning,
        log,
        *,
        clients=None,
        layout=None,
        env_labels=None,
        client_urls=None,
        on_layout_change=None,
    ):
        super().__init__()
        # fspack loader 的 manifest 声明 PerMonitorV2（DPI-aware），Windows 不做
        # 位图缩放；而本 UI 的窗口/间距全用硬编码像素，字体用 point。若让 Tk 跟随
        # 系统 DPI，字体被放大而像素布局不变 → 150% 下拥挤错乱。锁定到 96 DPI
        # 基准（96/72），使字体与像素布局始终匹配，任何系统缩放下都保持设计尺寸。
        try:
            self.tk.call("tk", "scaling", 96.0 / 72.0)
        except tk.TclError:
            pass
        self.withdraw()
        self.title(f"{APP_NAME_CN} FioriGo · SAP系统导航器")
        self.geometry(f"{WIN_W}x{WIN_H}")
        self.resizable(False, False)
        self.configure(bg=BORDER)  # 1px 外边框；主体另用 BG 底色，避免框中框
        # 无系统标题栏：自绘标题栏 + 连续 1px 边框；保持方角，避免裁剪断线。
        self.overrideredirect(True)
        try:
            self.iconbitmap(str(app_icon_path()))
        except (tk.TclError, OSError):
            pass

        self.systems = list(systems or [])
        self.entries = list(entries or [])
        self.chrome_path = chrome_path
        self.chrome_error = chrome_error
        self.config_warning = warning
        self.log = log

        self.clients: list[dict[str, Any]] = clients or []
        self.layout: dict[str, Any] = layout or {}
        self.env_labels: dict[str, str] = env_labels or {}
        self.client_urls: dict = client_urls or {}
        self.on_layout_change = on_layout_change

        self.results: dict[str, HealthResult] = {}
        self.checking = False
        self._last_check_time = ""
        self._queue: queue.Queue[tuple[Any, ...]] = queue.Queue()

        self._images: dict[str, tk.PhotoImage] = {}
        self._client_images: dict[str, tk.PhotoImage] = {}
        self._brand_colors: dict[str, str] = {}
        self._drag: dict[str, Any] | None = None
        self._menu_drag: dict[str, Any] | None = None
        self._more_button_y: int | None = None
        self._more_menu: tk.Toplevel | None = None
        self._game: LightsOutGame | None = None
        self._game_best: int | None = None
        self._url_tip: tk.Toplevel | None = None
        self._hint_tip: tk.Toplevel | None = None
        self.signature: tk.Frame | None = None

        self.current_client = self.clients[0]["id"] if self.clients else ""
        self.current_env = ""
        self.identity_var: tk.StringVar | None = None

        self._client_envs: dict[str, list[str]] = {}
        self._env_entries: dict[str, dict[str, list[Any]]] = {}
        self._build_index()

        self._pinned = self._effective_pinned()
        self._load_icons()
        self._build_ui()
        self._apply_startup_state()
        self._fit_window()
        self._center()
        self.update_idletasks()
        self.deiconify()
        # 窗口映射后再设置原生样式，否则拿不到有效句柄
        self.after(0, self._apply_window_style)
        # 健康检查改为手动触发：启动与切换环境都不自动发请求，只由「刷新」按钮触发
        self.after(200, self._poll)

    # ---------------- 自绘标题栏 / 圆角窗口 ----------------

    def _build_titlebar(self) -> None:
        """无系统标题栏后的自绘顶部条：标题 + 最小化 + 关闭，整条可拖动。"""
        bar = tk.Frame(self, bg=TITLEBAR_BG, height=TITLEBAR_H)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)

        title = tk.Label(
            bar, text=f"{APP_NAME_CN} FioriGo · SAP系统导航器", font=FONT_TITLE_BAR,
            bg=TITLEBAR_BG, fg=TITLEBAR_FG,
        )
        title.pack(side="left", padx=(14, 0))

        btn_cfg = dict(
            bg=TITLEBAR_BG, fg=TITLEBAR_BTN_FG, activebackground=TITLEBAR_ACTIVE,
            activeforeground=TITLEBAR_FG, relief="flat", bd=0, cursor="hand2",
            font=FONT_TITLE_BAR,
        )
        # side="right" 时先 pack 的排在最右：先关闭(最右)、后最小化(其左)
        close = tk.Button(bar, text="✕", width=2, command=self._request_close, **btn_cfg)
        close.pack(side="right", padx=(0, 6))
        minus = tk.Button(bar, text="─", width=2, command=self._minimize, **btn_cfg)
        minus.pack(side="right", padx=(0, 2))

        # 标题栏空白区与标题文字都可拖动/双击最小化；按钮保留自身 command
        for w in (bar, title):
            w.bind("<ButtonPress-1>", self._title_press)
            w.bind("<B1-Motion>", self._title_drag)
            w.bind("<Double-Button-1>", lambda e: self._minimize())

    def _minimize(self) -> None:
        """最小化无标题栏窗口：overrideredirect 的窗口默认不在任务栏，
        先临时关掉该属性让它出现在任务栏并最小化，恢复后再套回无边框。"""
        if sys.platform != "win32":
            self.iconify()
            return
        try:
            self.overrideredirect(False)
            self.iconify()
            self.after(100, self._wait_restore)
        except Exception:
            pass

    def _wait_restore(self) -> None:
        try:
            if self.state() == "iconic":
                self.after(100, self._wait_restore)
            else:
                self.overrideredirect(True)
                self.after(0, self._apply_window_style)
        except Exception:
            pass

    # ---------------- 彩蛋：关灯小游戏 ----------------

    def _on_author_click(self, event=None) -> None:
        """连点「作者」5 次打开关灯游戏，2 秒内未完成则重新计数。"""
        now = time.monotonic()
        if now - getattr(self, "_author_click_ts", 0) > 2.0:
            self._author_clicks = 0
        self._author_click_ts = now
        self._author_clicks = getattr(self, "_author_clicks", 0) + 1
        if self._author_clicks >= 5:
            self._author_clicks = 0
            self._open_game()

    def _open_game(self) -> None:
        game = getattr(self, "_game", None)
        if game is not None and game.winfo_exists():
            game.lift()
            return
        self._game = LightsOutGame(self)

    def _request_close(self) -> None:
        """游戏覆盖工具窗时，先关游戏回到工具窗，避免误触直接退出程序。"""
        game = getattr(self, "_game", None)
        if game is not None and game.winfo_exists():
            game.destroy()
            return
        self.destroy()

    def _title_press(self, event) -> None:
        self._drag_origin = (event.x_root, event.y_root, self.winfo_x(), self.winfo_y())

    def _title_drag(self, event) -> None:
        if not getattr(self, "_drag_origin", None):
            return
        dx = event.x_root - self._drag_origin[0]
        dy = event.y_root - self._drag_origin[1]
        self.geometry(f"+{self._drag_origin[2] + dx}+{self._drag_origin[3] + dy}")

    def _apply_window_style(self) -> None:
        """方角无边框窗口：任务栏可见 + 原生 DWM 投影，不裁剪区域。

        区域裁剪会切断 1px 边框、吃掉系统阴影，并在深色背景上形成黑块；
        这里只设置窗口样式，阴影交给 DWM 按背景正确合成。
        """
        if sys.platform != "win32":
            return
        try:
            import ctypes

            user32 = ctypes.windll.user32
            hwnd = user32.GetParent(self.winfo_id()) or self.winfo_id()
            handle = ctypes.c_void_p(hwnd)

            get_window_long = user32.GetWindowLongPtrW
            set_window_long = user32.SetWindowLongPtrW
            get_window_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
            get_window_long.restype = ctypes.c_longlong
            set_window_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_longlong]
            set_window_long.restype = ctypes.c_longlong

            # WS_EX_APPWINDOW：无边框窗口也进任务栏，最小化后可点回。
            ex_style = get_window_long(handle, -20)
            if not (ex_style & 0x00040000):
                set_window_long(handle, -20, ex_style | 0x00040000)

            # CS_DROPSHADOW：原生轻量投影。设窗口类，且不能再配 SetWindowRgn。
            get_class_long = getattr(user32, "GetClassLongPtrW", user32.GetClassLongW)
            set_class_long = getattr(user32, "SetClassLongPtrW", user32.SetClassLongW)
            get_class_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
            get_class_long.restype = ctypes.c_ulonglong
            set_class_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ulonglong]
            set_class_long.restype = ctypes.c_ulonglong
            class_style = get_class_long(handle, -26)  # GCL_STYLE
            if not (class_style & 0x00020000):  # CS_DROPSHADOW
                set_class_long(handle, -26, class_style | 0x00020000)
                user32.SetWindowPos(
                    handle, None, 0, 0, 0, 0,
                    0x0001 | 0x0002 | 0x0020,  # NOSIZE | NOMOVE | FRAMECHANGED
                )
        except Exception:
            pass

    # ---------------- 数据索引 ----------------
    def _build_index(self) -> None:
        name_to_key = {
            _norm(getattr(s, "name", "")): _norm(getattr(s, "key", ""))
            for s in self.systems
        }
        if not self.clients:
            self.clients = [{
                "id": "default",
                "name": "默认客户",
                "icon": None,
                "logo_has_text": False,
                "environments": [getattr(s, "name", "") for s in self.systems],
            }]

        for c in self.clients:
            cid = c["id"]
            envs: list[str] = []
            for raw in (c.get("environments") or []):
                key = name_to_key.get(_norm(raw), _norm(raw))
                if key and key not in [_norm(e) for e in envs]:
                    envs.append(key)
            self._client_envs[cid] = envs
            self._env_entries[cid] = {}
            for env_key in envs:
                self._env_entries[cid][env_key] = [
                    e for e in self.entries
                    if _norm(getattr(e, "env_key", "")) == _norm(env_key)
                ]

        if self.current_client not in self._client_envs:
            self.current_client = self.clients[0]["id"]
        envs = self._client_envs.get(self.current_client, [])
        # 用户拖拽过的 pinned 顺序优先（排序第一即默认打开）；JSON 顺序仅兜底
        saved = (self.layout.get("pinned") or {}).get(self.current_client) or []
        first = next(
            (e for e in saved if any(_norm(e) == _norm(x) for x in envs)),
            envs[0] if envs else "",
        )
        self.current_env = first

    def _label(self, env_key: str) -> str:
        return self.env_labels.get(_norm(env_key), str(env_key or "").strip() or "?")

    def _env_title(self, env_key: str) -> str:
        label = self._label(env_key)
        hint = ENV_HINT.get(_norm(env_key), "")
        return f"{label} · {hint}" if hint and hint not in label else label

    def _is_abnormal(self, env_key: str) -> bool:
        r = self.results.get(_norm(env_key))
        if not r:
            return False
        return _norm(getattr(r, "status", "")) != _norm(STATUS_OK)

    def _status_color(self, env_key: str) -> str:
        r = self.results.get(_norm(env_key))
        if not r:
            return MUTED
        return STATUS_COLORS.get(_norm(getattr(r, "status", "")), MUTED)

    def _url_for(self, env_key: str) -> str:
        """当前客户的环境地址：客户专属配置优先，回退到全局 entry.url。"""
        custom = self.client_urls.get(
            (str(self.current_client).strip().lower(), _norm(env_key)), ""
        )
        if custom:
            return custom
        entries = self._env_entries.get(self.current_client, {}).get(_norm(env_key), [])
        return getattr(entries[0], "url", "") if entries else ""

    def _status_line(self, env_key: str) -> str:
        r = self.results.get(_norm(env_key))
        if not r:
            return "检查中…" if self.checking else "尚未获取状态"
        status = _norm(getattr(r, "status", ""))
        label = getattr(r, "label", "") or "未知"
        # 非正常状态加 ⚠ 前缀，与红色文字一起强化提示（正常态保持原有绿色文案）
        prefix = "⚠ " if status and status != _norm(STATUS_OK) else ""
        return prefix + label + (f" · {self._last_check_time} 检查" if self._last_check_time else "")

    def _effective_pinned(self) -> list[str]:
        cid = self.current_client
        all_envs = self._client_envs.get(cid, [])
        saved = [
            e for e in ((self.layout.get("pinned") or {}).get(cid) or [])
            if any(_norm(e) == _norm(x) for x in all_envs)
        ]
        pinned = list(saved)
        for e in all_envs:
            if len(pinned) >= PINNED_COUNT:
                break
            if not any(_norm(e) == _norm(p) for p in pinned):
                pinned.append(e)
        hidden = [e for e in all_envs if not any(_norm(e) == _norm(p) for p in pinned)]
        hidden_bad = [e for e in hidden if self._is_abnormal(e)]
        if hidden_bad and self.results:
            for bad in hidden_bad:
                for i in range(len(pinned) - 1, -1, -1):
                    if not self._is_abnormal(pinned[i]):
                        pinned[i] = bad
                        break
        return pinned[:PINNED_COUNT]

    # ---------------- 图标 ----------------
    def _load_icons(self) -> None:
        base = Path(icon_dir())
        for s in self.systems:
            key = _norm(getattr(s, "key", ""))
            if not key:
                continue
            name = str(getattr(s, "name", "")).strip()
            for fn in (f"{key}.png", f"{key.capitalize()}.png", f"{name}.png"):
                p = base / fn
                try:
                    if p.is_file():
                        # 环境图标保持原始尺寸，年长用户也能看清
                        self._images[key] = tk.PhotoImage(file=str(p))
                        break
                except (tk.TclError, OSError):
                    continue
        for c in self.clients:
            icon = c.get("icon")
            if not icon:
                continue
            for p in (base / "clients" / str(icon), base / str(icon)):
                try:
                    if p.is_file():
                        img = Image.open(p).convert("RGBA")
                        img = fit_logo(img, target_h=36, max_w=170)
                        self._client_images[c["id"]] = ImageTk.PhotoImage(img)
                        break
                except OSError:
                    continue

    # ---------------- UI ----------------
    def _build_ui(self) -> None:
        # 自绘标题栏：无系统标题栏后负责拖动/最小化/关闭
        self._build_titlebar()

        # 内容容器：1px 外边框由根窗口提供；方角保证边线连续，不会被裁剪断开
        self._body = tk.Frame(self, bg=BG)
        self._body.pack(fill="both", expand=True, padx=1, pady=(0, 1))

        # 顶部 2px 品牌签名线：唯一允许出现客户品牌色的地方
        self.signature = tk.Frame(self._body, bg=MUTED, height=2)
        self.signature.pack(fill="x", side="top")
        self.signature.pack_propagate(False)

        # 展示区：画廊式居中舞台。渐变让 LOGO 两侧的留白有纵深，切换按钮独立占右侧角落
        header = tk.Frame(self._body, bg=STAGE_BG, height=52)
        header.pack(fill="x")
        header.pack_propagate(False)

        self._stage_bg = _stage_gradient(WIN_W, 52)
        tk.Label(header, image=self._stage_bg, bd=0).place(x=0, y=0, relwidth=1, relheight=1)

        # 对称装饰：翼线 + 菱形焦点 + LOGO，整体作为一个居中容器
        brand = tk.Frame(header, bg=STAGE_BG)
        brand.place(relx=0.5, rely=0.5, anchor="center")

        accent_line = "#D8CBB3"          # 更浅的中性金：调淡但保留 1px 清晰核心
        wing_len = 40
        self._wing_left_img = _wing_image(wing_len, accent_line)
        self._wing_right_img = _wing_image(wing_len, accent_line, mirror=True)
        tk.Label(brand, image=self._wing_left_img, bg=STAGE_BG).pack(side="left")
        tk.Label(brand, text="◆", font=("Microsoft YaHei UI", 6),
                 fg=accent_line, bg=STAGE_BG).pack(side="left", padx=(4, 8))

        self.client_logo_label = tk.Label(brand, bg=STAGE_BG, cursor="hand2")
        self.client_logo_label.pack(side="left")
        self.client_logo_label.bind(
            "<Button-1>", lambda e: self._show_client_menu()
        )

        self.client_name_label = tk.Label(
            brand, text="", font=FONT_BRAND, fg=TEXT, bg=STAGE_BG,
            anchor="w", cursor="hand2",
        )
        self.client_name_label.bind(
            "<Button-1>", lambda e: self._show_client_menu()
        )

        tk.Label(brand, text="◆", font=("Microsoft YaHei UI", 6),
                 fg=accent_line, bg=STAGE_BG).pack(side="left", padx=(8, 4))
        tk.Label(brand, image=self._wing_right_img, bg=STAGE_BG).pack(side="left")

        self.client_btn = tk.Button(
            header, text="⌄", font=FONT_BODY, bg=STAGE_BG, fg=MUTED,
            activebackground=ENV_BAR_BG, activeforeground=TEXT,
            relief="flat", bd=0, cursor="hand2", command=self._show_client_menu,
        )
        self.client_btn.place(relx=1.0, rely=0.5, anchor="e", x=-12)
        self._update_client_button()

        # 展示区 / 环境区 1px 分界
        tk.Frame(self._body, bg=HAIRLINE, height=1).pack(fill="x")

        # 环境选择区：灰底控件条
        self.pill_bar = tk.Frame(self._body, bg=ENV_BAR_BG, height=36)
        self.pill_bar.pack(fill="x", padx=PAD, pady=(6, 2))
        self.pill_bar.pack_propagate(False)

        # 详情区：白底内容卡
        self.detail = tk.Frame(self._body, bg=CARD_BG)
        self.detail.pack(fill="x", padx=PAD, pady=(4, 6))

        # 异常横幅：仅异常时 pack
        self.banner_text = tk.StringVar()
        self.banner = tk.Label(
            self._body, textvariable=self.banner_text, font=FONT_BODY,
            bg=ERROR_BG, fg=ERROR_FG, anchor="w", justify="left",
            wraplength=WIN_W - 40, padx=12, pady=5,
        )

        # 页脚：左刷新 / 中版本作者 / 右日志
        self._footer = tk.Frame(self._body, bg=FOOTER_BG, height=32)
        self._footer.pack(side="bottom", fill="x")
        self._footer.pack_propagate(False)
        tk.Frame(self._footer, bg=HAIRLINE, height=1).pack(fill="x", side="top")

        refresh = self._flat_button(self._footer, "↻ 刷新", self._on_refresh)
        refresh.configure(font=FONT_META)
        refresh.pack(side="left", padx=(10, 4), pady=5)

        # 版本/作者绝对居中，不随左右按钮宽度变化
        meta = tk.Frame(self._footer, bg=FOOTER_BG)
        meta.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(
            meta, text=f"v{APP_VERSION}",
            font=FONT_META, fg=MUTED, bg=FOOTER_BG,
        ).pack(side="left")
        author_lbl = tk.Label(
            meta, text=f" 作者：{AUTHOR}",
            font=FONT_META, fg=MUTED, bg=FOOTER_BG, cursor="hand2",
        )
        author_lbl.pack(side="left")
        # 彩蛋：连点「作者」5 次打开 4×4 关灯游戏
        self._author_clicks = 0
        author_lbl.bind("<Button-1>", self._on_author_click)

        log_btn = self._flat_button(self._footer, "日志", self._open_log_folder)
        log_btn.configure(font=FONT_META)
        log_btn.pack(side="right", padx=(4, 10), pady=5)
        log_btn.bind(
            "<Enter>", lambda e: self._show_hint(e, "打开日志目录")
        )
        log_btn.bind("<Leave>", self._hide_hint)

        self._render_pills()
        self._render_detail()

    def _flat_button(self, parent, text, command, color=None) -> tk.Button:
        return tk.Button(
            parent, text=text, font=FONT_BODY, command=command,
            bg=color or FOOTER_BG, fg=MUTED,
            activebackground=ENV_BAR_BG, activeforeground=TEXT,
            relief="flat", bd=0, cursor="hand2",
        )

    def _update_client_button(self) -> None:
        c = next((x for x in self.clients if x["id"] == self.current_client), None)
        name = c.get("name", self.current_client) if c else "默认客户"

        # LOGO 自带字标 → 不叠加客户名；纯图形 LOGO → 只显示一次文字
        if c and c.get("logo_has_text"):
            self.client_name_label.configure(text="")
            self.client_name_label.pack_forget()
        else:
            self.client_name_label.configure(text=name)
            if not self.client_name_label.winfo_manager():
                self.client_name_label.pack(side="left", padx=(8, 0))

        photo = self._client_images.get(self.current_client)
        self.client_logo_label.configure(image=photo if photo is not None else "")

        # 签名线颜色随客户切换
        if self.signature is not None:
            color = self._brand_colors.get(self.current_client)
            if color is None:
                logo_path = Path(icon_dir()) / "clients" / f"{self.current_client}.png"
                color = (
                    _brand_color_from_logo(logo_path)
                    if logo_path.is_file() else MUTED
                )
                self._brand_colors[self.current_client] = color
            self.signature.configure(bg=color)

        self.client_btn.configure(text="⌄")

    # ---------------- 胶囊条 + 拖拽 ----------------
    def _render_pills(self) -> None:
        for w in self.pill_bar.winfo_children():
            w.destroy()
        pinned = self._pinned
        for idx, env_key in enumerate(pinned):
            self._make_pill(self.pill_bar, env_key, idx)
        hidden = [
            e for e in self._client_envs.get(self.current_client, [])
            if not any(_norm(e) == _norm(p) for p in pinned)
        ]
        if hidden:
            more = tk.Label(
                self.pill_bar, text=self._more_text(hidden), font=FONT_PILL,
                bg=ENV_BAR_BG, fg=TEXT, padx=6, pady=6, cursor="hand2",
            )
            more.pack(side="right", padx=(2, 0))
            self._more_button = more
            more.bind("<Button-1>", lambda e, h=hidden: self._show_more_menu(e, h))

    def _more_text(self, hidden: list[str]) -> str:
        if not hidden:
            return ""
        bad = sum(1 for e in hidden if self._is_abnormal(e))
        return f"更多 {len(hidden)} ({bad}⚠) ▾" if bad else f"更多 {len(hidden)} ▾"

    def _make_pill(self, parent, env_key, idx) -> None:
        active = _norm(env_key) == _norm(self.current_env)
        bg = CARD_BG if active else ENV_BAR_BG
        fg = TEXT                      # 所有胶囊统一深色文字，靠下划线和底色区分状态
        frame = tk.Frame(parent, bg=bg, padx=2, pady=2)
        frame.pack(side="left", padx=(0, 10))   # 统一间隔；第一个胶囊自然左对齐

        handle = tk.Label(
            frame, text="", font=FONT_FOOTER, bg=bg, fg=MUTED, width=1, cursor="fleur"
        )
        handle.pack(side="left")

        dot = tk.Label(
            frame, text="●", font=DOT_FONT,
            fg=self._status_color(env_key), bg=bg,
        )
        dot.pack(side="left", padx=(0, 2))

        name = tk.Label(
            frame, text=self._label(env_key), font=FONT_PILL,
            bg=bg, fg=fg, cursor="hand2",
        )
        name.pack(side="left")

        # 满宽、等粗的强调下划线：用 pack(fill=x) 而非 place，避免边框/内边距造成粗细不均
        if active:
            tk.Frame(frame, bg=ACCENT, height=2).pack(side="bottom", fill="x")

        frame.bind(
            "<Enter>",
            lambda e, h=handle: h.configure(text="⠿"),
        )
        frame.bind("<Leave>", lambda e, h=handle: h.configure(text=""))
        handle.bind(
            "<Enter>",
            lambda e, h=handle: h.configure(text="⠿"),
        )
        handle.bind("<Leave>", lambda e, h=handle: h.configure(text=""))
        for w in (frame, handle, name, dot):
            w.bind(
                "<ButtonPress-1>",
                lambda e, k=env_key, i=idx: self._on_pill_press(e, k, i),
            )
            w.bind("<B1-Motion>", self._on_pill_motion)
            w.bind(
                "<ButtonRelease-1>",
                lambda e, k=env_key, i=idx: self._on_pill_release(e, k, i),
            )

    def _on_pill_press(self, event, env_key, idx) -> None:
        self._drag = {
            "x": event.x_root, "y": event.y_root,
            "env": env_key, "active": False,
            "ghost": None, "line": None,
        }

    def _on_pill_motion(self, event) -> None:
        d = getattr(self, "_drag", None)
        if not d:
            return
        if not d["active"] and abs(event.x_root - d["x"]) < DRAG_THRESHOLD:
            return
        if not d["active"]:
            d["active"] = True
            ghost = tk.Toplevel(self)
            ghost.wm_overrideredirect(True)
            tk.Label(
                ghost, text=self._label(d["env"]), font=FONT_PILL,
                bg=CARD_BG, fg=ACCENT, padx=10, pady=5,
                highlightbackground=BORDER, highlightthickness=1,
            ).pack()
            d["ghost"] = ghost
            line = tk.Frame(self.pill_bar, bg=ACCENT, width=2)
            d["line"] = line
        if d["ghost"]:
            d["ghost"].wm_geometry(f"+{event.x_root + 8}+{event.y_root - 12}")
        target = self._pill_index_at(event.x_root)
        if d["line"]:
            frames = self._pill_frames()
            if target < len(frames):
                x = frames[target].winfo_x()
            elif frames:
                x = frames[-1].winfo_x() + frames[-1].winfo_width()
            else:
                x = 0
            d["line"].place(x=x, y=0, height=self.pill_bar.winfo_height())

    def _pill_frames(self) -> list[tk.Frame]:
        d = getattr(self, "_drag", None)
        line = d.get("line") if d else None
        return [
            w for w in self.pill_bar.winfo_children()
            if isinstance(w, tk.Frame) and w is not line
        ]

    def _pill_index_at(self, x_root: int) -> int:
        frames = self._pill_frames()
        for i, w in enumerate(frames):
            if x_root < w.winfo_rootx() + w.winfo_width() // 2:
                return i
        return len(frames)

    def _on_pill_release(self, event, env_key, idx) -> None:
        d = getattr(self, "_drag", None)
        if not d:
            return
        if d["ghost"]:
            d["ghost"].destroy()
        if d["line"]:
            d["line"].destroy()
        self._drag = None
        if not d["active"]:
            self._switch_env(env_key)
            return
        target = self._pill_index_at(event.x_root)
        pinned = [e for e in self._pinned if _norm(e) != _norm(env_key)]
        target = min(target, len(pinned))
        pinned.insert(target, env_key)
        self._pinned = pinned[:PINNED_COUNT]
        self._save_pinned()
        self._render_pills()
        self._render_detail()

    def _show_more_menu(self, event, hidden) -> None:
        if self._more_menu:
            try:
                self._more_menu.destroy()
            except tk.TclError:
                pass
        menu = tk.Toplevel(self)
        self._more_menu = menu
        menu.wm_overrideredirect(True)
        menu.wm_geometry(f"+{event.x_root}+{event.y_root}")
        more_btn = getattr(self, "_more_button", None)
        self._more_button_y = more_btn.winfo_rooty() if more_btn else None
        frame = tk.Frame(
            menu, bg=CARD_BG, highlightbackground=BORDER,
            highlightthickness=1, padx=8, pady=8,
        )
        frame.pack()
        if not hidden:
            tk.Label(
                frame, text="（无更多环境）", font=FONT_BODY,
                fg=MUTED, bg=CARD_BG,
            ).pack()
        for env_key in hidden:
            row = tk.Frame(frame, bg=CARD_BG)
            row.pack(fill="x", pady=3)
            dot = tk.Label(
                row, text="●", fg=self._status_color(env_key),
                bg=CARD_BG, font=DOT_FONT,
            )
            dot.pack(side="left")
            name = tk.Label(
                row, text=self._label(env_key), font=FONT_BODY,
                bg=CARD_BG, cursor="hand2",
            )
            name.pack(side="left", padx=6)
            handle = tk.Label(
                row, text="⠿", font=FONT_FOOTER,
                fg=MUTED, bg=CARD_BG, cursor="fleur",
            )
            handle.pack(side="right", padx=(10, 2))

            # 点击环境名/圆点 → 切换到该环境
            for w in (row, dot, name):
                w.bind(
                    "<Button-1>",
                    lambda e, k=env_key: (self._switch_env(k), self._close_more_menu()),
                )
            # 拖拽手柄 → 把环境拖入置顶区排序；Tk 子控件不冒泡，逐个绑定
            for w in (handle, row):
                w.bind(
                    "<ButtonPress-1>",
                    lambda e, k=env_key: self._menu_drag_press(e, k),
                )
                w.bind("<B1-Motion>", self._menu_drag_motion)
                w.bind(
                    "<ButtonRelease-1>",
                    lambda e, k=env_key: self._menu_drag_release(e, k),
                )
        # 不再用 <Leave> 关闭：鼠标进入子控件会触发 Toplevel 的 Leave，导致点不到菜单项
        menu.bind("<Escape>", lambda e: self._close_more_menu())
        # 延迟一帧再挂全局点击，避免"打开菜单"的那次点击把自己关掉
        self.after(0, self._arm_outside_click)

    def _arm_outside_click(self) -> None:
        if getattr(self, "_more_menu", None):
            self.bind_all("<Button-1>", self._close_more_menu_on_outside)

    def _close_more_menu_on_outside(self, event) -> None:
        menu = getattr(self, "_more_menu", None)
        if not menu or not menu.winfo_exists():
            return
        try:
            x, y = event.x_root, event.y_root
            inside = (
                menu.winfo_rootx() <= x <= menu.winfo_rootx() + menu.winfo_width()
                and menu.winfo_rooty() <= y <= menu.winfo_rooty() + menu.winfo_height()
            )
        except tk.TclError:
            inside = True
        if not inside:
            self._close_more_menu()

    def _close_more_menu(self) -> None:
        self.unbind_all("<Button-1>")
        menu = getattr(self, "_more_menu", None)
        if menu:
            try:
                menu.destroy()
            except tk.TclError:
                pass
            self._more_menu = None
        self._menu_drag = None

    # ---------------- 更多菜单：拖拽置顶排序 ----------------
    def _menu_drag_press(self, event, env_key) -> None:
        self._menu_drag = {
            "x": event.x_root, "y": event.y_root, "env": env_key,
            "active": False, "ghost": None,
        }

    def _menu_drag_motion(self, event) -> None:
        d = getattr(self, "_menu_drag", None)
        if not d:
            return
        if not d["active"] and abs(event.y_root - d["y"]) < DRAG_THRESHOLD:
            return
        if not d["active"]:
            d["active"] = True
            ghost = tk.Toplevel(self)
            ghost.wm_overrideredirect(True)
            tk.Label(
                ghost, text=self._label(d["env"]), font=FONT_PILL,
                bg=CARD_BG, fg=TEXT, padx=10, pady=5,
                highlightbackground=BORDER, highlightthickness=1,
            ).pack()
            d["ghost"] = ghost
        if d["ghost"]:
            d["ghost"].wm_geometry(f"+{event.x_root + 10}+{event.y_root - 14}")

    def _menu_drag_release(self, event, env_key) -> None:
        d = getattr(self, "_menu_drag", None)
        self._menu_drag = None
        if not d:
            return
        if d["ghost"]:
            try:
                d["ghost"].destroy()
            except tk.TclError:
                pass
        if not d["active"]:
            # 未拖动 → 视为点击，切换到该环境
            self._switch_env(env_key)
            self._close_more_menu()
            return
        # 拖到「更多」标签上方（置顶区方向）→ 置顶到第一位
        more_y = getattr(self, "_more_button_y", None)
        if more_y is not None and event.y_root < more_y:
            self._pin_env(env_key)
        else:
            # 拖到菜单内部 → 按目标行位置插入顺序
            self._insert_pinned_at_row(event, env_key)
        self._close_more_menu()

    def _insert_pinned_at_row(self, event, env_key) -> None:
        menu = getattr(self, "_more_menu", None)
        if not menu:
            self._pin_env(env_key)
            return
        # 计算落在哪一行，插到该行之前
        target = len(self._pinned)
        try:
            frame = menu.winfo_children()[0]
            rows = [w for w in frame.winfo_children() if isinstance(w, tk.Frame)]
            for i, row in enumerate(rows):
                if event.y_root < row.winfo_rooty() + row.winfo_height() / 2:
                    target = i
                    break
        except (IndexError, tk.TclError):
            target = 0
        pinned = [e for e in self._pinned if _norm(e) != _norm(env_key)]
        pinned.insert(min(target, len(pinned)), env_key)
        self._pinned = pinned[:PINNED_COUNT]
        self._save_pinned()
        self._switch_env(env_key)

    def _pin_env(self, env_key) -> None:
        pinned = [e for e in self._pinned if _norm(e) != _norm(env_key)]
        pinned.insert(0, env_key)
        self._pinned = pinned[:PINNED_COUNT]
        self._save_pinned()
        self._switch_env(env_key)

    def _save_pinned(self) -> None:
        if not self.on_layout_change:
            return
        data = dict(self.layout)
        pinned = dict(data.get("pinned") or {})
        pinned[self.current_client] = list(self._pinned)
        data["pinned"] = pinned
        self.layout = data
        try:
            self.on_layout_change(data)
        except Exception as exc:
            self.log.warning("保存 layout 失败: %s", exc)

    # ---------------- 客户 / 环境切换 ----------------
    def _show_client_menu(self) -> None:
        menu = tk.Menu(
            self, tearoff=0, font=FONT_BODY,
            bg=CARD_BG, fg=TEXT, activebackground=ENV_BAR_BG,
        )
        for c in self.clients:
            menu.add_command(
                label=c.get("name", c["id"]),
                command=lambda cid=c["id"]: self._switch_client(cid),
            )
        try:
            menu.tk_popup(
                self.client_btn.winfo_rootx(),
                self.client_btn.winfo_rooty() + self.client_btn.winfo_height(),
            )
        finally:
            menu.grab_release()

    def _switch_client(self, cid) -> None:
        if cid == self.current_client:
            return
        self.current_client = cid
        envs = self._client_envs.get(cid, [])
        saved = (self.layout.get("pinned") or {}).get(cid) or []
        self.current_env = next(
            (e for e in saved if any(_norm(e) == _norm(x) for x in envs)),
            envs[0] if envs else "",
        )
        self._pinned = self._effective_pinned()
        self._update_client_button()
        self._render_pills()
        self._render_detail()

    def _switch_env(self, env_key) -> None:
        if _norm(env_key) == _norm(self.current_env):
            return
        self.current_env = env_key
        self._render_pills()
        self._render_detail()

    # ---------------- 详情卡 ----------------
    def _render_detail(self) -> None:
        for w in self.detail.winfo_children():
            w.destroy()
        self.identity_var = None
        env_key = self.current_env
        if not env_key:
            tk.Label(
                self.detail, text="当前客户未配置环境",
                font=FONT_BODY, fg=MUTED, bg=CARD_BG,
            ).pack(expand=True, pady=12)
            return

        top = tk.Frame(self.detail, bg=CARD_BG)
        top.pack(fill="x", padx=14, pady=(12, 10))

        # 环境图标保持原始尺寸，和右侧文字垂直居中对齐
        photo = self._images.get(_norm(env_key))
        if photo is not None:
            icon = tk.Label(top, image=photo, bg=CARD_BG)
        else:
            label = self._label(env_key) or "?"
            icon = tk.Label(
                top, text=label[0],
                font=("Microsoft YaHei UI", 40, "bold"),
                fg=ACCENT, bg=CARD_BG, width=3,
            )
        icon.pack(side="left", padx=(0, 14))

        info = tk.Frame(top, bg=CARD_BG)
        info.pack(side="left", fill="x", expand=True)

        # 标题独占整行，14px bold；状态次之，10px
        tk.Label(
            info, text=self._env_title(env_key), font=FONT_TITLE,
            fg=TEXT, bg=CARD_BG, anchor="w",
        ).pack(fill="x")
        tk.Label(
            info, text=self._status_line(env_key), font=FONT_STATUS,
            fg=self._status_color(env_key), bg=CARD_BG, anchor="w",
        ).pack(fill="x", pady=(6, 0))

        # 身份：单身份时不渲染任何控件；多身份时独立一行并带说明
        entries = self._env_entries.get(self.current_client, {}).get(env_key, [])
        labels = [
            getattr(e, "identity_display", "") or "默认" for e in entries
        ] or ["默认"]
        excluded: tuple[Any, ...] = ()
        if len(labels) > 1:
            id_row = tk.Frame(self.detail, bg=CARD_BG)
            id_row.pack(fill="x", padx=14, pady=(0, 10))
            tk.Label(
                id_row, text="👤 登录身份", font=FONT_FOOTER,
                fg=MUTED, bg=CARD_BG,
            ).pack(side="left")
            self.identity_var = tk.StringVar(value=labels[0])
            combo = ttk.Combobox(
                id_row, textvariable=self.identity_var, values=labels,
                state="readonly", width=12, font=FONT_BODY,
            )
            combo.pack(side="left", padx=(8, 0))
            hint = "不同身份使用独立浏览器配置，可同时登录多个账号"
            for w in (id_row, *id_row.winfo_children()):
                w.bind(
                    "<Enter>",
                    lambda e, t=hint: self._show_hint(e, t),
                )
                w.bind("<Leave>", self._hide_hint)
            excluded = tuple(id_row.winfo_children()) + (id_row,)

        # 整张卡（身份行除外）点击即打开系统
        self._bind_open(self.detail, exclude=excluded)

    def _bind_open(self, widget, exclude=()) -> None:
        if widget in exclude or isinstance(widget, ttk.Combobox):
            return
        widget.bind("<Button-1>", lambda e: self._on_open_selected())
        widget.bind("<Enter>", self._show_url_tip)
        widget.bind("<Leave>", self._hide_url_tip)
        try:
            widget.configure(cursor="hand2")
        except tk.TclError:
            pass
        for child in widget.winfo_children():
            self._bind_open(child, exclude)

    def _show_url_tip(self, event) -> None:
        self._hide_url_tip(event)
        url = self._url_for(self.current_env)
        if not url:
            return
        tip = tk.Toplevel(self)
        tip.wm_overrideredirect(True)
        tk.Label(
            tip, text=_safe_url(url), bg="#FFFBE6", fg=TEXT, font=FONT_FOOTER,
            justify="left", wraplength=300, padx=8, pady=6,
            relief="solid", bd=1,
        ).pack()
        tip.wm_geometry(f"+{event.x_root + 12}+{event.y_root + 12}")
        self._url_tip = tip

    def _hide_url_tip(self, event) -> None:
        tip = getattr(self, "_url_tip", None)
        if tip:
            try:
                tip.destroy()
            except tk.TclError:
                pass
            self._url_tip = None

    def _show_hint(self, event, text: str) -> None:
        self._hide_hint(event)
        tip = tk.Toplevel(self)
        tip.wm_overrideredirect(True)
        tk.Label(
            tip, text=text, bg="#FFFBE6", fg=TEXT, font=FONT_FOOTER,
            justify="left", wraplength=260, padx=8, pady=6,
            relief="solid", bd=1,
        ).pack()
        tip.wm_geometry(f"+{event.x_root + 12}+{event.y_root + 12}")
        self._hint_tip = tip

    def _hide_hint(self, event) -> None:
        tip = getattr(self, "_hint_tip", None)
        if tip:
            try:
                tip.destroy()
            except tk.TclError:
                pass
            self._hint_tip = None

    def _on_open_selected(self) -> None:
        from desktop.chrome import open_system

        env_key = self.current_env
        entries = self._env_entries.get(self.current_client, {}).get(env_key, [])
        if not entries:
            self._show_error("该环境未配置启动项")
            return
        # 单身份时 identity_var 为 None，直接用唯一启动项
        label = self.identity_var.get() if self.identity_var else ""
        chosen = next(
            (
                e for e in entries
                if (getattr(e, "identity_display", "") or "默认") == label
            ),
            entries[0],
        )
        url = self._url_for(env_key) or getattr(chosen, "url", "")
        # 未检查过就先同步做一次健康检查，断网等红灯场景先提示再决定是否打开
        self._check_before_open(env_key, url)
        # 方案 A：红灯环境二次确认，用户可取消，也可选择「仍然打开」继续
        if not self._confirm_open_if_red(env_key):
            return
        ok, err = open_system(
            self.chrome_path,
            url,
            getattr(chosen, "profile_dir", None),
        )
        if not ok:
            self._show_error(err)

    def _check_before_open(self, env_key: str, url: str) -> None:
        """该环境尚无检查结果时，打开前即时检查一次并把结果并入状态显示。

        已有结果时不重复检查（尊重「点刷新才查」）；检查失败不阻断打开。
        同步执行，超时用 OPEN_CHECK_TIMEOUT（短于手动刷新），避免长时间卡界面。
        """
        key = _norm(env_key)
        if key in self.results or not url:
            return
        try:
            from types import SimpleNamespace

            result = check_one(
                SimpleNamespace(key=key, url=url), timeout=OPEN_CHECK_TIMEOUT
            )
            self.results[key] = result
            self._last_check_time = time.strftime("%H:%M")
            # 保留用户当前选中的登录身份，避免重建详情卡后又回到第一个身份
            saved_identity = (
                self.identity_var.get() if self.identity_var else None
            )
            self._pinned = self._effective_pinned()
            self._render_pills()
            self._render_detail()
            if saved_identity is not None and self.identity_var is not None:
                try:
                    self.identity_var.set(saved_identity)
                except tk.TclError:
                    pass
        except Exception:
            pass

    def _confirm_open_if_red(self, env_key: str) -> bool:
        """当前环境健康检查为红灯时弹确认框；返回 False 表示取消打开。

        非红灯（含未检查/灰点）直接放行，保持诊断不阻断的原则。
        """
        result = self.results.get(_norm(env_key))
        if not result:
            return True
        if self._status_color(env_key) != STATUS_RED:
            return True

        label = getattr(result, "label", "") or "异常"
        detail = getattr(result, "detail", "") or ""
        msg = f"环境「{self._label(env_key)}」健康检查为「{label}」"
        if detail:
            msg += f"（{detail}）"
        msg += "，地址可能无法打开。\n\n仍要打开浏览器吗？"

        choice = {"open": False}
        try:
            dlg = tk.Toplevel(self)
            dlg.title("FioriGo - 环境状态异常")
            dlg.resizable(False, False)
            dlg.configure(bg=CARD_BG)
            dlg.transient(self)
            try:
                dlg.iconbitmap(str(app_icon_path()))
            except (tk.TclError, OSError):
                pass

            tk.Label(
                dlg, text=msg, font=FONT_BODY, fg=TEXT, bg=CARD_BG,
                wraplength=320, justify="left",
            ).pack(padx=PAD * 2, pady=(PAD * 2, PAD))

            row = tk.Frame(dlg, bg=CARD_BG)
            row.pack(fill="x", padx=PAD * 2, pady=(0, PAD * 2))

            def cancel() -> None:
                choice["open"] = False
                dlg.destroy()

            def proceed() -> None:
                choice["open"] = True
                dlg.destroy()

            tk.Button(
                row, text="仍然打开", command=proceed, font=FONT_BODY,
                bg=ACCENT, fg="#FFFFFF", relief="flat", bd=0, width=10,
                cursor="hand2",
            ).pack(side="right")
            tk.Button(
                row, text="取消", command=cancel, font=FONT_BODY,
                bg=ENV_BAR_BG, fg=TEXT, relief="flat", bd=0, width=8,
                cursor="hand2",
            ).pack(side="right", padx=(0, 8))

            dlg.update_idletasks()
            x = self.winfo_rootx() + (self.winfo_width() - dlg.winfo_width()) // 2
            y = self.winfo_rooty() + (self.winfo_height() - dlg.winfo_height()) // 2
            dlg.wm_geometry(f"+{x}+{y}")
            dlg.protocol("WM_DELETE_WINDOW", cancel)
            dlg.grab_set()
            dlg.wait_window(dlg)
            return choice["open"]
        except Exception:
            return True

    # ---------------- 状态 / 健康检查 ----------------
    def _set_banner(self, text: str, bg=ERROR_BG, fg=ERROR_FG) -> None:
        changed = False
        if not text:
            if self.banner.winfo_manager():
                self.banner.pack_forget()
                changed = True
        else:
            self.banner_text.set(text)
            self.banner.configure(bg=bg, fg=fg)
            if not self.banner.winfo_manager():
                self.banner.pack(
                    fill="x", before=self._footer, padx=PAD, pady=(0, 4)
                )
                changed = True
        if changed:
            self._fit_window()

    def _apply_startup_state(self) -> None:
        if self.chrome_error:
            self._set_banner(self.chrome_error)
        elif self.config_warning:
            self._set_banner(self.config_warning, WARN_BG, WARN_FG)
        else:
            self._set_banner("")

    def _on_refresh(self) -> None:
        """手动刷新：强制重新检查当前环境（点「刷新」是唯一的检查入口）。"""
        self._start_check(force=True)

    def _start_check(self, env_key: str | None = None, force: bool = False) -> None:
        """检查指定环境（默认当前环境）。

        force=True 时清除已有结果并重新发起请求，供手动刷新使用；
        其余情况同一环境只检查一次，避免重复请求。
        """
        key = _norm(env_key or self.current_env)
        if not key or self.checking:
            return
        if force:
            self.results.pop(key, None)
        elif key in self.results:
            return
        url = self._url_for(key)
        if not url:
            return
        self.checking = True
        threading.Thread(
            target=self._worker_check, args=(key, url), daemon=True
        ).start()

    def _worker_check(self, key: str, url: str) -> None:
        try:
            from types import SimpleNamespace

            result = check_one(SimpleNamespace(key=key, url=url))
            self._queue.put(("result", key, result))
        except Exception as exc:
            self._queue.put(("error", str(exc)))

    def _poll(self) -> None:
        try:
            while True:
                item = self._queue.get_nowait()
                if item[0] == "result":
                    self._apply_result(item[1], item[2])
                elif item[0] == "error":
                    self.checking = False
                    self._set_banner(f"状态检查失败：{item[1]}")
        except queue.Empty:
            pass
        self.after(200, self._poll)

    def _apply_result(self, key: str, result: HealthResult) -> None:
        # 增量合并：只记录检查过的环境，其余保持灰点
        self.results[key] = result
        self.checking = False
        self._last_check_time = time.strftime("%H:%M")
        self._pinned = self._effective_pinned()
        self._render_pills()
        self._render_detail()
        if self.chrome_error:
            self._set_banner(self.chrome_error)
        elif self.config_warning:
            self._set_banner(self.config_warning, WARN_BG, WARN_FG)
        else:
            self._set_banner("")

    # ---------------- 工具 ----------------
    def _open_log_folder(self) -> None:
        directory = Path(log_dir())
        directory.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(directory))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(directory)])
            else:
                subprocess.Popen(["xdg-open", str(directory)])
        except Exception as exc:
            self._show_error(f"无法打开日志目录：{directory}\n{exc}")

    def _show_error(self, message: str) -> None:
        try:
            messagebox.showerror("FioriGo", message)
        except Exception:
            pass

    def _fit_window(self) -> None:
        """按内容收缩窗口高度，避免底部留白；保留当前位置。"""
        self.update_idletasks()
        h = max(200, self.winfo_reqheight())
        x, y = self.winfo_x(), self.winfo_y()
        self.geometry(f"{WIN_W}x{h}+{x}+{y}")
        self.after(0, self._apply_window_style)

    def _center(self) -> None:
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x, y = (sw - w) // 2, (sh - h) // 2
        self.geometry(f"+{x}+{y}")
