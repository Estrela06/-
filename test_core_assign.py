"""core.py 前半部分（数据结构 / 欧氏距离 / 分配）的单元测试

角色：算法工程师 A（交付物：分配函数 + 测试）
运行方式：在本目录下执行 python -m unittest -v test_core_assign

注意：算法工程师 B 的测试写在 test_core.py 里（覆盖更新与收敛判定），
本文件只测分配相关逻辑，两边互不覆盖，合并时不会冲突。
"""

import math
import random
import unittest

from core import (
    UNASSIGNED,
    Centroid,
    Point,
    assign_clusters,
    euclidean,
    generate_points,
    init_centroids,
    nearest_centroid,
)


class TestEuclidean(unittest.TestCase):
    """欧氏距离"""

    def test_three_four_five(self):
        """3-4-5 直角三角形的斜边应为 5。"""
        self.assertAlmostEqual(euclidean(Point(0.0, 0.0), Centroid(3.0, 4.0)), 5.0)

    def test_zero_for_same_point(self):
        """重合的两点距离为 0。"""
        self.assertEqual(euclidean(Point(0.3, 0.7), Centroid(0.3, 0.7)), 0.0)

    def test_symmetric(self):
        """距离与参数顺序无关。"""
        a, b = Point(0.1, 0.2), Centroid(0.6, 0.9)
        self.assertAlmostEqual(euclidean(a, b), euclidean(b, a))

    def test_diagonal_of_unit_square(self):
        """单位正方形对角线长度为 sqrt(2)，用于校验归一化坐标范围。"""
        self.assertAlmostEqual(euclidean(Point(0.0, 0.0), Centroid(1.0, 1.0)), math.sqrt(2))


class TestNearestCentroid(unittest.TestCase):
    """最近质心下标"""

    def test_picks_closest(self):
        centroids = [Centroid(0.1, 0.1), Centroid(0.9, 0.9)]
        self.assertEqual(nearest_centroid(Point(0.2, 0.15), centroids), 0)
        self.assertEqual(nearest_centroid(Point(0.8, 0.7), centroids), 1)

    def test_point_on_centroid(self):
        """点与某个质心重合时，距离为 0，必然归到它。"""
        centroids = [Centroid(0.2, 0.2), Centroid(0.8, 0.8)]
        self.assertEqual(nearest_centroid(Point(0.8, 0.8), centroids), 1)

    def test_tie_goes_to_smaller_index(self):
        """点落在两质心垂直平分线上（距离并列）时，取下标较小者。"""
        centroids = [Centroid(0.25, 0.5), Centroid(0.75, 0.5)]
        self.assertEqual(nearest_centroid(Point(0.5, 0.5), centroids), 0)

    def test_single_centroid(self):
        """只有一个质心时，任何点都归它。"""
        self.assertEqual(nearest_centroid(Point(0.9, 0.1), [Centroid(0.5, 0.5)]), 0)

    def test_empty_centroids_raises(self):
        """质心列表为空属于调用方错误，必须显式报错而不是返回 -1。"""
        with self.assertRaises(ValueError):
            nearest_centroid(Point(0.5, 0.5), [])


class TestAssignClusters(unittest.TestCase):
    """步骤 1：点归簇"""

    def test_two_separated_groups(self):
        """左右两组点分别归到左右质心。"""
        points = [Point(0.1, 0.1), Point(0.2, 0.2), Point(0.8, 0.8), Point(0.9, 0.9)]
        centroids = [Centroid(0.1, 0.1), Centroid(0.9, 0.9)]
        self.assertEqual(assign_clusters(points, centroids), [0, 0, 1, 1])

    def test_writes_label_back_to_point(self):
        """归属结果要写回 point.cluster，界面层靠它决定点的颜色。"""
        points = [Point(0.15, 0.1), Point(0.85, 0.9)]
        centroids = [Centroid(0.1, 0.1), Centroid(0.9, 0.9)]
        labels = assign_clusters(points, centroids)
        self.assertEqual([p.cluster for p in points], labels)

    def test_unassigned_before_running(self):
        """分配之前所有点应为未分配状态（灰色）。"""
        self.assertEqual(Point(0.5, 0.5).cluster, UNASSIGNED)

    def test_labels_length_matches_points(self):
        """返回的标签列表与点列表按下标一一对应。"""
        points = generate_points(25, random.Random(1))
        centroids = init_centroids(3, random.Random(2))
        self.assertEqual(len(assign_clusters(points, centroids)), len(points))

    def test_every_point_gets_nearest(self):
        """对每个点，被分到的簇确实是距离最小的那个。"""
        points = generate_points(40, random.Random(7))
        centroids = init_centroids(4, random.Random(8))
        labels = assign_clusters(points, centroids)
        for p, label in zip(points, labels):
            distances = [euclidean(p, c) for c in centroids]
            self.assertAlmostEqual(distances[label], min(distances))

    def test_empty_cluster_is_allowed(self):
        """三个质心里有一个离所有点都很远，允许它是空簇，不影响其余点的分配。"""
        points = [Point(0.05, 0.05), Point(0.95, 0.05)]
        centroids = [Centroid(0.05, 0.05), Centroid(0.95, 0.05), Centroid(0.5, 0.95)]
        labels = assign_clusters(points, centroids)
        self.assertEqual(labels, [0, 1])
        self.assertNotIn(2, labels)

    def test_empty_points_returns_empty(self):
        """没有点时返回空列表。"""
        self.assertEqual(assign_clusters([], [Centroid(0.5, 0.5)]), [])

    def test_empty_centroids_raises(self):
        with self.assertRaises(ValueError):
            assign_clusters([Point(0.5, 0.5)], [])

    def test_idempotent_on_same_centroids(self):
        """质心不动时重复分配，结果不变（对应「下一步」重复点击）。"""
        points = generate_points(20, random.Random(3))
        centroids = init_centroids(2, random.Random(4))
        first = assign_clusters(points, centroids)
        second = assign_clusters(points, centroids)
        self.assertEqual(first, second)


class TestGeneratePoints(unittest.TestCase):
    """F1 数据生成"""

    def test_count(self):
        self.assertEqual(len(generate_points(30)), 30)

    def test_zero_points(self):
        self.assertEqual(generate_points(0), [])

    def test_coordinates_in_unit_square(self):
        """算法层坐标必须落在 [0, 1]；传给界面前由集成层乘以 8 映射到 [0, 8]。"""
        for p in generate_points(200, random.Random(11)):
            self.assertGreaterEqual(p.x, 0.0)
            self.assertLessEqual(p.x, 1.0)
            self.assertGreaterEqual(p.y, 0.0)
            self.assertLessEqual(p.y, 1.0)

    def test_same_seed_same_points(self):
        """同一随机种子生成同一批点，便于复现和录屏。"""
        a = generate_points(10, random.Random(42))
        b = generate_points(10, random.Random(42))
        self.assertEqual([p.as_tuple() for p in a], [p.as_tuple() for p in b])

    def test_new_points_are_unassigned(self):
        self.assertTrue(all(p.cluster == UNASSIGNED for p in generate_points(10)))

    def test_negative_count_raises(self):
        with self.assertRaises(ValueError):
            generate_points(-1)


class TestInitCentroids(unittest.TestCase):
    """F2 质心初始化"""

    def test_count(self):
        self.assertEqual(len(init_centroids(4)), 4)

    def test_coordinates_in_unit_square(self):
        """质心坐标同样落在 [0, 1]；界面 [0, 8] 由集成层乘以 8 映射得到。"""
        for c in init_centroids(5, random.Random(5)):
            self.assertTrue(0.0 <= c.x <= 1.0)
            self.assertTrue(0.0 <= c.y <= 1.0)

    def test_history_starts_with_initial_position(self):
        """轨迹列表的起点是质心的初始位置，界面层据此画虚线。"""
        c = init_centroids(1, random.Random(6))[0]
        self.assertEqual(c.history, [(c.x, c.y)])

    def test_record_appends_position(self):
        c = Centroid(0.1, 0.1, history=[(0.1, 0.1)])
        c.x, c.y = 0.4, 0.6
        c.record()
        self.assertEqual(c.history[-1], (0.4, 0.6))
        self.assertEqual(len(c.history), 2)

    def test_invalid_k_raises(self):
        with self.assertRaises(ValueError):
            init_centroids(0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
