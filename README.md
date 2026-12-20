# K-Means 聚类迭代过程模拟器

> 《计算机导论》课程综合实验 —— 计算机科学基础概念可视化探索
>
> 用 Python + Tkinter 把 K-Means 聚类算法的**迭代过程**做成可交互、可回放的桌面演示程序，让抽象的"分配 → 更新 → 判定"变成看得见的过程。

---

## 目录

- [项目简介](#项目简介)
- [功能特性](#功能特性)
- [界面预览](#界面预览)
- [环境与安装](#环境与安装)
- [运行方式](#运行方式)
- [使用说明](#使用说明)
- [项目结构](#项目结构)
- [团队与分工](#团队与分工)
- [开发进度](#开发进度)
- [开源协议](#开源协议)

---

## 项目简介

K-Means 是机器学习中最经典的聚类算法，也是课程人工智能基础部分的核心知识点。对初学者而言，难点不在公式本身，而在**"迭代"这个动态过程**：点如何被分配、质心如何移动、误差如何下降、算法何时停止——这些在教材上都是静态的。

本项目采用 **Vibe Coding**（与 AI 协作编程）的开发范式，把上述过程逐步可视化：

- **过程性强**：每轮迭代拆成"分配 → 更新 → 判定"三个中间状态，支持单步观察；
- **可视化直观**：散点按簇染色、质心叉号标记、轨迹虚线呈现，一眼可辨；
- **参数可调**：K 值、数据规模、播放速度均可交互调整；
- **讲解深度**：不同初始质心导致不同收敛结果，可引出"局部最优"概念。

## 功能特性

| 编号 | 功能 | 说明 |
| ---- | ---- | ---- |
| F1 | 数据生成与散点绘制 | 随机撒点，未分配时灰色，分配后按簇着色 |
| F2 | 质心绘制 | 按簇用叉号标记质心，颜色与所属簇一致 |
| F3 | 分步迭代 | 单步执行：最近质心分配 → 均值更新 → 收敛判定 |
| F4 | 回放支持 | 通过不可变状态快照回退到任意历史帧 |
| F5 | 自动播放 | 按设定速度连续迭代至收敛 |
| F6 | 过程统计 | 显示轮次、各簇点数、SSE 及变化 |
| F7 | 质心轨迹 | 同色虚线绘制质心历史路径，重新撒点时清空 |

> 七个功能均已实现，详细状态见 [开发进度](#开发进度) 与 `Project_Requirements_and_Design.md` 第 9 章。

## 界面预览

程序实际运行截图（左侧参数与状态区，右侧散点画布，底部播放控制栏）：

![K-Means 聚类模拟器实际运行界面](assets/app_screenshot.png)

> 说明：上图为 `python main.py` 实际运行时的窗口截图。K 值、数据规模、播放速度可调，画布实时显示数据点、质心（×）与 SSE。设计阶段的草图见 `assets/ui_mockup.png`。

## 环境与安装

**环境要求**

- Python 3.10 及以上版本
- 仅使用 Python 标准库（Tkinter），无需安装 numpy、matplotlib 等第三方依赖
- Windows / macOS / Linux 均可运行（本机需自带 tkinter，Python 官方安装包默认包含）

**安装步骤**

```bash
# 1. 克隆仓库
git clone https://github.com/Estrela06/-.git
cd -

# 2.（可选）创建虚拟环境
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 3. 确认 Python 版本
python --version               # 需 3.10+
```

> 由于项目零第三方依赖，克隆后即可运行，无需 `pip install`。

## 运行方式

程序已经集成完毕并合入 `main` 分支，克隆后直接运行：

```bash
python main.py
```

算法单元测试（43 个用例，全部通过）：

```bash
python -m unittest test_core_assign -v   # 29 个：分配、距离、边界情况
python -m unittest test_core -v          # 14 个：质心更新、SSE、收敛判定
```

## 使用说明

程序启动后：

1. **选择 K 值**（簇的数量，默认 3）与数据规模；
2. 点击 **"重新撒点"** 生成一组随机散点，此时所有点为灰色；
3. 点击 **"下一步"** 逐步观察：点按最近质心染色 → 质心移动到簇均值 → 判定是否收敛；
4. 点击 **"上一步"** 回退查看历史帧；
5. 切换 **自动播放** 并调节速度，可连续迭代直至收敛；
6. 观察右侧状态区的轮次、SSE 变化，以及质心移动的虚线轨迹。

**坐标系约定**：算法层 `core.py` 使用归一化坐标 `[0, 1]`，界面层 `ui.py` 使用 `[0, 8]`，由集成层 `main.py` 在传值前统一做 `×8` 映射。详见需求文档第 9.3 节。

## 项目结构

```text
.
├── README.md                            # 本文件（项目说明）
├── LICENSE                              # MIT 开源协议
├── Project_Requirements_and_Design.md   # 需求与设计文档（v1.7）
├── AI_Prompts_Log.md                    # 全员 AI 提示词记录（158 行）
├── core.py                              # 核心算法：数据结构、距离、分配、更新、SSE、收敛判定
├── ui.py                                # 界面 A：散点画布、质心、轨迹绘制
├── ui_panel.py                          # 界面 B：侧边栏、控制栏、按钮与状态展示
├── main.py                              # 主程序：事件串联、状态机、坐标 ×8 映射
├── test_core.py                         # 单元测试 B：质心更新、SSE、收敛判定（14 个）
├── test_core_assign.py                  # 单元测试 A：分配、距离、边界情况（29 个）
├── docs/
│   ├── integration.md                   # 集成工程师任务文档
│   ├── Conflict_Drill_Record.md         # 冲突演练记录（Git 协作证据）
│   ├── algorithm-a.md                   # 算法 A 设计说明
│   ├── algorithm-b.md                   # 算法 B 设计说明
│   └── interface-b.md                   # 界面 B 设计说明
├── assets/
│   ├── app_screenshot.png               # 程序实际运行截图（README 中引用）
│   ├── ui_mockup.png                    # 界面设计草图（PNG）
│   └── ui_mockup.svg                    # 界面设计草图（SVG 源文件）
└── legacy/
    └── kmeans.c                         # 早期 C 语言算法原型，仅供参照，非最终交付
```

> **关于 `legacy/kmeans.c`**：这是项目初期的 C 语言命令行原型，实现了完整的 K-Means 算法（20 个点、3 类、迭代至收敛），用于验证算法思路并为 `core.py` 提供参照。**它不是最终交付物**，最终结果以 Python + Tkinter 可视化程序为准。

## 团队与分工

本项目由 6 人小组协作完成，详见 `Project_Requirements_and_Design.md` 第 5 章。

| 序号 | 角色 | 姓名 | 主要职责 |
| ---- | ---- | ---- | -------- |
| 1 | 组长 / 项目经理 | 郭鑫宇 | 仓库管理、文档统筹、PR 审查、课堂主讲 |
| 2 | 算法工程师 A | 宋陈雨 | 数据结构、欧氏距离、点归簇逻辑 |
| 3 | 算法工程师 B | 魏雪捷 | 质心更新、SSE 计算、收敛判定 |
| 4 | 界面工程师 A | 王祉蕴 | 散点画布、质心与轨迹绘制、高亮 |
| 5 | 界面工程师 B | 袁梦 | 侧边栏、控制栏、按钮与状态展示 |
| 6 | 集成工程师 | 孙韶涵 | 事件串联、状态机、AI 日志汇总 |

**Git 协作约定**：`main` 为受保护的稳定分支，所有改动必须通过 Pull Request 合入，且需至少一名非作者成员 Review 通过。本次开发共建立 6 条功能分支，并完成一次真实的合并冲突演练（记录见 `docs/Conflict_Drill_Record.md`）。

## 开发进度

| 维度 | 占比 | 状态 |
| ---- | ---- | ---- |
| 文档规范（Markdown） | 20% | ✅ 需求与设计文档 v1.7、本 README、冲突演练记录齐备 |
| 协作流程（Git） | 30% | ✅ 6 条功能分支 + commit + PR；冲突演练已完成并留证 |
| AI 应用（Vibe Coding） | 25% | ✅ `AI_Prompts_Log.md` 已汇总 6 人提示词与心得 |
| 程序实现与展示 | 25% | ✅ 完整程序已合入 main，可直接运行 |

> 详细进度与待办见 `Project_Requirements_and_Design.md` 第 9 章「开发进度总览」。

## 开源协议

本项目采用 **MIT License** 开源协议，详见仓库根目录 `LICENSE` 文件。

```text
MIT License

Copyright (c) 2026 K-Means 聚类模拟器小组

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
