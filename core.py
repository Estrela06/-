"""K-Means 可视化演示 —— core.py 后半：质心更新、SSE 与收敛判定

角色：算法工程师 B
分支：feature/core-update
交付物：更新函数 + 单元测试（test_core.py）
文档：第 2.2 节 步骤 2、步骤 3，第 3 章非功能需求

—— 与算法 A 的拼接方式 ——
本文件只放算法 B 负责的三个函数。Point / Centroid 等数据结构（含 UNASSIGNED = -1）
由算法 A 的前半部分提供，两半在 core.py 里上下拼接使用：

    上半（算法 A）：Point、Centroid、euclidean、nearest_centroid、
                    assign_clusters、generate_points、init_centroids
    下半（算法 B）：update_centroids、sse、has_converged  ← 本文件内容

—— 依赖约定（鸭子类型，故意不 import 算法 A 的类）——
为了不在自己分支里复制一份数据结构、造成两份定义日后不一致，本文件不依赖
任何具体类，只假定传入对象具备下列成员（算法 A 的 dataclass 天然满足）：

    point    ：.x、.y、.cluster
    centroid ：.x、.y、.history，以及 .record()

因此合并后无需为本文件的任何一行做适配。
"""

from __future__ import annotations

import math

# 最大迭代次数：防止样本分布特殊时质心来回震荡、演示永远跑不完
MAX_ITER: int = 20

# 质心位移收敛阈值：坐标空间是算法 A 约定的 [0, 1]，1e-4 相当于 0.1‰ 的移动
TOLERANCE: float = 1e-4


def _require_assignments(points: list, centroids: list) -> None:
    """步骤 2、步骤 3 的共同前置检查：质心非空，且每个点都已经分到合法的簇。

    更新与 SSE 都建立在「簇归属已知」之上，点还是灰色（cluster = -1，
    即算法 A 的 UNASSIGNED）时算出来的均值或 SSE 没有意义，
    因此显式报错，而不是悄悄返回 0。
    """
    if not centroids:
        raise ValueError("质心列表为空，无法更新或统计")

    k = len(centroids)
    for p in points:
        if p.cluster < 0:  # 负数即未分配
            raise ValueError("存在尚未分配归属的点，请先调用 assign_clusters")
        if p.cluster >= k:
            raise ValueError(f"点的簇编号 {p.cluster} 超出质心数量 {k}")


def update_centroids(points: list, centroids: list) -> list:
    """步骤 2（更新）：每个质心移动到本簇所有点坐标的均值位置。

    对每个簇，把簇内所有点的横坐标相加后除以点数得到新横坐标，纵坐标同理；
    更新后把新位置写入 centroid.history，界面层据此刻画质心移动轨迹（F7）。

    返回每个质心的位移距离（与 centroids 按下标一一对应），
    供步骤 3 的 has_converged 判定本轮是否收敛。

    空簇（一个点都没分到）：保留原质心位置不动、位移记 0，且不在轨迹里追加
    重复点。这是「K 大于实际簇数」时的正常现象，不是错误。
    """
    _require_assignments(points, centroids)

    k = len(centroids)
    sum_x = [0.0] * k
    sum_y = [0.0] * k
    counts = [0] * k
    for p in points:  # 只遍历一遍样本，同时累加 x、y 与计数，复杂度 O(N + K)
        sum_x[p.cluster] += p.x
        sum_y[p.cluster] += p.y
        counts[p.cluster] += 1

    shifts: list = []
    for index, centroid in enumerate(centroids):
        if counts[index] == 0:  # 空簇：原地不动，轨迹不追加
            shifts.append(0.0)
            continue

        new_x = sum_x[index] / counts[index]
        new_y = sum_y[index] / counts[index]
        shifts.append(math.hypot(new_x - centroid.x, new_y - centroid.y))

        centroid.x, centroid.y = new_x, new_y
        centroid.record()
    return shifts


def sse(points: list, centroids: list) -> float:
    """F6 过程统计：SSE（误差平方和）= Σ 每个点到所属质心的欧氏距离的平方。

    在「更新之后」调用，衡量的是本轮分簇结果的紧凑程度：
    K-Means 的每一轮迭代都会让 SSE 单调不增，收敛时 SSE 不再变化，
    因此界面层可以把 SSE 的下降趋势当作「算法正在变好」的可视证据。
    """
    _require_assignments(points, centroids)

    total = 0.0
    for p in points:
        c = centroids[p.cluster]
        total += (p.x - c.x) ** 2 + (p.y - c.y) ** 2
    return total


def has_converged(
    shifts: list,
    turn: int,
    tolerance: float = TOLERANCE,
    max_iter: int = MAX_ITER,
) -> bool:
    """步骤 3（判定）：本轮结束后是否应当停止迭代。

    shifts：update_centroids 返回的各质心位移；
    turn：刚刚完成的是第几轮（从 1 开始计）。

    满足任一条即停止：
      1. 所有质心的位移都小于阈值 tolerance（默认 1e-4），即质心基本不再移动；
      2. 轮次 turn 已达到上限 max_iter（默认 20），即使未收敛也强制停止，
         避免点分布特殊时质心来回震荡、演示永远跑不完。
    """
    if turn >= max_iter:
        return True
    return max(shifts, default=0.0) < tolerance
