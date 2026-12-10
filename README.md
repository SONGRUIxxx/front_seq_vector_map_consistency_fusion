# 连续前视图像序列中的矢量地图融合一致性

从连续前视图像序列出发，把每帧独立提取/裁切出的**米制折线候选**关联到同一地图实例，融合成连续、可追溯的车道分隔线矢量地图。

- 数据：nuScenes v1.0-mini，6 个场景 / 99 张前视图像，含标定、参考位姿、官方地图分隔线
- 划分：train / val / test 各 2 个**互不重复**的场景（课程包给定）
- 输入：逐帧米制折线候选（两种来源）+ 参考位姿
- 输出：关联结果（哪些折线属于同一实例）+ 融合后的连续折线地图
- 不算：图像主干训练、相机轨迹估计（位姿已给）

---

## 一句话说清结构

**只有一条分支 `main`，只有两个工作文件夹，一人一个。**

```
数据与评测/     ← 第一个人的全部代码          （见该目录的 说明.md）
模型与融合/     ← 第二个人的全部代码          （见该目录的 说明.md）
共用/           ← schema.py + config.yaml，两人都要用，改之前说一声
```

两个人**不互相 import 代码**，靠 `outputs/` 里的文件交接。这样永远不会因为改同一段代码打架。

## 每天的四步

```bash
git pull --rebase      # 1. 开工第一件事
# ... 改自己那个文件夹 ...
git status             # 2. 推之前看看改了啥
git pull --rebase      # 3. 再同步一次
git push               # 4. 推
```

`git push` 被拒（`rejected - non-fast-forward`）说明对方先推了——**再 `git pull --rebase` 一次**，冲突在本地解完再推。**永远不要 `git push --force`。**

## 谁负责什么

| 谁 | 负责的目录 | 别人能做什么 |
| --- | --- | --- |
| A | `数据与评测/` | 只读 |
| B | `模型与融合/` | 只读 |
| 两人 | `共用/` `README.md` `docs/COLLAB.md` | **改之前必须说一声** |

> 想改别人的文件不是禁止，是"先在群里打一行字"。5 秒钟，比事后解冲突便宜。

## 三条容易忘的

1. **推到 main 的代码要能跑。** 不需要完美，但别把"调了一半跑不动"的东西推上去——对方拉下来会浪费半天。
2. **一次提交只做一件事。** 别写"今天写完了"这种大杂烩，出问题时没法回退。
3. **数据、权重、个人笔记不进 git。** `.gitignore` 已经写好，别用 `git add -f` 绕过。

## 个人笔记

`计划书.md`（我要做什么）和 `进度书.md`（我做了什么）放仓库根目录，**已 gitignore，只有你自己电脑上有**，不会被提交、对方也拉不到。

---

## 任务要产出的东西

| 交付物 | 位置 | 负责人 |
| --- | --- | --- |
| 可复现代码 + 运行命令 | `数据与评测/` `模型与融合/` | 全员 |
| 验证集指标表 | `reports/metrics/` | A |
| 测试集预测结果 | `predictions/test/` | A |
| 带米制坐标的地图图示 | `reports/figures/` | A |
| 研究备忘录（一页） | `reports/memo.md` | 全员 |

评分构成见 [docs/COLLAB.md](docs/COLLAB.md) 的「评分项对照」一节。

## 环境

- Python 3.12（实测 `3.12.14`），numpy 2.3.5
- 训练只用 CPU，模型是小 MLP（1–3k 参数），不需要 GPU
- 深度学习框架二选一：
  - 首选 `torch` CPU 版：`pip install torch --index-url https://download.pytorch.org/whl/cpu`
  - 装不上/不想装：用 numpy 手写 MLP（<100 行，够用，不影响评分）

## 快速开始

```bash
# 1. 数据放到 data/ 下（不进 git），目录约定见 docs/COLLAB.md
# 2. 安装依赖
python -m pip install -r requirements.txt
# 3. 体检：确认数据能被正确读取、位姿变换正确
python 数据与评测/00_check_data.py --split val
# 4. 规则基线
python 数据与评测/01_rule_baseline.py --split val
# 5. 训练关联模型
python 模型与融合/02_train_mlp.py --split val
# 6. 三种融合方式对比
python 模型与融合/03_compare_fusion.py --split val
# 7. 生成测试集预测（教师评分用）
python 数据与评测/04_predict_test.py
```

> 脚本名是约定，不是现状：D1–D2 建骨架时逐步补齐。
> 每个脚本开头都要有这三行，否则 import 不到 `共用/`：
>
> ```python
> import sys, os
> sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
> from 共用.schema import Polyline, Pair, FEATURE_NAMES
> ```

## 目录

```
数据与评测/      A 的全部代码：读数据、坐标变换、候选对、规则基线、指标、画图
模型与融合/      B 的全部代码：特征、MLP、融合、三种融合对比
共用/           schema.py（数据结构）+ config.yaml（阈值与超参），两人都用
docs/           COLLAB.md（完整协作规范：指标口径、接口约定、里程碑、风险）
tests/          单元测试 + 合成 fixture（守住 schema 不变形）
data/           原始数据（gitignore）
outputs/        中间产物、权重、画面缓存（gitignore）
predictions/    测试集输出（提交用，小文件可入库）
reports/        指标表、图、研究备忘录
计划书.md       个人计划（gitignore）
进度书.md       个人进度（gitignore）
```
