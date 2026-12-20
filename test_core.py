"""算法 B（质心更新、SSE、收敛判定）的单元测试。

对应 core.py 后半部分：update_centroids / sse / has_converged。
运行方式：python -m unittest test_core.py -v
"""

import math
import random
import unittest

from core import (
    MAX_ITER,
    TOLERANCE,
    Centroid,
    Point,
    assign_clusters,
    generate_points,
    has_converged,
    init_centroids,
    sse,
    update_centroids,
)


class TestUpdateCentroids(unittest.TestCase):
    """步骤 2：质心移动到本簇样本均值位置。"""

    def test_updates_to_cluster_mean_and_records_history(self):
        points = [
            Point(0.0, 0.0, 0),
            Point(2.0, 2.0, 0),
            Point(8.0, 6.0, 1),
        ]
        centroids = [
            Centroid(1.0, 1.0, history=[(1.0, 1.0)]),
            Centroid(7.0, 7.0, history=[(7.0, 7.0)]),
        ]

        shifts = update_centroids(points, centroids)

        self.assertEqual((centroids[0].x, centroids[0].y), (1.0, 1.0))
        self.assertEqual((centroids[1].x, centroids[1].y), (8.0, 6.0))
        self.assertAlmostEqual(shifts[0], 0.0)
        self.assertAlmostEqual(shifts[1], math.hypot(1.0, -1.0))
        self.assertEqual(centroids[0].history, [(1.0, 1.0), (1.0, 1.0)])
        self.assertEqual(centroids[1].history, [(7.0, 7.0), (8.0, 6.0)])

    def test_empty_cluster_keeps_centroid_and_does_not_record(self):
        points = [Point(0.0, 0.0, 0), Point(2.0, 2.0, 0)]
        centroids = [
            Centroid(1.0, 1.0, history=[(1.0, 1.0)]),
            Centroid(9.0, 9.0, history=[(9.0, 9.0)]),
        ]

        shifts = update_centroids(points, centroids)

        self.assertEqual(shifts[1], 0.0)
        self.assertEqual((centroids[1].x, centroids[1].y), (9.0, 9.0))
        self.assertEqual(centroids[1].history, [(9.0, 9.0)])

    def test_rejects_empty_centroids(self):
        with self.assertRaises(ValueError):
            update_centroids([Point(0.0, 0.0, 0)], [])

    def test_rejects_unassigned_point(self):
        with self.assertRaises(ValueError):
            update_centroids([Point(0.0, 0.0, -1)], [Centroid(0.0, 0.0)])

    def test_rejects_out_of_range_cluster(self):
        centroids = [Centroid(0.0, 0.0), Centroid(1.0, 1.0)]
        with self.assertRaises(ValueError):
            update_centroids([Point(0.0, 0.0, 2)], centroids)


class TestSse(unittest.TestCase):
    """步骤 3 辅助：SSE = 各点到所属质心距离的平方和。"""

    def test_computes_sum_of_squared_distances(self):
        points = [
            Point(0.0, 0.0, 0),
            Point(2.0, 0.0, 0),
            Point(10.0, 10.0, 1),
        ]
        centroids = [Centroid(1.0, 0.0), Centroid(9.0, 9.0)]

        # 1 + 1 + 2 = 4
        self.assertAlmostEqual(sse(points, centroids), 4.0)

    def test_empty_points_gives_zero(self):
        self.assertAlmostEqual(sse([], [Centroid(0.0, 0.0)]), 0.0)

    def test_rejects_unassigned_point(self):
        with self.assertRaises(ValueError):
            sse([Point(0.0, 0.0, -1)], [Centroid(0.0, 0.0)])


class TestHasConverged(unittest.TestCase):
    """步骤 3：位移小于阈值或达到最大轮次即停止。"""

    def test_small_shifts_converge(self):
        self.assertTrue(has_converged([0.0, 0.0], 1))
        self.assertTrue(has_converged([TOLERANCE * 0.5], 1))

    def test_large_shift_does_not_converge(self):
        self.assertFalse(has_converged([TOLERANCE], 1))
        self.assertFalse(has_converged([0.0, 2 * TOLERANCE], 1))

    def test_max_iter_forces_stop(self):
        self.assertTrue(has_converged([1.0], MAX_ITER))
        self.assertTrue(has_converged([1.0], 3, max_iter=3))

    def test_empty_shifts_converge(self):
        self.assertTrue(has_converged([], 1))

    def test_custom_tolerance(self):
        self.assertFalse(has_converged([0.001], 1))
        self.assertTrue(has_converged([0.001], 1, tolerance=1e-2))


class TestPipeline(unittest.TestCase):
    """与算法 A 串联后的整体行为。"""

    def test_sse_is_non_increasing(self):
        rng = random.Random(2024)
        points = generate_points(30, rng)
        centroids = init_centroids(3, rng)

        previous = None
        for turn in range(1, 6):
            assign_clusters(points, centroids)
            shifts = update_centroids(points, centroids)
            current = sse(points, centroids)

            if previous is not None:
                self.assertLessEqual(current, previous + 1e-9)
            previous = current

            if has_converged(shifts, turn):
                break


if __name__ == "__main__":
    unittest.main()
