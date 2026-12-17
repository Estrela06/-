# -*- coding: utf-8 -*-
"""
main.py —— 事件控制层（集成工程师主责）

职责（分工表第 6 行）：
  · 按钮事件串联（下一步 / 上一步 / 自动播放 / 重新撒点）
  · 单步 / 回放状态机（基于快照栈实现「上一步」回退到任意历史帧）
  · 模块串联：core 算法 ↔ ui 界面 ↔ 快照传递
  · 自动播放定时器（可变速）

运行方式：
  python main.py
"""

import random
import tkinter as tk

import core
from core import Snapshot, generate_data, init_centroids, make_initial_state, step
from ui import App


class Controller:
    """把 core（算法）与 ui（界面）粘起来的状态机。

    状态栈设计（对应需求 F4「采用步骤快照机制」）：
      history: List[Snapshot] —— 每执行一次 step()，把旧快照压栈；
      current : Snapshot       —— 当前展示的快照；
      「上一步」就是从栈顶弹出并恢复，直到回到步骤 0。
      「重新撒点」会清空历史并回到初始化帧。
    """

    def __init__(self, app: App):
        self.app = app

        # ---- 参数（与界面控件联动） ----
        self.k = app.k_var.get()
        self.n = app.n_var.get()
        self.speed_ms = app.speed_var.get()

        # ---- 状态 ----
        self.current: Snapshot | None = None
        self.history: list[Snapshot] = []   # 快照栈，支持回放
        self.auto_running: bool = False
        self._auto_job = None                # after() 返回的定时器 id

        # ---- 注册界面回调（集成层核心动作） ----
        app.on_next = self.on_next
        app.on_prev = self.on_prev
        app.on_play_toggle = self.on_play_toggle
        app.on_regenerate = self.on_regenerate
        app.on_k_changed = self.on_k_changed
        app.on_n_changed = self.on_n_changed
        app.on_speed_changed = self.on_speed_changed

        # ---- 首次撒点初始化 ----
        self.on_regenerate()

    # ---------------- 初始化 / 重新撒点（F1） ----------------
    def on_regenerate(self):
        """F1 + F2：生成 N 个随机点，随机放置 K 个质心，清空历史回到步骤 0。"""
        self._stop_auto()
        points = generate_data(self.n)
        centroids = init_centroids(points, self.k)
        self.current = make_initial_state(points, centroids)
        self.history.clear()
        self._refresh()

    # ---------------- 单步（F3） ----------------
    def on_next(self):
        """执行一次 step：分配 → 更新 → 判定。把旧快照压栈。"""
        if self.current is None:
            return
        if self.current.step_phase == 'done':
            return                       # 已收敛，不再推进
        self._stop_auto()
        self.history.append(self.current)           # 旧帧入栈，供回放
        self.current = step(self.current)
        self._refresh()

    # ---------------- 上一步 / 回放（F4） ----------------
    def on_prev(self):
        """从快照栈弹出上一帧，回退到任意历史状态。"""
        self._stop_auto()
        if not self.history:
            return                       # 已经是步骤 0，无可回退
        self.current = self.history.pop()
        self._refresh()

    # ---------------- 自动播放（F5） ----------------
    def on_play_toggle(self):
        """切换自动模式：按 speed_ms 的间隔连续 step 直到收敛或用户暂停。"""
        if self.auto_running:
            self._stop_auto()
            return
        if self.current is None or self.current.step_phase == 'done':
            return
        self.auto_running = True
        self.app.set_play_button_text(True)
        self._auto_tick()

    def _auto_tick(self):
        if not self.auto_running or self.current is None:
            return
        if self.current.step_phase == 'done':
            self._stop_auto()
            return
        # 自动模式下也走 on_next 的逻辑（压栈 + 推进 + 刷新）
        self.on_next()
        self._auto_job = self.app.root.after(self.speed_ms, self._auto_tick)

    def _stop_auto(self):
        self.auto_running = False
        self.app.set_play_button_text(False)
        if self._auto_job is not None:
            try:
                self.app.root.after_cancel(self._auto_job)
            except tk.TclError:
                pass
            self._auto_job = None

    # ---------------- 参数变化 ----------------
    def on_k_changed(self, k: int):
        self.k = k
        self.on_regenerate()             # K 变了必须重新初始化质心

    def on_n_changed(self, n: int):
        self.n = n
        self.on_regenerate()             # N 变了要重新生成点集

    def on_speed_changed(self, ms: int):
        self.speed_ms = ms              # 播放速度即时生效（下一帧起使用）

    # ---------------- 统一刷新 ----------------
    def _refresh(self):
        self.app.render(self.current)


def main():
    random.seed()  # 每次启动撒点不同
    app = App('K-Means 分步可视化演示 —— 集成版')
    Controller(app)
    app.mainloop()


if __name__ == '__main__':
    main()
