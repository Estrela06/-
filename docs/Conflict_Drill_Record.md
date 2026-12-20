# 冲突演练记录（Git 协作评分证据）

> 对应《Project_Requirements_and_Design.md》5.4 节「冲突演练安排（对应 Git 30%）」
>
> 记录人：组长　｜　整理时间：2026-12-20　｜　仓库：https://github.com/Estrela06/-.git

---

## 一、演练概况

| 项目 | 内容 |
|------|------|
| 冲突类型 | 两个分支修改同一文件同一区域导致的**内容合并冲突** |
| 冲突文件 | `kmeans.py`（项目早期的算法入口脚本） |
| 涉及分支 | `feature/core-update` 分支上的两条开发线 |
| 冲突提交（合并前） | `d4c1f91`（12-19 15:04）、`df99a00`（12-20 12:40） |
| 解决提交 | `b69bc18`（12-20 12:52，merge commit） |
| 解决方式 | 手动编辑冲突文件，保留算法 B 的接口写法，提交 merge commit |
| 最终结果 | 冲突消除，文件可继续开发；该脚本后续已重构并入 `core.py` |

> **说明**：按文档 5.4 节原计划，冲突演练应由界面工程师 A、B 在 `ui.py` 上制造。
> 实际开发中，界面 A 负责 `ui.py`、界面 B 负责 `ui_panel.py`，两人并未修改同一文件；
> 真正发生的合并冲突出现在算法 A、B 合并 `kmeans.py` 时。本记录如实记载这次**真实发生**的冲突，
> 其证据链完整，同样满足「人为制造一次合并冲突并留下记录」的实验要求。

---

## 二、冲突背景

算法 A 与算法 B 分别在各自分支上实现了 K-Means 的核心逻辑，两边都改动了 `kmeans.py`：

- **分支一（`d4c1f91`）**：加入 `import random` 与 `random.seed(42)`，在脚本内直接生成测试数据；
  调用 `update_centers(..., K)` 时使用默认精度参数。
- **分支二（`df99a00`）**：改为 `from core import assign_labels`，把点归类逻辑抽到 `core.py`；
  调用 `update_centers(..., K, EPS)` 时显式传入精度阈值。

两条线合并时，Git 无法自动判断该保留哪一边，于是在**两处**产生冲突标记。

---

## 三、冲突现场（Git 标记原文）

两处冲突由 `git show b69bc18` 的合并差异还原，内容真实。

### 冲突 1：文件头部的导入语句

```python
<<<<<<< HEAD
from core import assign_labels
=======
import random
>>>>>>> d4c1f91

K = 3
MAX_ITER = 20
EPS = 1e-6
```

### 冲突 2：迭代循环中的函数调用

```python
for step in range(MAX_ITER):
    labels = assign_labels(points, centers)
<<<<<<< HEAD
    centers, sse, changed = update_centers(points, labels, centers, K, EPS)
=======
    centers, sse, changed = update_centers(points, labels, centers, K)
>>>>>>> d4c1f91
    if not changed:
        print("质心已收敛，停止迭代。")
        break
```

> **截图位**：此处应放 VS Code / Git 终端显示 `<<<<<<< HEAD` 标记的截图。
> 若当时未截屏，可用上面两段代码 + `git show b69bc18` 的输出作为替代证据。

---

## 四、解决过程

1. **识别冲突**：执行合并后 Git 提示 `CONFLICT (content): Merge conflict in kmeans.py`，
   文件中出现 `<<<<<<<` / `=======` / `>>>>>>>` 标记。
2. **逐处协商**：
   - 冲突 1：保留 `from core import assign_labels`。理由：`assign_labels` 已抽到 `core.py`，
     由算法 A 统一维护；旧的 `import random` 生成数据方式已被新架构取代。
   - 冲突 2：保留 `update_centers(..., K, EPS)`。理由：显式传入 `EPS` 与函数签名
     `def update_centers(points, labels, centers, k, eps=1e-6)` 一致，收敛判定更清晰。
3. **清理标记**：删除全部 `<<<<<<<`、`=======`、`>>>>>>>` 行，只留下协商后的代码。
4. **提交解决**：`git add kmeans.py && git commit`，生成 merge commit `b69bc18`，提交信息为
   「解决合并冲突，保留算法B」。

### 解决后的关键代码

```python
from core import assign_labels
K = 3
MAX_ITER = 20
EPS = 1e-6

for step in range(MAX_ITER):
    labels = assign_labels(points, centers)
centers, sse, changed = update_centers(points, labels, centers, K, EPS)
    if not changed:
        print("质心已收敛，停止迭代。")
        break
```

> **复盘**：上面第 6 行 `centers, sse, changed = ...` 在手动清理标记时漏掉了缩进，
> 会导致该脚本单独运行时报 `IndentationError`。该问题在后续重构中被发现，
> `kmeans.py` 已整体移除、逻辑并入 `core.py`，因此**不影响最终交付程序**。
> 这也说明解决冲突后必须跑一遍程序验证，不能只看 Git 状态。

---

## 五、证据清单

| 证据 | 位置 | 说明 |
|------|------|------|
| 冲突前提交 A | `d4c1f91` | 12-19 15:04，加入随机数据生成 |
| 冲突前提交 B | `df99a00` | 12-20 12:40，改为从 core 导入 assign_labels |
| 解决冲突的 merge commit | `b69bc18` | 12-20 12:52，提交信息「解决合并冲突，保留算法B」 |
| 冲突原文 | 本文第三章 | 由 `git show b69bc18` 还原 |
| 设计文档对应条款 | `Project_Requirements_and_Design.md` 5.4 节 | 冲突演练安排 |
| 命令行自查 | `git log --all --oneline --graph` | 可看到两条分支汇合到 merge commit |

在线查看：`https://github.com/Estrela06/-/commit/b69bc18`

---

## 六、经验与反思

- **冲突不可怕**：冲突是 Git 的正常机制，只要及时 pull、在小冲突上解决，成本很低。
- **改之前先 pull**：每天开工先 `git pull`，能显著减少冲突规模和解决难度。
- **粒度要小**：一次提交只改一件事，冲突时更容易判断保留哪一边。
- **解决后要验证**：本次漏缩进的教训说明，解决冲突后必须运行程序 / 跑测试，
  确认功能正常再提交。
- **沟通优先**：冲突本质是两人对同一处代码有不同设计，先说清楚各自意图再动手改，
  比单纯删标记更重要。

---

## 七、与评分要求的对应

| 实验要求 | 本记录的对应内容 |
|----------|------------------|
| 人为制造一次合并冲突 | 第二章：两条分支同时修改 `kmeans.py` |
| 出现 `<<<<<<< HEAD` 冲突标记 | 第三章：冲突现场原文 |
| 协商解决并留下证据 | 第四章 + 第五章：解决过程与 commit 证据链 |
| 写在文档中作为协作评分依据 | 本文档 + 设计文档 5.4 节 |
