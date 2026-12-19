import random

K = 3
MAX_ITER = 20
EPS = 1e-6

random.seed(42)
points = [[random.uniform(0, 10), random.uniform(0, 10)] for _ in range(20)]
centers = [[random.uniform(0, 10), random.uniform(0, 10)] for _ in range(K)]


def dist_sq(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def assign_labels(points, centers):
    labels = []
    for p in points:
        distances = [dist_sq(p, c) for c in centers]
        labels.append(distances.index(min(distances)))
    return labels


def update_centers(points, labels, centers, k, eps=1e-6):
    new_centers = []
    sse = 0.0

    for j in range(k):
        cluster = [points[i] for i in range(len(points)) if labels[i] == j]

        if not cluster:
            new_centers.append(centers[j])
            continue

        avg_x = sum(p[0] for p in cluster) / len(cluster)
        avg_y = sum(p[1] for p in cluster) / len(cluster)
        new_centers.append([avg_x, avg_y])

        for p in cluster:
            sse += (p[0] - avg_x) ** 2 + (p[1] - avg_y) ** 2

    changed = any(
        abs(new_centers[j][0] - centers[j][0]) > eps
        or abs(new_centers[j][1] - centers[j][1]) > eps
        for j in range(k)
    )

    print(f"当前 SSE = {sse:.4f}")
    return new_centers, sse, changed


for step in range(MAX_ITER):
    labels = assign_labels(points, centers)
    centers, sse, changed = update_centers(points, labels, centers, K)

    if not changed:
        print("质心已收敛，停止迭代。")
        break

print("最终质心：", centers)