# -*- coding: utf-8 -*-
"""
core.py —— K-Means 核心算法模块（纯 Python 实现，无第三方依赖）

职责（按分工表）：
  · 算法工程师 A：数据结构、欧氏距离、点归簇逻辑（assignment）
  · 算法工程师 B：质心更新、SSE 计算、收敛判定（update / converged）

关键接口：
  Snapshot  —— 不可变状态快照（点坐标、簇归属、质心位置、轮次、SSE）
  generate_data(n)            —— 随机生成 N 个二维散点
  init_centroids(points, k)    —— 随机放置 K 个初始质心
  assign_points(points, centroids) —— 步骤1：按最近质心分配簇
  update_centroids(points, labels, centroids) —— 步骤2：质心移至簇均值
  compute_sse(points, labels, centroids)     —— SSE（误差平方和）
  step(state)                  —— 推进一步（分配→更新→判定），返回新 state
"""

import math
import random
from dataclasses import dataclass, field
from typing import List, Tuple

# ---------- 常量（与需求文档 2.2 节一致） ----------
DEFAULT_EPS = 1e-4        # 收敛阈值：所有质心移动距离小于该值即收敛
MAX_ITER = 20             # 最大迭代次数
CANVAS_RANGE = (0.0, 100.0)  # 散点坐标生成范围


# ---------- 数据结构 ----------
@dataclass(frozen=True)
class Snapshot:
    """不可变状态快照：模块间通过它传递数据，天然支持“上一步”回放。

    字段说明：
      points    : 所有散点的坐标列表 [(x, y), ...]
      labels    : 每个点当前所属簇编号（-1 表示未分配，初始化时为灰色）
      centroids : 当前质心坐标列表 [(x, y), ...]
      round_no  : 当前迭代轮次（0 表示刚初始化，尚未做过分配）
      sse       : 当前状态下的误差平方和
      step_phase: 当前所处的演示阶段：'init' / 'assign' / 'update' / 'done'
      trajectories: 每个质心的历史轨迹 [[(x,y),...], ...]，用于绘制虚线轨迹
    """
    points: Tuple[Tuple[float, float], ...]
    labels: Tuple[int, ...]
    centroids: Tuple[Tuple[float, float], ...]
    round_no: int = 0
    sse: float = 0.0
    step_phase: str = 'init'
    trajectories: Tuple[Tuple[Tuple[float, float], ...], ...] = field(default_factory=tuple)


# ---------- 数据生成（F1） ----------
def generate_data(n: int) -> List[Tuple[float, float]]:
    """随机生成 N 个二维散点（默认范围 0~100）。"""
    lo, hi = CANVAS_RANGE
    return [(random.uniform(lo, hi), random.uniform(lo, hi)) for _ in range(n)]


def init_centroids(points: List[Tuple[float, float]], k: int) -> List[Tuple[float, float]]:
    """F2：从现有散点中随机抽取 K 个作为初始质心，避免质心落在空白处。"""
    if not points:
        lo, hi = CANVAS_RANGE
        return [(random.uniform(lo, hi), random.uniform(lo, hi)) for _ in range(k)]
    chosen = random.sample(points, min(k, len(points)))
    # 若点比 K 少，补几个随机点，保证质心数恒为 K
    while len(chosen) < k:
        lo, hi = CANVAS_RANGE
        chosen.append((random.uniform(lo, hi), random.uniform(lo, hi)))
    return chosen


def make_initial_state(points: List[Tuple[float, float]],
                       centroids: List[Tuple[float, float]]) -> Snapshot:
    """步骤0（初始化）：所有点标签为 -1（灰色），轨迹从初始质心开始。"""
    k = len(centroids)
    return Snapshot(
        points=tuple(points),
        labels=tuple(-1 for _ in points),
        centroids=tuple(centroids),
        round_no=0,
        sse=0.0,
        step_phase='init',
        trajectories=tuple([tuple([c])] for c in centroids),
    )


# ---------- 步骤1：分配（算法 A 主责） ----------
def _euclid(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    """欧氏距离 sqrt((x1-x2)^2 + (y1-y2)^2)。"""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def assign_points(points: List[Tuple[float, float]],
                  centroids: List[Tuple[float, float]]) -> List[int]:
    """计算每个点到各质心的欧氏距离，归入最近质心所在簇。

    距离并列时：取簇编号最小者（确定性行为，便于手算验证）。
    """
    labels = []
    for p in points:
        best_idx, best_d = 0, float('inf')
        for i, c in enumerate(centroids):
            d = _euclid(p, c)
            if d < best_d:   # 严格小于 → 并列时保留小下标
                best_d, best_idx = d, i
        labels.append(best_idx)
    return labels


# ---------- 步骤2：更新（算法 B 主责） ----------
def update_centroids(points: List[Tuple[float, float]],
                     labels: List[int],
                     centroids: List[Tuple[float, float]]
                     ) -> Tuple[List[Tuple[float, float]], List[float]]:
    """每个质心移动到本簇所有点坐标的均值位置。

    若某簇本轮无点：质心原地不动（返回移动距离 0）。
    返回 (新质心列表, 各质心移动距离列表)。
    """
    k = len(centroids)
    sums_x = [0.0] * k
    sums_y = [0.0] * k
    counts = [0] * k
    for (px, py), lab in zip(points, labels):
        if lab < 0:
            continue
        sums_x[lab] += px
        sums_y[lab] += py
        counts[lab] += 1

    new_centroids = []
    moves = []
    for i in range(k):
        if counts[i] > 0:
            nc = (sums_x[i] / counts[i], sums_y[i] / counts[i])
        else:
            nc = centroids[i]          # 空簇：原地不动
        moves.append(_euclid(nc, centroids[i]))
        new_centroids.append(nc)
    return new_centroids, moves


def compute_sse(points: List[Tuple[float, float]],
                labels: List[int],
                centroids: List[Tuple[float, float]]) -> float:
    """SSE = 所有点到其所属质心距离的平方和（未分配点不计入）。"""
    total = 0.0
    for p, lab in zip(points, labels):
        if lab < 0:
            continue
        d = _euclid(p, centroids[lab])
        total += d * d
    return total


# ---------- 步骤3：判定 ----------
def is_converged(moves: List[float], round_no: int,
                 eps: float = DEFAULT_EPS, max_iter: int = MAX_ITER) -> bool:
    """收敛判定：所有质心移动距离 < eps，或轮次达到 max_iter。"""
    if round_no >= max_iter:
        return True
    return all(m < eps for m in moves)


# ---------- 单步推进（集成层调用的核心接口） ----------
def step(state: Snapshot,
         eps: float = DEFAULT_EPS,
         max_iter: int = MAX_ITER) -> Snapshot:
    """从当前快照推进一步，返回新的不可变快照。

    演示流程（对应需求 2.2 节）：
      init  → 分配（assign）→ 更新（update）→ 判定 → 下一轮分配 …
    """
    points = list(state.points)
    prev_centroids = list(state.centroids)

    # 步骤1：分配
    labels = assign_points(points, prev_centroids)

    # 步骤2：更新质心
    new_centroids, moves = update_centroids(points, labels, prev_centroids)
    new_round = state.round_no + 1

    # 步骤3：判定
    converged = is_converged(moves, new_round, eps, max_iter)
    phase = 'done' if converged else 'update'

    # 更新轨迹
    old_traj = [list(t) for t in state.trajectories]
    new_traj = []
    for i, c in enumerate(new_centroids):
        seq = old_traj[i] if i < len(old_traj) else []
        seq = seq + [c]
        new_traj.append(tuple(seq))

    return Snapshot(
        points=tuple(points),
        labels=tuple(labels),
        centroids=tuple(new_centroids),
        round_no=new_round,
        sse=compute_sse(points, labels, new_centroids),
        step_phase=phase,
        trajectories=tuple(new_traj),
    )
