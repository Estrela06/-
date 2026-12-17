# -*- coding: utf-8 -*-
"""
ui.py —— 界面绘制模块（Tkinter，纯标准库）

职责（按分工表）：
  · 界面工程师 A：散点画布——画点、画质心（叉号）、画质心轨迹（虚线）、按簇着色高亮（F1/F2/F7）
  · 界面工程师 B：侧边栏、控制栏、按钮、状态文字、配色（F3~F6 的展示部分）

关键接口：
  App(title)             —— 创建主窗口，组装左侧参数/状态区 + 右侧画布 + 底部控制栏
  render(state)          —— 根据 Snapshot 重绘画布与状态文字
  bind_*                 —— 各类按钮/滑块回调注册（由 main.py 注入）
"""

import tkinter as tk
from tkinter import ttk

from core import Snapshot, CANVAS_RANGE

# ---------- 配色方案（界面 B 定） ----------
CLUSTER_COLORS = ['#00b8a9', '#f68d2e', '#4d96ff', '#e84393', '#6ab04c']  # 青/橙/蓝/粉/绿
POINT_GRAY = '#b8bec9'          # 未分配点（初始化时为灰色）
CENTROID_DARK = '#1d2b3a'       # 质心叉号描边
CANVAS_BG = '#f7f9fc'
PANEL_BG = '#eef1f6'


class App:
    """主窗口：左侧参数与状态区（320px）+ 右侧散点画布 + 底部播放控制栏。"""

    def __init__(self, title: str = 'K-Means 分步可视化演示'):
        self.root = tk.Tk()
        self.root.title(title)
        self.root.geometry('1080x680')
        self.root.minsize(960, 620)

        # ---- 回调占位：由 main.py（集成工程师）注入 ----
        self.on_next = None        # 单步
        self.on_prev = None        # 上一步（回放）
        self.on_play_toggle = None  # 自动播放开始/暂停
        self.on_regenerate = None  # 重新撒点
        self.on_k_changed = None   # K 值变化
        self.on_n_changed = None   # 数据规模变化
        self.on_speed_changed = None  # 播放速度变化

        self._build_layout()

    # ---------------- 布局 ----------------
    def _build_layout(self):
        # 左侧：参数与状态区
        self.panel = tk.Frame(self.root, bg=PANEL_BG, width=320)
        self.panel.pack(side=tk.LEFT, fill=tk.Y)
        self.panel.pack_propagate(False)

        tk.Label(self.panel, text='参数与状态', bg=PANEL_BG,
                 font=('Microsoft YaHei', 13, 'bold')).pack(pady=(16, 8))

        # K 值选择（2~5）
        k_frame = tk.Frame(self.panel, bg=PANEL_BG)
        k_frame.pack(fill=tk.X, padx=20, pady=6)
        tk.Label(k_frame, text='K 值（簇数）', bg=PANEL_BG,
                 font=('Microsoft YaHei', 10)).pack(anchor='w')
        self.k_var = tk.IntVar(value=3)
        k_box = tk.Frame(k_frame, bg=PANEL_BG)
        k_box.pack(fill=tk.X, pady=4)
        for k in (2, 3, 4, 5):
            tk.Radiobutton(k_box, text=f'K={k}', variable=self.k_var, value=k,
                           bg=PANEL_BG, font=('Microsoft YaHei', 9),
                           command=self._k_changed).pack(side=tk.LEFT, padx=2)

        # 数据规模滑块（N）
        n_frame = tk.Frame(self.panel, bg=PANEL_BG)
        n_frame.pack(fill=tk.X, padx=20, pady=6)
        tk.Label(n_frame, text='数据规模 N（点数）', bg=PANEL_BG,
                 font=('Microsoft YaHei', 10)).pack(anchor='w')
        self.n_var = tk.IntVar(value=30)
        self.n_scale = tk.Scale(n_frame, from_=10, to=100, orient=tk.HORIZONTAL,
                                variable=self.n_var, bg=PANEL_BG,
                                command=lambda _v: self._n_changed())
        self.n_scale.pack(fill=tk.X, pady=4)

        # 播放速度滑块
        sp_frame = tk.Frame(self.panel, bg=PANEL_BG)
        sp_frame.pack(fill=tk.X, padx=20, pady=6)
        tk.Label(sp_frame, text='自动播放速度（毫秒/步）', bg=PANEL_BG,
                 font=('Microsoft YaHei', 10)).pack(anchor='w')
        self.speed_var = tk.IntVar(value=800)
        tk.Scale(sp_frame, from_=200, to=2000, orient=tk.HORIZONTAL,
                 variable=self.speed_var, bg=PANEL_BG,
                 command=lambda _v: self._speed_changed()).pack(fill=tk.X, pady=4)

        ttk.Separator(self.panel, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10, padx=16)

        # 状态文字（F6：轮次 / 各簇点数 / SSE / 收敛提示）
        self.state_label = tk.Label(
            self.panel, text='等待初始化…', bg=PANEL_BG, justify=tk.LEFT,
            font=('Consolas', 10), fg='#2d3748')
        self.state_label.pack(fill=tk.X, padx=20, pady=4)

        ttk.Separator(self.panel, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10, padx=16)

        # 图例
        tk.Label(self.panel, text='图例', bg=PANEL_BG,
                 font=('Microsoft YaHei', 10, 'bold')).pack(anchor='w', padx=20)
        self.legend_box = tk.Frame(self.panel, bg=PANEL_BG)
        self.legend_box.pack(fill=tk.X, padx=20, pady=4)

        # 右侧：散点画布
        self.canvas_wrap = tk.Frame(self.root, bg='white')
        self.canvas_wrap.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(self.canvas_wrap, bg=CANVAS_BG,
                                highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # 底部：播放控制栏
        self.toolbar = tk.Frame(self.root, bg=PANEL_BG, height=56)
        self.toolbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.toolbar.pack_propagate(False)

        self.btn_next = tk.Button(self.toolbar, text='下一步 ▶', width=10,
                                  font=('Microsoft YaHei', 10),
                                  command=self._next)
        self.btn_next.pack(side=tk.LEFT, padx=8, pady=10)

        self.btn_prev = tk.Button(self.toolbar, text='◀ 上一步', width=10,
                                  font=('Microsoft YaHei', 10),
                                  command=self._prev)
        self.btn_prev.pack(side=tk.LEFT, padx=8, pady=10)

        self.btn_play = tk.Button(self.toolbar, text='自动播放', width=10,
                                  font=('Microsoft YaHei', 10),
                                  command=self._play_toggle)
        self.btn_play.pack(side=tk.LEFT, padx=8, pady=10)

        self.btn_regen = tk.Button(self.toolbar, text='重新撒点', width=10,
                                   font=('Microsoft YaHei', 10),
                                   command=self._regenerate)
        self.btn_regen.pack(side=tk.LEFT, padx=8, pady=10)

    # ---------------- 回调桥接（转发给 main.py 注入的处理器） ----------------
    def _next(self):
        if self.on_next:
            self.on_next()

    def _prev(self):
        if self.on_prev:
            self.on_prev()

    def _play_toggle(self):
        if self.on_play_toggle:
            self.on_play_toggle()

    def _regenerate(self):
        if self.on_regenerate:
            self.on_regenerate()

    def _k_changed(self):
        if self.on_k_changed:
            self.on_k_changed(self.k_var.get())

    def _n_changed(self):
        if self.on_n_changed:
            self.on_n_changed(self.n_var.get())

    def _speed_changed(self):
        if self.on_speed_changed:
            self.on_speed_changed(self.speed_var.get())

    # ---------------- 画布绘制 ----------------
    def _to_canvas(self, x: float, y: float):
        """把数据坐标（0~100）映射到画布像素坐标。"""
        w = self.canvas.winfo_width() or 800
        h = self.canvas.winfo_height() or 600
        lo, hi = CANVAS_RANGE
        px = (x - lo) / (hi - lo) * (w - 40) + 20
        # 注意：屏幕 y 轴向下，数据 y 向上，所以翻转
        py = h - 20 - (y - lo) / (hi - lo) * (h - 40)
        return px, py

    def render(self, state: Snapshot):
        """根据快照重绘画布与状态文字。"""
        self.canvas.delete('all')
        w = self.canvas.winfo_width() or 800
        h = self.canvas.winfo_height() or 600

        # ---- 1) 质心轨迹（虚线，F7） ----
        for cid, traj in enumerate(state.trajectories):
            color = CLUSTER_COLORS[cid % len(CLUSTER_COLORS)]
            pts = [self._to_canvas(x, y) for (x, y) in traj]
            if len(pts) >= 2:
                flat = [v for p in pts for v in p]
                self.canvas.create_line(*flat, fill=color, dash=(4, 3),
                                        width=1.5, arrow=tk.LAST,
                                        arrowshape=(6, 8, 3))

        # ---- 2) 散点（按簇着色；未分配为灰色） ----
        r = 5
        for (x, y), lab in zip(state.points, state.labels):
            px, py = self._to_canvas(x, y)
            color = CLUSTER_COLORS[lab % len(CLUSTER_COLORS)] if lab >= 0 else POINT_GRAY
            self.canvas.create_oval(px - r, py - r, px + r, py + r,
                                     fill=color, outline='white', width=1)

        # ---- 3) 质心：深色叉号 ----
        for cid, (x, y) in enumerate(state.centroids):
            px, py = self._to_canvas(x, y)
            s = 9
            dc = CLUSTER_COLORS[cid % len(CLUSTER_COLORS)]
            self.canvas.create_line(px - s, py - s, px + s, py + s,
                                    fill=CENTROID_DARK, width=2.5)
            self.canvas.create_line(px - s, py + s, px + s, py - s,
                                    fill=CENTROID_DARK, width=2.5)
            self.canvas.create_oval(px - s - 2, py - s - 2, px + s + 2, py + s + 2,
                                     outline=dc, width=1.5)

        # ---- 4) 图例 ----
        for wg in self.legend_box.winfo_children():
            wg.destroy()
        counts = [0] * len(state.centroids)
        for lab in state.labels:
            if lab >= 0:
                counts[lab] += 1
        for cid in range(len(state.centroids)):
            row = tk.Frame(self.legend_box, bg=PANEL_BG)
            row.pack(side=tk.LEFT, padx=6)
            color = CLUSTER_COLORS[cid % len(CLUSTER_COLORS)]
            self.canvas  # placeholder to keep linter quiet
            tk.Label(row, text=f'●', fg=color, bg=PANEL_BG,
                     font=('Arial', 10)).pack()
            tk.Label(row, text=f'C{cid+1}:{counts[cid]}点', bg=PANEL_BG,
                     font=('Microsoft YaHei', 8)).pack()

        # ---- 5) 状态文字（F6） ----
        if state.step_phase == 'done':
            tip = f'✅ 已收敛（第 {state.round_no} 轮）'
        elif state.step_phase == 'init':
            tip = '步骤 0：已初始化，点击「下一步」开始分配'
        else:
            tip = f'进行中…（第 {state.round_no} 轮）'

        lines = [
            tip,
            f'K = {len(state.centroids)}    N = {len(state.points)}',
            f'SSE（误差平方和）= {state.sse:.2f}',
            f'阶段：{state.step_phase}',
        ]
        self.state_label.config(text='\n'.join(lines))

    # ---------------- 按钮文案切换 ----------------
    def set_play_button_text(self, auto_running: bool):
        self.btn_play.config(text='⏸ 暂停' if auto_running else '自动播放')

    def mainloop(self):
        self.root.mainloop()
