# -*- coding: utf-8 -*-
"""
test_core.py —— 用手算用例验证 core.py 的分配与更新逻辑（算法工程师 B 交付物）

运行：python test_core.py
"""

import math

from core import (assign_points, compute_sse, is_converged, make_initial_state,
                  step, update_centroids)


def approx(a, b, tol=1e-6):
    return abs(a - b) < tol


def test_assign_basic():
    """手算：A(0,0) B(10,0) 两簇质心，点按距离分配。"""
    points = [(0.0, 0.0), (1.0, 0.0), (9.0, 0.0), (10.0, 0.0)]
    centroids = [(0.0, 0.0), (10.0, 0.0)]
    labels = assign_points(points, centroids)
    assert labels == [0, 0, 1, 1], f'分配错误: {labels}'
    print('[通过] test_assign_basic')


def test_assign_tie_break():
    """并列距离时取簇编号最小者。"""
    points = [(5.0, 0.0)]                      # 到两质心等距
    centroids = [(0.0, 0.0), (10.0, 0.0)]
    labels = assign_points(points, centroids)
    assert labels == [0], f'并列距离应取簇0: {labels}'
    print('[通过] test_assign_tie_break')


def test_update_mean():
    """手算：簇0两点 (0,0)(2,0) → 质心应移到 (1,0)。"""
    points = [(0.0, 0.0), (2.0, 0.0), (10.0, 10.0)]
    labels = [0, 0, 1]
    centroids = [(0.0, 0.0), (10.0, 10.0)]
    new_c, moves = update_centroids(points, labels, centroids)
    assert approx(new_c[0][0], 1.0) and approx(new_c[0][1], 0.0), f'质心均值错误: {new_c}'
    assert approx(moves[0], math.hypot(1.0, 0.0))
    print('[通过] test_update_mean')


def test_empty_cluster():
    """空簇质心应原地不动。"""
    points = [(0.0, 0.0)]
    labels = [0]
    centroids = [(0.0, 0.0), (50.0, 50.0)]
    new_c, moves = update_centroids(points, labels, centroids)
    assert approx(new_c[1][0], 50.0) and approx(new_c[1][1], 50.0)
    assert approx(moves[1], 0.0)
    print('[通过] test_empty_cluster')


def test_sse():
    """手算 SSE：两点分别在两质心正上方距离1。"""
    points = [(0.0, 1.0), (10.0, 1.0)]
    labels = [0, 1]
    centroids = [(0.0, 0.0), (10.0, 0.0)]
    sse = compute_sse(points, labels, centroids)
    assert approx(sse, 2.0), f'SSE 错误: {sse}'
    print('[通过] test_sse')


def test_convergence():
    """移动距离全 < eps → 收敛；任一大则不收敛。"""
    assert is_converged([1e-5, 2e-5], round_no=1) is True
    assert is_converged([0.1], round_no=1) is False
    assert is_converged([9.9], round_no=20) is True   # 达到最大迭代次数
    print('[通过] test_convergence')


def test_full_step():
    """从初始快照走一次完整 step，检查快照结构不变。"""
    state = make_initial_state([(0.0, 0.0), (2.0, 0.0)], [(0.0, 0.0), (2.0, 0.0)])
    new_state = step(state)
    assert new_state.round_no == 1
    assert new_state.step_phase in ('update', 'done')
    assert len(new_state.trajectories) == 2
    # 旧快照不应被修改（不可变性）
    assert state.round_no == 0
    print('[通过] test_full_step')


if __name__ == '__main__':
    test_assign_basic()
    test_assign_tie_break()
    test_update_mean()
    test_empty_cluster()
    test_sse()
    test_convergence()
    test_full_step()
    print('\n全部单元测试通过 ✅')
