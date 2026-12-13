"""K-Means 可视化教学演示 —— 核心计算模块（前半）

角色：算法工程师 A
分支：feature/core-assign
文档：第 2.2 节 步骤 1（分配）

坐标系约定（算法层 ↔ 界面层的职责划分）
    本模块（算法层）内部一律使用归一化的二维平面，x、y 均取值 [0, 1]；
    距离、分配等计算都在这个 [0, 1] 空间里完成，与界面尺寸、像素无关。
    界面层（ScatterCanvas）的数据坐标范围固定为 [0, 8] × [0, 8]，保持不变；
    由集成层在把算法坐标传给界面之前，统一将算法坐标乘以 8 映射到 [0, 8]
    （即 ui_x = algo_x * 8，ui_y = algo_y * 8）。
    因此本模块只负责 [0, 1] 下的计算，不做任何缩放，也不依赖任何图形库，
    方便直接写单元测试。

本文件只实现「前半部分」：
    数据结构      Point、Centroid
    欧氏距离      euclidean
    点归簇逻辑    nearest_centroid、assign_clusters
    配套数据生成  generate_points、init_centroids

后半部分（质心更新、SSE 计算、收敛判定）由算法工程师 B 在同一个文件里继续追加，
无需修改本文件的任何内容。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

# 未分配归属的簇编号，界面层据此把点画成灰色
UNASSIGNED = -1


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


if __name__ == "__main__":
    # 简单自检：生成一批点、放两个质心、跑一次分配
    demo_rng = random.Random(2024)
    demo_points = generate_points(6, demo_rng)
    demo_centroids = init_centroids(2, demo_rng)

    print("质心：")
    for i, c in enumerate(demo_centroids):
        print(f"  C{i} = ({c.x:.3f}, {c.y:.3f})")

    print("\n点到各质心的距离与归属：")
    for p in demo_points:
        distances = [f"{euclidean(p, c):.3f}" for c in demo_centroids]
        nearest = nearest_centroid(p, demo_centroids)
        print(f"  P({p.x:.3f}, {p.y:.3f})  距离={distances}  → 簇 {nearest}")

    labels = assign_clusters(demo_points, demo_centroids)
    print(f"\n分配结果：{labels}")
