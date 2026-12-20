# -*- coding: utf-8 -*-
"""ui_panel.py —— K-Means 聚类演示 · 界面 B 交付（侧边栏 / 控制栏 / 配色）

对应分工表「界面工程师 B」与作业 2.3 节、4.3 节：
    * 侧边栏 - 参数区：K 值（2~5，分段按钮）、数据规模 N、播放速度
    * 侧边栏 - 状态区：当前轮次、进度条、当前步骤、SSE 及其变化、各簇点数、收敛提示
    * 侧边栏 - 图例：青 / 橙 / 蓝 三簇、质心（黑边簇色叉号）、轨迹虚线、未分配点
    * 底部   - 播放控制栏：开始 / 暂停、单步、上一步、重新撒点
    * 全部配色常量集中在文件头，界面 A 的画布可直接 import 复用

设计约定（与集成层的接口）：
    面板不持有算法状态，只做「显示」与「发事件」：
        显示  <- SidePanel.update_state(snapshot)
        事件  -> 构造时传入的 on_start / on_pause / on_step / on_prev / on_reset
                 / on_k_change / on_n_change / on_speed_change
    snapshot 可以是 dict，也可以是 core 里带同名属性的对象，需要提供的键：
        turn        已完成的迭代轮次（int）
        max_turn    最大迭代轮次（int，默认 20）
        sse         当前 SSE（float 或 None）
        sse_delta   SSE 相对上一轮的变化（float 或 None，负数表示下降）
        counts      各簇点数（list[int]，长度 = K）
        converged   是否已收敛（bool）
        phase       当前步骤文字，如 "初始化" / "分配" / "更新" / "判定"（str）
        k           簇数（int，用于 K 变化时重建图例与点数行）
    自动播放的定时器由集成层用 root.after 驱动，面板只切换按钮文字，不自己计时。

单独预览：python ui_panel.py
"""

import tkinter as tk
from tkinter import ttk

# --------------------------------------------------------------------------
# 配色方案：青 / 橙 / 蓝（逐项对齐界面 A ui.py）
#   簇填充  簇1 青 #06B6D4   簇2 橙 #F39C12   簇3 蓝 #3498DB
#   轨迹浅色 #AEE8F3        #FAD7A0        #A9CCE3（ui.py: LIGHT_COLORS）
#   质心叉  黑色描边 #000000 + 簇色填充（ui.py: draw_centroids 双层叉号）
#   未分配点 中性灰 #9E9E9E（ui.py: NEUTRAL）
#   界面底色 #F5F8FA   卡片/面板 #FFFFFF   主文字 #1F2A37   次文字 #6B7785
#   强调色  #06B6D4（主按钮、进度条、滑块高亮，与簇 1 青同色）
#   数值变化：SSE 下降 墨绿 #00806F，上升 暖橙 #E8833A
# --------------------------------------------------------------------------
BG_APP = "#F5F8FA"
BG_CARD = "#FFFFFF"
TEXT_MAIN = "#1F2A37"
TEXT_SUB = "#6B7785"
TEXT_WEAK = "#98A2B3"
BORDER = "#E3E8EF"
CHIP_BG = "#EEF2F6"
ACCENT = "#06B6D4"
ACCENT_DARK = "#047F94"
TREND_UP = "#E8833A"
TREND_DOWN = "#00806F"

# 与界面 A ui.py 逐项同源，图例符号与画布图元完全一致：
#   CLUSTER_FILL  <- ui.py: CLUSTER_COLORS
#   LIGHT_COLORS  <- ui.py: LIGHT_COLORS（轨迹浅色虚线）
#   UNASSIGNED    <- ui.py: NEUTRAL（未分配散点）
#   CENTROID_OUTLINE <- ui.py: draw_centroids 的黑色描边
CLUSTER_FILL = ("#06B6D4", "#F39C12", "#3498DB")
CLUSTER_DARK = ("#047F94", "#B36F08", "#246A99")
CLUSTER_NAME = ("簇 1", "簇 2", "簇 3")
LIGHT_COLORS = ("#AEE8F3", "#FAD7A0", "#A9CCE3")
CENTROID_OUTLINE = "#000000"
# K > 3 时的补充色，报告中的主配色仍是青 / 橙 / 蓝
EXTRA_FILL = ("#8B5CF6", "#22C55E")
EXTRA_DARK = ("#6D3BD6", "#15803D")
EXTRA_LIGHT = ("#DDD0F7", "#C8ECD8")
UNASSIGNED = "#9E9E9E"

FONT = "Microsoft YaHei UI"
FONT_TITLE = (FONT, 13, "bold")
FONT_SECTION = (FONT, 9, "bold")
FONT_SMALL = (FONT, 9)
FONT_BODY = (FONT, 10)
FONT_BOLD = (FONT, 10, "bold")
FONT_SSE = (FONT, 20, "bold")


def cluster_fill(index):
    """第 index 个簇的填充色。"""
    if index < len(CLUSTER_FILL):
        return CLUSTER_FILL[index]
    return EXTRA_FILL[(index - len(CLUSTER_FILL)) % len(EXTRA_FILL)]


def cluster_dark(index):
    """第 index 个簇的加深色（质心叉号 / 色块描边）。"""
    if index < len(CLUSTER_DARK):
        return CLUSTER_DARK[index]
    return EXTRA_DARK[(index - len(CLUSTER_DARK)) % len(EXTRA_DARK)]


def cluster_name(index):
    """第 index 个簇的图例文字。"""
    if index < len(CLUSTER_NAME):
        return CLUSTER_NAME[index]
    return "簇 %d" % (index + 1)


def light_color(index):
    """第 index 个簇的浅色（轨迹虚线），与界面 A _light_color 同源。"""
    if index < len(LIGHT_COLORS):
        return LIGHT_COLORS[index]
    return EXTRA_LIGHT[(index - len(LIGHT_COLORS)) % len(EXTRA_LIGHT)]


def read_field(state, key, default=None):
    """兼容 dict 快照与对象快照。"""
    if isinstance(state, dict):
        return state.get(key, default)
    return getattr(state, key, default)


_STYLE_READY = False


def _ensure_style():
    """进度条需要 clam 主题才能自定义颜色，全局只设置一次。"""
    global _STYLE_READY
    if _STYLE_READY:
        return
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(
        "Km.Horizontal.TProgressbar",
        troughcolor="#EEF2F6",
        background=ACCENT,
        bordercolor="#EEF2F6",
        lightcolor=ACCENT,
        darkcolor=ACCENT,
        thickness=8,
    )
    _STYLE_READY = True


def _fire(callback, *args):
    if callable(callback):
        callback(*args)


class SidePanel(tk.Frame):
    """左侧栏：参数区 + 状态区 + 图例。"""

    WIDTH = 252

    def __init__(self, master, k=3, n=30, speed=5, max_turn=20,
                 on_k_change=None, on_n_change=None, on_speed_change=None):
        super().__init__(master, bg=BG_CARD, bd=0, highlightthickness=1,
                         highlightbackground=BORDER, highlightcolor=BORDER)
        _ensure_style()
        self.on_k_change = on_k_change
        self.on_n_change = on_n_change
        self.on_speed_change = on_speed_change
        self.k = int(k)
        self.n = int(n)
        self.speed = int(speed)
        self.max_turn = int(max_turn)

        # 用于锁定侧栏宽度，避免不同打包方式下宽度塌陷
        tk.Frame(self, bg=BG_CARD, width=self.WIDTH, height=1).pack()

        self._build_header()
        self._build_params()
        self._build_status()
        self._build_legend()

    # ---------------- 构建 ----------------

    def _build_header(self):
        box = tk.Frame(self, bg=BG_CARD)
        box.pack(fill="x", padx=16, pady=(14, 4))
        tk.Label(box, text="K-Means 聚类演示", bg=BG_CARD, fg=TEXT_MAIN,
                 font=FONT_TITLE, anchor="w").pack(fill="x")
        tk.Label(box, text="参数 · 状态 · 图例", bg=BG_CARD, fg=TEXT_WEAK,
                 font=FONT_SMALL, anchor="w").pack(fill="x")

    def _divider(self):
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=16, pady=8)

    def _section(self, text):
        tk.Label(self, text=text, bg=BG_CARD, fg=TEXT_WEAK, font=FONT_SECTION,
                 anchor="w").pack(fill="x", padx=16, pady=(0, 4))

    def _build_params(self):
        self._divider()
        self._section("参数设置")

        # K 值：2~5 分段按钮
        tk.Label(self, text="K 值（簇数）", bg=BG_CARD, fg=TEXT_SUB,
                 font=FONT_SMALL, anchor="w").pack(fill="x", padx=16)
        row = tk.Frame(self, bg=BG_CARD)
        row.pack(fill="x", padx=16, pady=(5, 2))
        self.k_buttons = {}
        for value in (2, 3, 4, 5):
            btn = tk.Button(row, text=str(value), font=FONT_BOLD, width=3, bd=0,
                            relief="flat", cursor="hand2", padx=0, pady=3,
                            command=lambda v=value: self._select_k(v))
            btn.pack(side="left", padx=(0, 6))
            self.k_buttons[value] = btn
        self._paint_k_buttons()

        # 数据规模 N
        head = tk.Frame(self, bg=BG_CARD)
        head.pack(fill="x", padx=16, pady=(10, 0))
        tk.Label(head, text="数据规模  N", bg=BG_CARD, fg=TEXT_SUB,
                 font=FONT_SMALL).pack(side="left")
        self.n_value = tk.Label(head, text="", bg=BG_CARD, fg=ACCENT_DARK, font=FONT_BOLD)
        self.n_value.pack(side="right")

        self.n_scale = tk.Scale(self, from_=10, to=200, resolution=10, orient="horizontal",
                                bg=BG_CARD, troughcolor=CHIP_BG, highlightthickness=0, bd=0,
                                sliderlength=16, showvalue=0, activebackground=ACCENT,
                                fg=TEXT_SUB, command=self._on_n_move)
        self.n_scale.set(self.n)
        self.n_scale.pack(fill="x", padx=14, pady=(0, 2))
        self.n_scale.bind("<ButtonRelease-1>", lambda _e: self._commit_n())
        self._on_n_move(self.n)

        # 播放速度
        head = tk.Frame(self, bg=BG_CARD)
        head.pack(fill="x", padx=16, pady=(6, 0))
        tk.Label(head, text="播放速度", bg=BG_CARD, fg=TEXT_SUB,
                 font=FONT_SMALL).pack(side="left")
        self.speed_value = tk.Label(head, text="", bg=BG_CARD, fg=ACCENT_DARK, font=FONT_BOLD)
        self.speed_value.pack(side="right")

        self.speed_scale = tk.Scale(self, from_=1, to=10, resolution=1, orient="horizontal",
                                    bg=BG_CARD, troughcolor=CHIP_BG, highlightthickness=0, bd=0,
                                    sliderlength=16, showvalue=0, activebackground=ACCENT,
                                    fg=TEXT_SUB, command=self._on_speed_move)
        self.speed_scale.set(self.speed)
        self.speed_scale.pack(fill="x", padx=14, pady=(0, 2))
        self.speed_scale.bind("<ButtonRelease-1>", lambda _e: self._commit_speed())
        self._on_speed_move(self.speed)

    def _build_status(self):
        self._divider()
        self._section("运行状态")

        row = tk.Frame(self, bg=BG_CARD)
        row.pack(fill="x", padx=16)
        tk.Label(row, text="当前轮次", bg=BG_CARD, fg=TEXT_SUB, font=FONT_SMALL).pack(side="left")
        self.turn_label = tk.Label(row, text="0 / %d" % self.max_turn,
                                   bg=BG_CARD, fg=TEXT_MAIN, font=FONT_BOLD)
        self.turn_label.pack(side="right")

        self.progress = ttk.Progressbar(self, style="Km.Horizontal.TProgressbar",
                                        mode="determinate", maximum=max(1, self.max_turn),
                                        value=0)
        self.progress.pack(fill="x", padx=16, pady=(6, 8))

        row = tk.Frame(self, bg=BG_CARD)
        row.pack(fill="x", padx=16)
        tk.Label(row, text="当前步骤", bg=BG_CARD, fg=TEXT_SUB, font=FONT_SMALL).pack(side="left")
        self.phase_label = tk.Label(row, text="初始化", bg=CHIP_BG, fg=TEXT_MAIN,
                                    font=FONT_SMALL, padx=8, pady=1)
        self.phase_label.pack(side="right")

        # SSE 卡片
        card = tk.Frame(self, bg=BG_APP)
        card.pack(fill="x", padx=16, pady=(8, 8))
        tk.Label(card, text="SSE（误差平方和）", bg=BG_APP, fg=TEXT_SUB, font=FONT_SMALL,
                 anchor="w").pack(fill="x", padx=10, pady=(6, 0))
        line = tk.Frame(card, bg=BG_APP)
        line.pack(fill="x", padx=10, pady=(0, 6))
        self.sse_label = tk.Label(line, text="—", bg=BG_APP, fg=TEXT_MAIN, font=FONT_SSE)
        self.sse_label.pack(side="left")
        self.delta_label = tk.Label(line, text="", bg=BG_APP, fg=TEXT_WEAK, font=FONT_BOLD)
        self.delta_label.pack(side="right", pady=(8, 0))

        # 各簇点数
        tk.Label(self, text="各簇点数", bg=BG_CARD, fg=TEXT_SUB, font=FONT_SMALL,
                 anchor="w").pack(fill="x", padx=16)
        self.count_box = tk.Frame(self, bg=BG_CARD)
        self.count_box.pack(fill="x", padx=16, pady=(3, 6))
        self.count_labels = []
        self._rebuild_counts(self.k)

        # 提示 / 收敛信息
        self.hint = tk.Label(self, text="就绪：点击「开始」自动播放，或「单步」逐帧演示。",
                             bg=BG_CARD, fg=TEXT_SUB, font=FONT_SMALL, anchor="w",
                             justify="left", wraplength=self.WIDTH - 36)
        self.hint.pack(fill="x", padx=16, pady=(0, 6))

    def _build_legend(self):
        self._divider()
        self._section("图例")
        self.legend_box = tk.Frame(self, bg=BG_CARD)
        self.legend_box.pack(fill="x", padx=16, pady=(2, 12))
        self._rebuild_legend(self.k)

    # ---------------- 内部交互 ----------------

    def _paint_k_buttons(self):
        for value, btn in self.k_buttons.items():
            if value == self.k:
                btn.configure(bg=ACCENT, fg="#FFFFFF", activebackground=ACCENT_DARK,
                              activeforeground="#FFFFFF")
            else:
                btn.configure(bg=CHIP_BG, fg=TEXT_SUB, activebackground="#E1E7EE",
                              activeforeground=TEXT_MAIN)

    def _select_k(self, value):
        if value == self.k:
            return
        self.k = int(value)
        self._paint_k_buttons()
        self._rebuild_counts(self.k)
        self._rebuild_legend(self.k)
        _fire(self.on_k_change, self.k)

    def _on_n_move(self, value):
        self.n = int(round(float(value)))
        self.n_value.configure(text="%d 点" % self.n)

    def _commit_n(self):
        _fire(self.on_n_change, self.n)

    def _on_speed_move(self, value):
        self.speed = int(round(float(value)))
        self.speed_value.configure(text="%d 档" % self.speed)

    def _commit_speed(self):
        _fire(self.on_speed_change, self.speed)

    def _rebuild_counts(self, k):
        for child in self.count_box.winfo_children():
            child.destroy()
        self.count_labels = []
        for i in range(k):
            row = tk.Frame(self.count_box, bg=BG_CARD)
            row.pack(fill="x", pady=1)
            chip = tk.Canvas(row, width=12, height=12, bg=BG_CARD, highlightthickness=0)
            chip.create_oval(1, 1, 11, 11, fill=cluster_fill(i), outline="")
            chip.pack(side="left", padx=(0, 6))
            tk.Label(row, text=cluster_name(i), bg=BG_CARD, fg=TEXT_SUB,
                     font=FONT_SMALL).pack(side="left")
            value = tk.Label(row, text="0", bg=BG_CARD, fg=TEXT_MAIN, font=FONT_BOLD)
            value.pack(side="right")
            self.count_labels.append(value)

    def _rebuild_legend(self, k):
        for child in self.legend_box.winfo_children():
            child.destroy()

        # 三簇散点：与界面 A draw_points 同源——纯填充、无描边
        for i in range(k):
            row = tk.Frame(self.legend_box, bg=BG_CARD)
            row.pack(fill="x", pady=1)
            chip = tk.Canvas(row, width=14, height=14, bg=BG_CARD, highlightthickness=0)
            chip.create_oval(2, 2, 12, 12, fill=cluster_fill(i), outline="")
            chip.pack(side="left", padx=(0, 7))
            tk.Label(row, text="%s 的点" % cluster_name(i), bg=BG_CARD, fg=TEXT_SUB,
                     font=FONT_SMALL).pack(side="left")

        # 质心：与界面 A draw_centroids 同源——黑色粗描边打底 + 簇色细线覆盖
        row = tk.Frame(self.legend_box, bg=BG_CARD)
        row.pack(fill="x", pady=1)
        chip = tk.Canvas(row, width=14, height=14, bg=BG_CARD, highlightthickness=0)
        for x1, y1, x2, y2 in ((2, 2, 12, 12), (12, 2, 2, 12)):
            chip.create_line(x1, y1, x2, y2, fill=CENTROID_OUTLINE, width=4,
                             capstyle=tk.ROUND)
            chip.create_line(x1, y1, x2, y2, fill=cluster_fill(0), width=2,
                             capstyle=tk.ROUND)
        chip.pack(side="left", padx=(0, 7))
        tk.Label(row, text="质心（黑边簇色叉号）", bg=BG_CARD, fg=TEXT_SUB,
                 font=FONT_SMALL).pack(side="left")

        # 轨迹：与界面 A draw_trajectory 同源——簇浅色虚线
        row = tk.Frame(self.legend_box, bg=BG_CARD)
        row.pack(fill="x", pady=1)
        chip = tk.Canvas(row, width=14, height=14, bg=BG_CARD, highlightthickness=0)
        chip.create_line(1, 7, 13, 7, fill=light_color(0), width=2, dash=(5, 4))
        chip.pack(side="left", padx=(0, 7))
        tk.Label(row, text="质心移动轨迹（簇色虚线）", bg=BG_CARD, fg=TEXT_SUB,
                 font=FONT_SMALL).pack(side="left")

        # 未分配点：与界面 A NEUTRAL 同源
        row = tk.Frame(self.legend_box, bg=BG_CARD)
        row.pack(fill="x", pady=1)
        chip = tk.Canvas(row, width=14, height=14, bg=BG_CARD, highlightthickness=0)
        chip.create_oval(3, 3, 11, 11, fill=UNASSIGNED, outline="")
        chip.pack(side="left", padx=(0, 7))
        tk.Label(row, text="未分配的点（步骤 0）", bg=BG_CARD, fg=TEXT_SUB,
                 font=FONT_SMALL).pack(side="left")

    # ---------------- 对外接口 ----------------

    def get_values(self):
        """返回控制层需要的三个参数：K、数据规模、速度档位。"""
        return {"k": self.k, "n": self.n, "speed": self.speed}

    def speed_delay_ms(self, fast=120, slow=1200):
        """速度档位 1~10 换算成自动播放的间隔毫秒。"""
        ratio = (self.speed - 1) / 9.0
        return int(round(slow - (slow - fast) * ratio))

    def update_state(self, state):
        """用一帧状态快照刷新状态区。"""
        turn = int(read_field(state, "turn", 0) or 0)
        max_turn = int(read_field(state, "max_turn", self.max_turn) or self.max_turn)
        converged = bool(read_field(state, "converged", False))
        phase = read_field(state, "phase", "") or ""
        sse = read_field(state, "sse", None)
        delta = read_field(state, "sse_delta", None)
        counts = read_field(state, "counts", None)
        k = int(read_field(state, "k", self.k) or self.k)

        if k != self.k:
            self.k = k
            self._paint_k_buttons()
            self._rebuild_counts(k)
            self._rebuild_legend(k)

        self.max_turn = max_turn
        self.turn_label.configure(text="%d / %d" % (turn, max_turn))
        self.progress.configure(maximum=max(1, max_turn))
        self.progress["value"] = min(turn, max_turn)
        self.phase_label.configure(text=phase or "—")

        self.sse_label.configure(text="—" if sse is None else "%.2f" % float(sse))
        if delta is None:
            self.delta_label.configure(text="", fg=TEXT_WEAK)
        elif delta < 0:
            self.delta_label.configure(text="↓ %.2f" % abs(float(delta)), fg=TREND_DOWN)
        elif delta > 0:
            self.delta_label.configure(text="↑ %.2f" % float(delta), fg=TREND_UP)
        else:
            self.delta_label.configure(text="±0.00", fg=TEXT_WEAK)

        if counts is not None:
            for i, label in enumerate(self.count_labels):
                label.configure(text=str(counts[i]) if i < len(counts) else "0")

        if converged:
            self.hint.configure(text="已收敛：所有质心位移小于阈值，迭代结束。", fg=TREND_DOWN)
        elif turn == 0:
            self.hint.configure(text="就绪：点击「开始」自动播放，或「单步」逐帧演示。", fg=TEXT_SUB)
        else:
            self.hint.configure(text="第 %d 轮：%s" % (turn, phase or "迭代中"), fg=TEXT_SUB)


class ControlBar(tk.Frame):
    """底部播放控制栏：开始 / 暂停、单步、上一步、重新撒点。"""

    def __init__(self, master, on_start=None, on_pause=None, on_step=None,
                 on_prev=None, on_reset=None):
        super().__init__(master, bg=BG_CARD, bd=0, highlightthickness=1,
                         highlightbackground=BORDER)
        _ensure_style()
        self.on_start = on_start
        self.on_pause = on_pause
        self.on_step = on_step
        self.on_prev = on_prev
        self.on_reset = on_reset
        self.playing = False

        left = tk.Frame(self, bg=BG_CARD)
        left.pack(side="left", padx=12, pady=10)
        self.btn_start = self._make_button(left, "▶  开始", self._toggle, "primary")
        self.btn_start.pack(side="left", padx=(0, 8))
        self.btn_step = self._make_button(left, "⏭  单步", lambda: _fire(self.on_step))
        self.btn_step.pack(side="left", padx=(0, 8))
        self.btn_prev = self._make_button(left, "⏮  上一步", lambda: _fire(self.on_prev))
        self.btn_prev.pack(side="left", padx=(0, 8))
        self.btn_reset = self._make_button(left, "⟳  重新撒点", lambda: _fire(self.on_reset))
        self.btn_reset.pack(side="left")

        right = tk.Frame(self, bg=BG_CARD)
        right.pack(side="right", padx=16)
        self.state_label = tk.Label(right, text="● 就绪", bg=BG_CARD, fg=TEXT_WEAK,
                                    font=FONT_BODY)
        self.state_label.pack()

    def _make_button(self, parent, text, command, kind="normal"):
        if kind == "primary":
            bg, hover, fg = ACCENT, ACCENT_DARK, "#FFFFFF"
        else:
            bg, hover, fg = CHIP_BG, "#E1E7EE", TEXT_MAIN
        btn = tk.Button(parent, text=text, command=command, font=FONT_BOLD, bd=0,
                        relief="flat", bg=bg, fg=fg, activebackground=hover,
                        activeforeground=fg, disabledforeground=TEXT_WEAK,
                        cursor="hand2", padx=14, pady=6)

        def on_enter(_event):
            if str(btn["state"]) != "disabled":
                btn.configure(bg=hover)

        def on_leave(_event):
            btn.configure(bg=bg)

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        return btn

    def _toggle(self):
        if self.playing:
            _fire(self.on_pause)
        else:
            _fire(self.on_start)

    # ---------------- 对外接口 ----------------

    def set_playing(self, playing):
        self.playing = bool(playing)
        self.btn_start.configure(text="⏸  暂停" if self.playing else "▶  开始")

    def set_state(self, text, color=TEXT_WEAK):
        self.state_label.configure(text=text, fg=color)

    def set_prev_enabled(self, enabled):
        self.btn_prev.configure(state="normal" if enabled else "disabled")
        if not enabled:
            self.btn_prev.configure(bg=CHIP_BG)


# --------------------------------------------------------------------------
# 单独预览：python ui_panel.py
# 只模拟状态数字的推进，用来检查面板排版、配色与按钮状态，不含真正的算法。
# --------------------------------------------------------------------------
class _PreviewApp(tk.Tk):
    MAX_TURN = 20
    START_SSE = 1180.0

    def __init__(self):
        super().__init__()
        self.title("K-Means 演示 · 界面 B 面板预览")
        self.configure(bg=BG_APP)
        self.geometry("960x620")
        self.minsize(880, 580)

        self.side = SidePanel(self, k=3, n=30, speed=5,
                              on_k_change=self._on_k,
                              on_n_change=self._on_n,
                              on_speed_change=self._on_speed)
        self.side.grid(row=0, column=0, sticky="nsw", padx=(12, 6), pady=(12, 6))

        self.canvas = tk.Canvas(self, bg=BG_CARD, highlightthickness=1,
                                highlightbackground=BORDER)
        self.canvas.grid(row=0, column=1, sticky="nsew", padx=(6, 12), pady=(12, 6))
        self.canvas.bind("<Configure>", self._draw_placeholder)

        self.bar = ControlBar(self, on_start=self._play, on_pause=self._pause,
                              on_step=self._step, on_prev=self._prev,
                              on_reset=self._reset)
        self.bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 12))

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._timer = None
        self.turn = 0
        self.sse = self.START_SSE
        self.counts = [0] * self.side.k
        self.converged = False
        self._push()

    def _draw_placeholder(self, _event=None):
        self.canvas.delete("ph")
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        self.canvas.create_text(
            width / 2, height / 2,
            text="散点画布区域\n（由界面 A 的 ui_canvas 负责，此处仅占位）",
            fill=TEXT_WEAK, font=(FONT, 12), justify="center", tags="ph")

    def _phase(self):
        if self.turn == 0:
            return "初始化"
        if self.converged:
            return "判定"
        return "分配" if self.turn % 2 else "更新"

    def _push(self, delta=None):
        self.side.update_state({
            "turn": self.turn,
            "max_turn": self.MAX_TURN,
            "sse": None if self.turn == 0 else self.sse,
            "sse_delta": delta,
            "counts": self.counts,
            "converged": self.converged,
            "phase": self._phase(),
            "k": self.side.k,
        })
        self.bar.set_prev_enabled(self.turn > 0)
        if self.converged:
            self.bar.set_state("● 已收敛", TREND_DOWN)
        elif self.bar.playing:
            self.bar.set_state("● 自动播放中", ACCENT)
        elif self.turn == 0:
            self.bar.set_state("● 就绪", TEXT_WEAK)
        else:
            self.bar.set_state("● 已暂停", TEXT_WEAK)

    def _split_counts(self):
        k = self.side.k
        base = self.side.n // k
        counts = [base] * k
        for i in range(self.side.n - base * k):
            counts[i % k] += 1
        return counts

    def _step(self):
        if self.converged:
            return
        self.turn += 1
        delta = -round(max(self.sse * 0.18, 8.0), 2)
        self.sse = round(self.sse + delta, 2)
        self.counts = self._split_counts()
        if self.turn >= 6:
            self.converged = True
            self.bar.set_playing(False)
            if self._timer is not None:
                self.after_cancel(self._timer)
                self._timer = None
        self._push(delta)

    def _prev(self):
        if self.turn <= 0:
            return
        self.turn -= 1
        self.converged = False
        self.sse = self.START_SSE
        self.counts = [0] * self.side.k
        # 回退时近似还原 SSE 与点数（真实程序由 snapshot 栈给出精确值）
        for _ in range(self.turn):
            self.sse = round(self.sse * 0.82, 2)
            self.counts = self._split_counts()
        self._push()

    def _reset(self):
        if self._timer is not None:
            self.after_cancel(self._timer)
            self._timer = None
        self.turn = 0
        self.sse = self.START_SSE
        self.counts = [0] * self.side.k
        self.converged = False
        self.bar.set_playing(False)
        self._push()

    def _play(self):
        if self.converged:
            return
        self.bar.set_playing(True)
        self._push()
        self._tick()

    def _tick(self):
        if not self.bar.playing:
            return
        self._step()
        if self.bar.playing and not self.converged:
            self._timer = self.after(self.side.speed_delay_ms(), self._tick)

    def _pause(self):
        if self._timer is not None:
            self.after_cancel(self._timer)
            self._timer = None
        self.bar.set_playing(False)
        self._push()

    def _on_k(self, _k):
        self._reset()

    def _on_n(self, _n):
        self._reset()

    def _on_speed(self, _speed):
        pass


if __name__ == "__main__":
    _PreviewApp().mainloop()
