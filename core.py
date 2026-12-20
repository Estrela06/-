"""K-Means 可视化教学演示 —— 核心计算模块（完整版：算法 A 前半 + 算法 B 后半）

前半（算法工程师 A，feature/core-assign）：数据结构、欧氏距离、点归簇、数据生成
后半（算法工程师 B，feature/core-update）：质心更新、SSE 计算、收敛判定

集成说明
    本文件前半部分完全保留算法 A 的实现，未作任何修改；
    后半部分由集成层按组长接口约定补入 update_centroids / sse / has_converged /
    MAX_ITER，供 main.py 直接 import。
    算法 B 原先的独立脚本 kmeans.py 使用 list + [0,10] 坐标且 import 即执行，
    无法被集成层调用，故按本文件统一的 Point/Centroid + [0,1] 约定重写。

坐标系约定（算法层 ↔ 界面层的职责划分）
    算法层内部一律使用归一化二维平面，x、y 均取值 [0, 1]；
    界面层（ScatterCanvas）数据坐标固定为 [0, 8] × [0, 8]；
    由集成层在传值前统一乘 8 映射（ui = algo * 8），本模块不做任何缩放。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

# 未分配归属的簇编号，界面层据此把点画成灰色
UNASSIGNED = -1

# 收敛判定参数（组长文档：阈值默认 1e-4，最多迭代 20 次）
MAX_ITER = 20
CONVERGE_EPS = 1e-4
TOLERANCE = CONVERGE_EPS  # 兼容算法B测试（别名，值与 CONVERGE_EPS 相同）


# ===========================================================================
# 前半部分 —— 算法工程师 A（原样保留，勿改）
# ===========================================================================

@dataclass
class Point:
    """一个待聚类的样本点。"""

    x: float
    y: float
    cluster: int = UNASSIGNED  # 归属簇编号，-1 表示尚未分配（灰色）

    def as_tuple(self) -> tuple[float, float]:
        return self.x, self.y


@dataclass
class Centroid:
    """一个簇的质心。"""

    x: float
    y: float
    history: list[tuple[float, float]] = field(default_factory=list)  # 历史位置，用于画轨迹

    def record(self) -> None:
        """记录当前位置，供界面层绘制质心移动轨迹（虚线）。"""
        self.history.append((self.x, self.y))


def euclidean(p: Point | Centroid, q: Point | Centroid) -> float:
    """两点之间的欧氏距离：sqrt((x1-x2)^2 + (y1-y2)^2)。"""
    return math.hypot(p.x - q.x, p.y - q.y)


def nearest_centroid(p: Point, centroids: list[Centroid]) -> int:
    """返回距离 p 最近的质心下标。

    距离并列（例如点正好落在两质心的垂直平分线上）时，取下标较小者，
    保证每次运行结果一致、可复现。
    """
    if not centroids:
        raise ValueError("质心列表为空，无法分配")

    best_index = 0
    best_distance = euclidean(p, centroids[0])
    for index in range(1, len(centroids)):
        distance = euclidean(p, centroids[index])
        if distance < best_distance:  # 严格小于 → 并列时保留先出现的较小下标
            best_index = index
            best_distance = distance
    return best_index


def assign_clusters(points: list[Point], centroids: list[Centroid]) -> list[int]:
    """步骤 1（分配）：把每个点归到最近的质心。

    逐个计算点到各质心的欧氏距离，距离最小者即归属簇；
    归属结果同时写回 point.cluster，并作为列表返回（与 points 等长、按下标对应）。
    某个簇可能一个点都没分到（空簇），这是正常情况，交给步骤 2 的更新逻辑处理。
    """
    if not centroids:
        raise ValueError("质心列表为空，无法分配")

    labels: list[int] = []
    for p in points:
        cluster = nearest_centroid(p, centroids)
        p.cluster = cluster
        labels.append(cluster)
    return labels


def generate_points(n: int, rng: random.Random | None = None) -> list[Point]:
    """F1 数据生成：在 [0, 1] x [0, 1] 内随机生成 n 个散点。

    传入同一个 rng（random.Random 实例即可复现同一批数据），
    不传则每次随机。
    """
    if n < 0:
        raise ValueError("点的数量不能为负数")

    if rng is None:
        rng = random.Random()
    return [Point(rng.random(), rng.random()) for _ in range(n)]


def init_centroids(k: int, rng: random.Random | None = None) -> list[Centroid]:
    """F2 质心初始化：在 [0, 1] x [0, 1] 内随机放置 k 个初始质心。"""
    if k < 1:
        raise ValueError("质心数量 K 至少为 1")

    if rng is None:
        rng = random.Random()

    centroids: list[Centroid] = []
    for _ in range(k):
        x, y = rng.random(), rng.random()
        centroids.append(Centroid(x, y, history=[(x, y)]))  # 轨迹从初始位置开始记录
    return centroids


# ===========================================================================
# 后半部分 —— 算法工程师 B（按小组接口约定重写，供 main.py 调用）
# ===========================================================================

def update_centroids(points: list[Point], centroids: list[Centroid]) -> list[float]:
    """步骤 2（更新质心）：每个质心移到本簇所有点的坐标均值位置。

    - 空簇（没有任何点归属）时质心保持不动，移动量记为 0，避免除零。
    - 更新后调用 Centroid.record() 记录新位置，供界面层画移动轨迹。
    - 返回 shifts：每个质心本轮的移动距离（欧氏距离），供收敛判定使用。

    主程序调用：shifts = update_centroids(points, centroids)
    """
    k = len(centroids)
    if k == 0:
        raise ValueError("质心列表为空，无法更新")

    # 边界校验：出现未分配点(-1)或越界簇号时直接报错（算法B的约定）
    for p in points:
        if p.cluster < 0 or p.cluster >= k:
            raise ValueError(f"点的簇编号 {p.cluster} 越界（质心数={k}）")

    sums = [[0.0, 0.0] for _ in range(k)]
    counts = [0] * k
    for p in points:
        sums[p.cluster][0] += p.x
        sums[p.cluster][1] += p.y
        counts[p.cluster] += 1

    shifts: list[float] = []
    for j, c in enumerate(centroids):
        if counts[j] == 0:
            # 空簇：质心保持不动且不记历史（组长文档要求状态栏黄色警告，由界面层显示）
            shifts.append(0.0)
            continue
        new_x = sums[j][0] / counts[j]
        new_y = sums[j][1] / counts[j]
        shifts.append(math.hypot(new_x - c.x, new_y - c.y))
        c.x, c.y = new_x, new_y
        c.record()  # 记录本轮结束后的位置（轨迹 = 初始位置 + 每轮位置）
    return shifts


def sse(points: list[Point], centroids: list[Centroid]) -> float:
    """步骤 3 辅助：计算当前簇内平方误差和（Sum of Squared Errors）。

    SSE = Σ 每个点到其所属质心的欧氏距离平方。未分配点（cluster = -1）不计入。
    主程序调用：cur_sse = sse(points, centroids)
    """
    total = 0.0
    k = len(centroids)
    for p in points:
        if p.cluster < 0 or p.cluster >= k:
            raise ValueError(f"点的簇编号 {p.cluster} 越界（质心数={k}）")
        c = centroids[p.cluster]
        total += (p.x - c.x) ** 2 + (p.y - c.y) ** 2
    return total


def has_converged(shifts: list[float], round_no: int,
                  tolerance: float = TOLERANCE, max_iter: int = MAX_ITER) -> bool:
    """步骤 3（收敛判定）：满足任一条件即收敛。

    1) 所有质心本轮移动距离都小于 tolerance（默认 1e-4）；
    2) 已达到 max_iter（默认 20）——强制停止，防止震荡不收敛。

    主程序调用：converged = has_converged(shifts, round_no)
    tolerance / max_iter 为可选参数，兼容算法B单元测试；默认值与主程序一致。
    """
    if round_no >= max_iter:
        return True
    return all(shift < tolerance for shift in shifts)

if __name__ == "__main__":
    # 自检：跑一个完整的小例子，验证四段流水线可串起来
    demo_rng = random.Random(2024)
    pts = generate_points(30, demo_rng)
    cents = init_centroids(3, demo_rng)
    for turn in range(1, MAX_ITER + 1):
        assign_clusters(pts, cents)
        sh = update_centroids(pts, cents)
        print(f"轮 {turn:2d}: SSE = {sse(pts, cents):.6f}")
        if has_converged(sh, turn):
            print("已收敛" if turn < MAX_ITER else "达到最大迭代次数")
            break
