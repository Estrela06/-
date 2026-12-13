#include <stdio.h>
#include <stdlib.h>
#include <math.h>

#define N 20      // 点数量
#define K 3       // 分成3类
#define DIM 2
#define MAX_ITER 30
#define EPS 1e-6

typedef struct {
    double x, y;
} Point;

Point points[N];
Point centers[K];
int label[N];

// 距离平方
double dist_sq(Point a, Point b) {
    return (a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y);
}

// 分配类别
void assign_points() {
    for (int i = 0; i < N; i++) {
        int best_id = 0;
        double min_dist = dist_sq(points[i], centers[0]);
        for (int j = 1; j < K; j++) {
            double d = dist_sq(points[i], centers[j]);
            if (d < min_dist) {
                min_dist = d;
                best_id = j;
            }
        }
        label[i] = best_id;
    }
}

// 更新质心，返回是否变动
int update_centers() {
    Point new_center[K] = {0};
    int count[K] = {0};
    for (int i = 0; i < N; i++) {
        int c = label[i];
        new_center[c].x += points[i].x;
        new_center[c].y += points[i].y;
        count[c]++;
    }
    for (int j = 0; j < K; j++) {
        if (count[j] > 0) {
            new_center[j].x /= count[j];
            new_center[j].y /= count[j];
        }
    }
    int changed = 0;
    for (int j = 0; j < K; j++) {
        if (fabs(new_center[j].x - centers[j].x) > EPS || fabs(new_center[j].y - centers[j].y) > EPS) {
            changed = 1;
        }
        centers[j] = new_center[j];
    }
    return changed;
}

void print_step(int step) {
    printf("==== 第 %d 轮迭代 ====\n", step);
    printf("当前质心：");
    for (int j = 0; j < K; j++) {
        printf("(%.2f, %.2f) ", centers[j].x, centers[j].y);
    }
    printf("\n各点所属类别：");
    for (int i = 0; i < N; i++) {
        printf("%d ", label[i]);
    }
    printf("\n\n");
}

int main(void) {
    srand(666);
    // 随机生成点
    for (int i = 0; i < N; i++) {
        points[i].x = (rand() % 80) / 10.0;
        points[i].y = (rand() % 80) / 10.0;
    }
    // 随机选初始质心
    for (int j = 0; j < K; j++) {
        centers[j] = points[rand() % N];
    }

    int step = 0;
    while (step < MAX_ITER) {
        step++;
        assign_points();
        print_step(step);
        if (!update_centers()) {
            printf("✅ 收敛！质心不再移动，算法结束。\n");
            break;
        }
    }
    return 0;
}
