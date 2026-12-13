"""K-Means 聚类可视化模块（纯 Tkinter 实现）。

本模块只负责绘图与视觉呈现，不包含任何 K-Means 算法逻辑。
算法模块（如 kmeans.py）负责计算散点、簇标签、质心与轨迹，
再调用 ScatterCanvas 的公开方法完成可视化。

设计要点：
- 图元用 tag 分层管理（grid / axis / points / centroids / trajectory / cluster_k），
  各绘制方法只删除自己标签下的旧图元，避免整幅清屏造成闪烁；
- highlight_cluster 仅通过 itemconfig 修改既有图元样式，不重绘；
- 模块内部不调用 update()，动画由外部事件循环（after）驱动。
"""

import tkinter as tk
import tkinter.font as tkfont
from typing import List, Optional, Sequence, Tuple

# 单个数据点的类型别名
Point = Sequence[float]


class ScatterCanvas(tk.Canvas):
    """K-Means 演示用散点画布。

    画布 800×600，数据坐标范围 x∈[0,8]、y∈[0,8]，
    绘图区四周各留 50px 边距；数据 y 增大对应画布向上。
    """

    # ---------- 画布与坐标常量 ----------
    CANVAS_WIDTH: int = 800
    CANVAS_HEIGHT: int = 600
    MARGIN: int = 50
    X_MIN: float = 0.0
    X_MAX: float = 8.0
    Y_MIN: float = 0.0
    Y_MAX: float = 8.0

    # ---------- 视觉常量 ----------
    POINT_RADIUS: int = 4      # 散点半径
    CENTROID_RADIUS: int = 7   # 质心半径
    NEUTRAL: str = "#9E9E9E"          # 未分配标签的散点颜色（中性灰）
    LIGHT_NEUTRAL: str = "#D6D6D6"     # 高亮时其他无标签散点的淡化色
    CLUSTER_COLORS: Tuple[str, ...] = (
        "#06B6D4",  # 簇 0：青
        "#F39C12",  # 簇 1：橙
        "#3498DB",  # 簇 2：蓝
    )
    LIGHT_COLORS: Tuple[str, ...] = (
        "#AEE8F3",  # 簇 0 浅色（轨迹 / 淡化用）
        "#FAD7A0",  # 簇 1 浅色
        "#A9CCE3",  # 簇 2 浅色
    )

    def __init__(
        self,
        master: Optional[tk.Misc] = None,
        width: int = 800,
        height: int = 600,
        **kwargs,
    ) -> None:
        """初始化画布并绘制背景网格与坐标轴。

        master: 父容器；width / height: 画布尺寸，默认 800×600。
        """
        super().__init__(master, width=width, height=height, bg="#FFFFFF",
                         highlightthickness=0, **kwargs)
        # 刻度与质心编号用的字体（9 号字）
        self._tick_font = tkfont.Font(root=self, family="Helvetica", size=9)
        self._bold_font = tkfont.Font(root=self, family="Helvetica", size=9,
                                      weight="bold")

        # 图元状态记录：高亮时只需 itemconfig，无需重绘
        self._point_items: List[int] = []          # 散点图元 id
        self._point_labels: Optional[List[int]] = None  # 散点对应的簇编号
        self._centroid_items: List[List[int]] = []  # 每个质心的图元 id 列表（叉号 5 个）
        self._centroid_labels: List[int] = []      # 质心对应的簇编号
        self._highlighted: Optional[int] = None    # 当前高亮的簇编号

        self._draw_background()

    # ==================== 坐标转换 ====================

    def data_to_canvas(self, x: float, y: float) -> Tuple[float, float]:
        """数据坐标 (x, y) → 画布像素坐标 (px, py)。

        含 50px 边距与 y 轴翻转：数据 y 增大对应画布向上。
        """
        self._check_number(x, "x")
        self._check_number(y, "y")
        usable_w = self.CANVAS_WIDTH - 2 * self.MARGIN
        usable_h = self.CANVAS_HEIGHT - 2 * self.MARGIN
        px = self.MARGIN + (x - self.X_MIN) / (self.X_MAX - self.X_MIN) * usable_w
        py = (self.CANVAS_HEIGHT - self.MARGIN) \
            - (y - self.Y_MIN) / (self.Y_MAX - self.Y_MIN) * usable_h
        return px, py

    def canvas_to_data(self, px: float, py: float) -> Tuple[float, float]:
        """画布像素坐标 (px, py) → 数据坐标 (x, y)。

        data_to_canvas 的逆变换，可用于后续鼠标交互取点。
        """
        self._check_number(px, "px")
        self._check_number(py, "py")
        usable_w = self.CANVAS_WIDTH - 2 * self.MARGIN
        usable_h = self.CANVAS_HEIGHT - 2 * self.MARGIN
        x = self.X_MIN + (px - self.MARGIN) / usable_w * (self.X_MAX - self.X_MIN)
        y = self.Y_MIN + ((self.CANVAS_HEIGHT - self.MARGIN) - py) / usable_h \
            * (self.Y_MAX - self.Y_MIN)
        return x, y

    # ==================== 公开绘制方法 ====================

    def clear_canvas(self) -> None:
        """清空画布（网格、轴、所有图元）并重置内部状态。"""
        self.delete("all")
        self._point_items = []
        self._point_labels = None
        self._centroid_items = []
        self._centroid_labels = []
        self._highlighted = None
        self._draw_background()

    def draw_points(
        self,
        points: Sequence[Sequence[float]],
        labels: Optional[Sequence[int]] = None,
    ) -> None:
        """按簇颜色绘制散点；labels=None 时全部用中性灰。

        points: [(x, y), ...] 数据坐标列表；
        labels: 与 points 等长的簇编号列表，None 表示尚未分配。
        """
        checked = [self._check_point(p, f"散点数据[{i}]")
                   for i, p in enumerate(points)]
        checked_labels = self._check_labels(labels, len(checked)) if labels is not None else None

        # 只删除散点层，网格 / 轴 / 质心等保持不动
        self.delete("points")
        self._point_items = []
        self._point_labels = checked_labels

        for index, (x, y) in enumerate(checked):
            px, py = self.data_to_canvas(x, y)
            if checked_labels is None:
                color = self.NEUTRAL
                tags = ("points",)
            else:
                color = self._cluster_color(checked_labels[index])
                tags = ("points", f"cluster_{checked_labels[index]}")
            item = self.create_oval(
                px - self.POINT_RADIUS, py - self.POINT_RADIUS,
                px + self.POINT_RADIUS, py + self.POINT_RADIUS,
                fill=color, outline="", width=0, tags=tags,
            )
            self._point_items.append(item)

        # 若此前已设置高亮，重绘后恢复对应样式（仍是 itemconfig，不重绘）
        self._apply_highlight()

    def draw_centroids(
        self,
        centroids: Sequence[Sequence[float]],
        labels: Optional[Sequence[int]] = None,
    ) -> None:
        """绘制质心：叉号标记（黑色描边 + 簇颜色主线）+ 编号。

        centroids: [(x, y), ...] 质心坐标；
        labels: 各质心的簇编号，None 时按顺序取 0, 1, 2, ...
        """
        checked = [self._check_point(c, f"质心数据[{i}]")
                   for i, c in enumerate(centroids)]
        if labels is None:
            checked_labels = list(range(len(checked)))
        else:
            checked_labels = self._check_labels(labels, len(checked))

        self.delete("centroids")
        self._centroid_items = []
        self._centroid_labels = checked_labels

        for index, (x, y) in enumerate(checked):
            px, py = self.data_to_canvas(x, y)
            label = checked_labels[index]
            color = self._cluster_color(label)
            r = self.CENTROID_RADIUS
            # 叉号两条对角线的端点
            x1, y1 = px - r, py - r
            x2, y2 = px + r, py + r
            # 黑色描边层（略粗，形成边框效果）
            under = [
                self.create_line(x1, y1, x2, y2, fill="#000000", width=5,
                                 capstyle=tk.ROUND,
                                 tags=("centroids", f"cluster_{label}")),
                self.create_line(x1, y2, x2, y1, fill="#000000", width=5,
                                 capstyle=tk.ROUND,
                                 tags=("centroids", f"cluster_{label}")),
            ]
            # 簇颜色主线（略细，叠在描边层之上）
            main = [
                self.create_line(x1, y1, x2, y2, fill=color, width=3,
                                 capstyle=tk.ROUND,
                                 tags=("centroids", f"cluster_{label}")),
                self.create_line(x1, y2, x2, y1, fill=color, width=3,
                                 capstyle=tk.ROUND,
                                 tags=("centroids", f"cluster_{label}")),
            ]
            # 叉号右上角的簇编号
            text = self.create_text(
                px + r + 4, py - r - 4, text=str(label),
                font=self._bold_font, fill=color, anchor="w",
                tags=("centroids", f"cluster_{label}"),
            )
            self._centroid_items.append(under + main + [text])

        self._apply_highlight()

    def draw_trajectory(
        self,
        trajectory_list: Sequence[Sequence[Sequence[float]]],
    ) -> None:
        """绘制质心移动轨迹（虚线）。

        trajectory_list[k] 是第 k 个质心的历史位置（按时间顺序）：
        起点画小实心圆（半径 2），终点画空心圈，中间用浅色虚线连接。
        """
        if not isinstance(trajectory_list, (list, tuple)):
            raise ValueError("轨迹数据必须是按质心分组的点列表")

        self.delete("trajectory")

        for k, traj in enumerate(trajectory_list):
            if not isinstance(traj, (list, tuple)) or len(traj) == 0:
                raise ValueError(f"第 {k} 条轨迹必须是非空的点列表")
            checked = [self._check_point(p, f"轨迹[{k}][{i}]")
                       for i, p in enumerate(traj)]
            pixels = [self.data_to_canvas(x, y) for x, y in checked]
            light = self._light_color(k)

            # 中间虚线（至少两个点才连线）
            if len(pixels) >= 2:
                flat: List[float] = []
                for px, py in pixels:
                    flat.extend((px, py))
                self.create_line(
                    *flat, fill=light, width=2, dash=(5, 4),
                    capstyle=tk.ROUND, tags="trajectory",
                )

            # 起点小实心圆（半径 2）
            sx, sy = pixels[0]
            self.create_oval(
                sx - 2, sy - 2, sx + 2, sy + 2,
                fill=light, outline="", tags="trajectory",
            )
            # 终点空心圈标记（半径 3）
            ex, ey = pixels[-1]
            self.create_oval(
                ex - 3, ey - 3, ex + 3, ey + 3,
                fill="", outline=light, width=2, tags="trajectory",
            )

    def highlight_cluster(self, cluster_id: int) -> None:
        """高亮指定簇散点，其他簇淡化；传 -1 取消高亮。

        仅通过 itemconfig 修改既有图元样式，不重绘、不闪烁。
        """
        if isinstance(cluster_id, bool) or not isinstance(cluster_id, int):
            raise ValueError("簇编号必须是整数")

        if cluster_id == -1:
            self._highlighted = None
            self._apply_highlight()
            return

        if cluster_id < 0:
            raise ValueError("簇编号必须是非负整数，或传 -1 取消高亮")

        # 簇编号必须存在于当前已绘制的散点或质心中
        known: set = set()
        if self._point_labels is not None:
            known.update(self._point_labels)
        known.update(self._centroid_labels)
        if not known:
            raise ValueError("画布上还没有带簇编号的数据，无法高亮")
        if cluster_id not in known:
            raise ValueError(f"画布中不存在簇编号 {cluster_id}，"
                             f"当前可用的簇编号有：{sorted(known)}")

        self._highlighted = cluster_id
        self._apply_highlight()

    # ==================== 内部辅助 ====================

    def _draw_background(self) -> None:
        """绘制背景网格、坐标轴、刻度数字与轴标签。"""
        left = self.MARGIN
        right = self.CANVAS_WIDTH - self.MARGIN
        top = self.MARGIN
        bottom = self.CANVAS_HEIGHT - self.MARGIN

        # 次网格（每 1 单位）与主网格（每 2 单位）
        for value in range(0, 9, 1):
            px, py = self.data_to_canvas(value, value)
            major = (value % 2 == 0)
            color = "#CCCCCC" if major else "#EEEEEE"
            self.create_line(px, top, px, bottom, fill=color, width=1, tags="grid")
            self.create_line(left, py, right, py, fill=color, width=1, tags="grid")

        # 坐标轴（左轴、下轴）
        self.create_line(left, bottom, right, bottom,
                         fill="#666666", width=1.5, tags="axis")
        self.create_line(left, bottom, left, top,
                         fill="#666666", width=1.5, tags="axis")

        # 刻度数字（0 / 2 / 4 / 6 / 8）
        for value in (0, 2, 4, 6, 8):
            px, py = self.data_to_canvas(value, value)
            self.create_text(px, bottom + 18, text=str(value),
                             font=self._tick_font, fill="#666666", tags="axis")
            self.create_text(left - 18, py, text=str(value),
                             font=self._tick_font, fill="#666666", tags="axis")

        # 轴标签
        self.create_text(right + 22, bottom - 6, text="x",
                         font=self._tick_font, fill="#666666", tags="axis")
        self.create_text(left + 6, top - 22, text="y",
                         font=self._tick_font, fill="#666666", tags="axis")

    def _apply_highlight(self) -> None:
        """根据当前高亮状态，用 itemconfig 更新散点与质心样式。"""
        active = self._highlighted

        # ---- 散点 ----
        for index, item in enumerate(self._point_items):
            if self._point_labels is None:
                # 未分配标签：高亮任何簇时整体淡化，否则保持中性灰
                color = self.LIGHT_NEUTRAL if active is not None else self.NEUTRAL
                self.itemconfigure(item, fill=color, outline="", width=0)
                continue
            label = self._point_labels[index]
            if active is not None and label == active:
                # 当前簇：黑色边框加粗，颜色保持饱和
                self.itemconfigure(
                    item, fill=self._cluster_color(label),
                    outline="#000000", width=1.5,
                )
            elif active is not None:
                # 其他簇：淡化
                self.itemconfigure(
                    item, fill=self._light_color(label),
                    outline="", width=0,
                )
            else:
                # 无高亮：恢复正常
                self.itemconfigure(
                    item, fill=self._cluster_color(label),
                    outline="", width=0,
                )

        # ---- 质心（叉号：items = [描边×2, 主线×2, 编号文字]） ----
        for index, items in enumerate(self._centroid_items):
            label = self._centroid_labels[index]
            under, main, text = items[0:2], items[2:4], items[4]
            if active is not None and label == active:
                # 当前簇质心：描边加粗
                for item in under:
                    self.itemconfigure(item, width=7)
                for item in main:
                    self.itemconfigure(item, width=3,
                                       fill=self._cluster_color(label))
                self.itemconfigure(text, fill=self._cluster_color(label))
            elif active is not None:
                # 其他簇质心：淡化
                for item in under:
                    self.itemconfigure(item, width=4)
                for item in main:
                    self.itemconfigure(item, width=2.5,
                                       fill=self._light_color(label))
                self.itemconfigure(text, fill=self._light_color(label))
            else:
                for item in under:
                    self.itemconfigure(item, width=5)
                for item in main:
                    self.itemconfigure(item, width=3,
                                       fill=self._cluster_color(label))
                self.itemconfigure(text, fill=self._cluster_color(label))

    def _cluster_color(self, cluster_id: int) -> str:
        """按簇编号取饱和色（超过 4 个簇时循环使用）。"""
        return self.CLUSTER_COLORS[cluster_id % len(self.CLUSTER_COLORS)]

    def _light_color(self, cluster_id: int) -> str:
        """按簇编号取浅色（轨迹与淡化用，超过 4 个簇时循环使用）。"""
        return self.LIGHT_COLORS[cluster_id % len(self.LIGHT_COLORS)]

    # ==================== 数据校验 ====================

    @staticmethod
    def _check_number(value: object, name: str) -> float:
        """校验单个数值，返回 float；不合法时抛 ValueError。"""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"坐标 {name} 必须是数字，当前值为：{value!r}")
        return float(value)

    def _check_point(self, point: object, name: str) -> Tuple[float, float]:
        """校验单个二维坐标；超出 [0,100] 时裁剪到边界并打印中文警告。"""
        if (not isinstance(point, (tuple, list))
                or len(point) != 2
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       for v in point)):
            raise ValueError(f"{name} 必须是长度为 2 的数字序列，当前值为：{point!r}")
        x, y = float(point[0]), float(point[1])

        # 越界裁剪（演示场景不崩溃，仅警告）
        clipped_x = min(max(x, self.X_MIN), self.X_MAX)
        clipped_y = min(max(y, self.Y_MIN), self.Y_MAX)
        if clipped_x != x or clipped_y != y:
            print(f"警告：{name} 坐标 ({x}, {y}) 超出范围 "
                  f"[{self.X_MIN:g}, {self.X_MAX:g}]，"
                  f"已裁剪为 ({clipped_x}, {clipped_y})")
        return clipped_x, clipped_y

    @staticmethod
    def _check_labels(labels: object, expected_len: int) -> List[int]:
        """校验簇标签列表：长度一致且均为非负整数，否则抛 ValueError。"""
        if not isinstance(labels, (list, tuple)):
            raise ValueError("簇标签 labels 必须是整数列表")
        if len(labels) != expected_len:
            raise ValueError(f"簇标签数量（{len(labels)}）与数据数量"
                             f"（{expected_len}）不一致")
        checked: List[int] = []
        for index, label in enumerate(labels):
            if isinstance(label, bool) or not isinstance(label, int) or label < 0:
                raise ValueError(f"簇标签 labels[{index}] 必须是非负整数，"
                                 f"当前值为：{label!r}")
            checked.append(label)
        return checked


# ==================== 测试入口 ====================

def _demo() -> None:
    """使用固定测试数据演示各方法；动画由 after() 驱动。

    演示流程：灰色散点 → 按簇着色 → 质心 → 轨迹 → 依次高亮各簇 → 取消高亮。
    快捷键：Esc 退出，R 重新播放。
    """
    root = tk.Tk()
    root.title("K-Means 聚类可视化演示")
    root.resizable(False, False)

    canvas = ScatterCanvas(root)
    canvas.pack(padx=10, pady=10)

    # 固定测试数据：3 个簇，每簇 5 个点（坐标范围 [0,8]）
    points: List[Tuple[float, float]] = [
        # 簇 0：左下
        (1.2, 1.8), (1.8, 2.6), (1.0, 3.0), (2.2, 1.5), (1.6, 2.2),
        # 簇 1：右上
        (7.2, 7.8), (8.0, 7.0), (6.8, 7.6), (7.5, 6.8), (7.6, 7.4),
        # 簇 2：左上
        (2.0, 7.5), (2.8, 6.8), (1.5, 7.8), (3.2, 7.6), (2.4, 7.0),
    ]
    labels: List[int] = [0] * 5 + [1] * 5 + [2] * 5
    centroids: List[Tuple[float, float]] = [
        (1.56, 2.22), (7.42, 7.32), (2.38, 7.34),
    ]

    # 各质心的历史位置（轨迹）
    trajectory_list: List[List[Tuple[float, float]]] = [
        [(1.0, 1.0), (1.3, 1.8), (1.56, 2.22)],
        [(6.0, 6.0), (6.9, 6.9), (7.42, 7.32)],
        [(3.0, 6.0), (2.6, 6.9), (2.38, 7.34)],
    ]

    steps: List = [
        lambda: canvas.draw_points(points),                                   # 灰色散点
        lambda: canvas.draw_points(points, labels),                           # 按簇着色
        lambda: canvas.draw_centroids(centroids),                             # 质心
        lambda: canvas.draw_trajectory(trajectory_list),                     # 轨迹
        lambda: canvas.highlight_cluster(0),                                 # 高亮簇 0
        lambda: canvas.highlight_cluster(1),                                 # 高亮簇 1
        lambda: canvas.highlight_cluster(2),                                 # 高亮簇 2
        lambda: canvas.highlight_cluster(-1),                                # 取消高亮
    ]

    def run_step(step_index: int) -> None:
        """按时间线依次执行演示步骤，全部完成后自动重新播放。"""
        if step_index >= len(steps):
            canvas.clear_canvas()
            root.after(800, lambda: run_step(0))
            return
        steps[step_index]()
        root.after(1200, lambda: run_step(step_index + 1))

    root.bind("<Escape>", lambda _e: root.destroy())
    root.bind("<r>", lambda _e: (canvas.clear_canvas(), run_step(0)))
    root.bind("<R>", lambda _e: (canvas.clear_canvas(), run_step(0)))

    run_step(0)
    root.mainloop()


if __name__ == "__main__":
    _demo()
