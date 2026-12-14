import numpy as np

def update_centroids(clusters, points):
    new_centers = []
    for idx_list in clusters:
        cluster_points = points[idx_list]
        center = np.mean(cluster_points, axis=0)
        new_centers.append(center)
    return np.array(new_centers)


def calculate_sse(clusters, points, centroids):
    sse = 0.0
    for k, idx_list in enumerate(clusters):
        center = centroids[k]
        for i in idx_list:
            dist_sq = np.sum((points[i] - center) ** 2)
            sse += dist_sq
    return sse


def check_convergence(old_centers, new_centers, iter_count, max_iter=20, tol=1e-4):
    if iter_count >= max_iter:
        return True
    shift = np.max(np.sqrt(np.sum((new_centers - old_centers) ** 2, axis=1)))
    if shift < tol:
        return True
    return False
