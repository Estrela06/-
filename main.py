# -*- coding: utf-8 -*-
"""
main.py —— 事件控制层（集成工程师主责：孙韶涵）

职责（分工表第 6 行 / docs/integration.md）：
  · 按钮事件串联：把界面 B 的 SidePanel / ControlBar 回调接到算法层 core
  · 单步 / 回放状态机：基于不可变快照帧栈实现「上一步」回退到任意历史帧
  · 自动播放：tkinter after() 定时器，按 speed_delay_ms() 间隔连续迭代至收敛
  · 坐标 ×8 映射契约：算法层 [0,1] → 界面层 [0,8]，在本层统一缩放
  · 模块串联：core（算法） + ui.ScatterCanvas（画布） + ui_panel（侧边栏/控制栏）

运行方式（在仓库根目录）：
  python main.py
依赖：core.py（算法 A/B）、ui.py（界面 A）、ui_panel.py（界面 B），均为标准库实现。
"""

import random
import tkinter as tk
from dataclasses import dataclass
from typing import List, Optional

import core
from core import (Point, Centroid, generate_points, init_centroids,
                  assign_clusters, update_centroids, sse,
                  has_converged, UNASSIGNED, MAX_ITER)
from ui import ScatterCanvas
from ui_panel import (SidePanel, ControlBar, BG_APP, ACCENT, TREND_DOWN,
                      TEXT_WEAK, TEXT_SUB)

# 算法层坐标系 [0,1] → 界面层坐标系 [0,8] 的映射系数（见 integration.md 步骤二）
UI_SCALE = 8.0


# ---------------------------------------------------------------------------
# 快照帧：不可变状态，是「回放」的载体（需求 F4 步骤照相机机制）
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Frame:
    """一帧不可变快照：点坐标/簇归属、质心位置、轨迹、轮次、SSE、各簇点数。

    所有坐标均为算法层 [0,1] 原值，渲染时再统一乘 UI_SCALE 映射到 [0,8]。
    """
    points: tuple          # ((x, y, cluster), ...)  算法坐标
    centroids: tuple       # ((x, y), ...)           算法坐标
    trajectories: tuple    # (((x, y), ...), ...)    每个质心的历史
    turn: int              # 已完成的迭代轮次（0 = 刚初始化）
    sse_val: float          # 当前 SSE（turn=0 时为 0）
    sse_delta: float       # 相对上一轮的变化（负数=下降）
    counts: tuple          # 各簇点数
    converged: bool        # 是否已收敛（含达到最大迭代次数）
    phase: str             # 当前步骤文字：初始化 / 分配 / 更新 / 判定
    k: int


def _build_init_frame(points: List[Point], centroids: List[Centroid],
                      k: int) -> Frame:
    """步骤 0（初始化）帧：所有点未分配（灰色），质心轨迹仅含初始位置。"""
    return Frame(
        points=tuple((p.x, p.y, p.cluster) for p in points),
        centroids=tuple((c.x, c.y) for c in centroids),
        trajectories=tuple(tuple(c.history) for c in centroids),
        turn=0,
        sse_val=0.0,
        sse_delta=0.0,
        counts=tuple(0 for _ in range(k)),
        converged=False,
        phase="初始化",
        k=k,
    )


def _rebuild_state(frame: Frame):
    """从快照帧还原出 core 的可变对象（Point / Centroid），用于「下一步」继续迭代。

    因为 core 的 assign/update 是原地修改，每一轮都必须从快照重建，
    避免上一轮的 mutate 污染下一帧，保证快照回放的一致性。
    """
    points = [Point(x, y, cluster) for (x, y, cluster) in frame.points]
    centroids = [Centroid(x, y, history=list(hist))
                 for (x, y), hist in zip(frame.centroids, frame.trajectories)]
    return points, centroids


# ---------------------------------------------------------------------------
# 控制器：把 core / ScatterCanvas / SidePanel / ControlBar 粘起来
# ---------------------------------------------------------------------------
class Controller:
    def __init__(self, root: tk.Tk):
        self.root = root

        # ---- 参数（默认值与界面 B 一致：K=3, N=30, 速度=5 档） ----
        self.k = 3
        self.n = 30
        self.rng = random.Random()

        # ---- 快照帧栈（回放机制核心） ----
        self.frames: List[Frame] = []
        self.idx: int = 0               # 当前展示帧下标
        self._last_sse: float = 0.0     # 上一轮 SSE，用于算 sse_delta

        # ---- 自动播放定时器 ----
        self._auto_job: Optional[str] = None

        # ---- 界面组装 ----
        self.side = SidePanel(
            root, k=self.k, n=self.n, speed=5, max_turn=MAX_ITER,
            on_k_change=self.on_k_change,
            on_n_change=self.on_n_change,
            on_speed_change=self.on_speed_change,
        )
        self.side.grid(row=0, column=0, sticky="nsw", padx=(12, 6), pady=(12, 6))

        self.canvas = ScatterCanvas(root, width=800, height=600)
        self.canvas.grid(row=0, column=1, sticky="nsew", padx=(6, 12), pady=(12, 6))

        self.bar = ControlBar(
            root,
            on_start=self.on_start,
            on_pause=self.on_pause,
            on_step=self.on_step,
            on_prev=self.on_prev,
            on_reset=self.on_reset,
        )
        self.bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 12))

        root.grid_rowconfigure(0, weight=1)
        root.grid_columnconfigure(1, weight=1)

        # ---- 首次撒点初始化 ----
        self.on_reset()

    # ------------------------------------------------------------------
    # 生成 / 重新撒点（F1 + F2）
    # ------------------------------------------------------------------
    def on_reset(self):
        """清空历史、回到步骤 0：生成 N 个随机点 + 随机放置 K 个质心。"""
        self._stop_auto()
        points = generate_points(self.n, self.rng)
        centroids = init_centroids(self.k, self.rng)
        self.frames = [_build_init_frame(points, centroids, self.k)]
        self.idx = 0
        self._last_sse = 0.0
        self._refresh()

    # ------------------------------------------------------------------
    # 单步（F3）：分配 → 更新质心 → 判定
    # ------------------------------------------------------------------
    def on_step(self, from_auto: bool = False):
        """执行一轮完整迭代，把旧帧留在栈里、新帧追加到末尾。

        from_auto=True 表示由自动播放的 _auto_tick 调用，此时不停止播放；
        手动点「单步」时用默认值 False，会先停止正在进行的自动播放。
        """
        cur = self.frames[self.idx]
        if cur.converged:
            return                          # 已收敛，不再推进
        if not from_auto:
            self._stop_auto()

        # 从当前快照重建可变状态，再走算法三步
        points, centroids = _rebuild_state(cur)
        assign_clusters(points, centroids)          # 步骤 1：分配
        shifts = update_centroids(points, centroids)  # 步骤 2：更新质心
        round_no = cur.turn + 1
        cur_sse = sse(points, centroids)           # 步骤 3：SSE
        converged = has_converged(shifts, round_no)

        counts = [0] * self.k
        for p in points:
            if p.cluster >= 0:
                counts[p.cluster] += 1

        frame = Frame(
            points=tuple((p.x, p.y, p.cluster) for p in points),
            centroids=tuple((c.x, c.y) for c in centroids),
            trajectories=tuple(tuple(c.history) for c in centroids),
            turn=round_no,
            sse_val=cur_sse,
            sse_delta=cur_sse - self._last_sse,
            counts=tuple(counts),
            converged=converged,
            phase="判定" if converged else "更新",
            k=self.k,
        )
        self._last_sse = cur_sse

        # 若用户回退到了历史帧又点了下一步，丢弃历史帧之后的分支
        if self.idx < len(self.frames) - 1:
            self.frames = self.frames[:self.idx + 1]
        self.frames.append(frame)
        self.idx = len(self.frames) - 1
        self._refresh()

    # ------------------------------------------------------------------
    # 上一步 / 回放（F4）：只移动快照指针，不重算
    # ------------------------------------------------------------------
    def on_prev(self):
        self._stop_auto()
        if self.idx <= 0:
            return                          # 已经是步骤 0，无可回退
        self.idx -= 1
        # 回退后要把「上一轮 SSE」基准恢复，避免 delta 算错
        self._last_sse = self.frames[self.idx].sse_val
        self._refresh()

    # ------------------------------------------------------------------
    # 自动播放（F5）
    # ------------------------------------------------------------------
    def on_start(self):
        cur = self.frames[self.idx]
        if cur.converged:
            return
        self.bar.set_playing(True)
        self._auto_tick()

    def on_pause(self):
        self._stop_auto()

    def _auto_tick(self):
        if not self.bar.playing:
            return
        cur = self.frames[self.idx]
        if cur.converged:
            self._stop_auto()
            return
        self.on_step(from_auto=True)        # 走单步逻辑（含压栈），保持播放状态
        if self.frames[self.idx].converged:
            self._stop_auto()               # 本轮达成收敛：停止播放、复位按钮
        else:
            delay = self.side.speed_delay_ms()
            self._auto_job = self.root.after(delay, self._auto_tick)

    def _stop_auto(self):
        self.bar.set_playing(False)
        if self._auto_job is not None:
            try:
                self.root.after_cancel(self._auto_job)
            except tk.TclError:
                pass
            self._auto_job = None

    # ------------------------------------------------------------------
    # 参数变化回调（由 SidePanel 触发）
    # ------------------------------------------------------------------
    def on_k_change(self, k: int):
        self.k = int(k)
        self.on_reset()                     # K 变了必须重新初始化质心

    def on_n_change(self, n: int):
        self.n = int(n)
        self.on_reset()                     # N 变了重新生成点集

    def on_speed_change(self, _speed: int):
        pass                                # 速度即时生效（下一帧 tick 读取）

    # ------------------------------------------------------------------
    # 统一刷新：快照 → 坐标 ×8 → 画布 + 侧边栏
    # ------------------------------------------------------------------
    def _refresh(self):
        frame = self.frames[self.idx]

        # ---- 坐标 ×8 映射：算法 [0,1] → 界面 [0,8] ----
        ui_points = [(x * UI_SCALE, y * UI_SCALE) for (x, y, _c) in frame.points]
        labels = [c for (_x, _y, c) in frame.points]
        # turn=0 时尚未分配，labels 全为 -1，画布会画成中性灰
        if frame.turn == 0:
            self.canvas.draw_points(ui_points, None)
        else:
            self.canvas.draw_points(ui_points, labels)

        ui_centroids = [(x * UI_SCALE, y * UI_SCALE) for (x, y) in frame.centroids]
        self.canvas.draw_centroids(ui_centroids)

        ui_traj = [[(x * UI_SCALE, y * UI_SCALE) for (x, y) in traj]
                   for traj in frame.trajectories]
        self.canvas.draw_trajectory(ui_traj)

        # ---- 侧边栏状态区（dict 快照，兼容 read_field） ----
        self.side.update_state({
            "turn": frame.turn,
            "max_turn": MAX_ITER,
            "sse": None if frame.turn == 0 else frame.sse_val,
            "sse_delta": None if frame.turn == 0 else frame.sse_delta,
            "counts": list(frame.counts),
            "converged": frame.converged,
            "phase": frame.phase,
            "k": frame.k,
        })

        # ---- 控制栏按钮可用性与状态文字 ----
        self.bar.set_prev_enabled(self.idx > 0)
        if frame.converged:
            self.bar.set_state("● 已收敛" if frame.turn < MAX_ITER
                               else "● 达到最大迭代次数", TREND_DOWN)
        elif self.bar.playing:
            self.bar.set_state("● 自动播放中", ACCENT)
        elif frame.turn == 0:
            self.bar.set_state("● 就绪", TEXT_WEAK)
        else:
            self.bar.set_state("● 已暂停", TEXT_SUB)


def main():
    root = tk.Tk()
    root.title("K-Means 聚类迭代过程可视化演示")
    root.configure(bg=BG_APP)
    root.geometry("1120x700")
    root.minsize(1000, 640)
    Controller(root)
    root.mainloop()


if __name__ == "__main__":
    main()
