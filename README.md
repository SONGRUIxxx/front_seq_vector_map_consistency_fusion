# 连续前视图像序列中的矢量地图融合一致性

从连续前视图像序列出发，把每帧独立提取/裁切出的**米制折线候选**关联到同一地图实例，融合成连续、可追溯的车道分隔线矢量地图。

- 数据：nuScenes v1.0-mini，6 个场景 / 99 张前视图像，含标定、参考位姿、官方地图分隔线
- 划分：train / val / test 各 2 个**互不重复**的场景（课程包给定）
- 输入：逐帧米制折线候选（两种来源）+ 参考位姿
- 输出：关联结果（哪些折线属于同一实例）+ 融合后的连续折线地图
- 不算：图像主干训练、相机轨迹估计（位姿已给）

---

## 团队怎么一起干活

**只有一条分支：`main`。没有个人分支、没有 PR、没有 review。**

两个人都在 `main` 上直接提交，靠**目录分工**避免互相踩。

### 每天的四步

```bash
git pull --rebase      # 1. 开工第一件事
# ... 改你自己负责的目录 ...
git status             # 2. 推之前看看自己改了啥
git pull --rebase      # 3. 再同步一次
git push               # 4. 推
```

`git push` 被拒（`rejected - non-fast-forward`）说明对方先推了——**再 `git pull --rebase` 一次**，冲突在本地解完再推。**永远不要 `git push --force`。**

### 目录归谁

代码按**职责**分目录，不按人分。下表里的 A / B 是角色，分工定了之后填名字。

| 路径 | 谁负责 | 别人能做什么 |
| --- | --- | --- |
| `src/data/` `src/geom/` `src/eval/` | A | 只读 |
| `src/model/rule_baseline.py` | A | 只读 |
| `src/features/` `src/fusion/` | B | 只读 |
| `src/model/mlp.py` | B | 只读 |
| `configs/` | B | 改之前说一声 |
| `src/common/schema.py` | 共享 | **改之前必须说一声**（两边代码都依赖它） |
| `docs/COLLAB.md` `README.md` | 共享 | 改之前说一声 |
| `sandbox/<名字>/` | 各自 | 不设限 |

> 想改别人的文件不是禁止，是"先在群里打一行字"。5 秒钟，比事后解冲突便宜。

### 三条容易忘的

1. **推到 main 的代码要能跑。** 不需要完美，但别把"调了一半跑不动"的东西推上去——对方拉下来会浪费半天。
2. **一次提交只做一件事。** 别写"今天写完了"这种大杂烩，出问题时没法回退。
3. **数据、权重、个人笔记不进 git。** `.gitignore` 已经写好，别用 `git add -f` 绕过。

### 草稿放哪

`sandbox/song/`、`sandbox/yu/`。**这两个目录里的内容默认不进 git**（里面放了 `.gitignore`），随便写、随便删。

一次性脚本、notebook、试错的图都扔这里。**正式代码不要从这里 import。**

### 个人笔记放哪

`PLAN.md`（我要做什么）和 `PROGRESS.md`（我做了什么）放在仓库根目录，**已 gitignore，只有你自己看得见**，不会被提交。

### 完整规则

改代码前请读 [docs/COLLAB.md](docs/COLLAB.md)：指标口径、文件所有权、接口约定（schema 和函数签名）、里程碑、风险表都在里面。

---

## 任务要产出的东西

| 交付物 | 位置 | 负责人 |
| --- | --- | --- |
| 可复现代码 + 运行命令 | `src/` `scripts/` | 全员 |
| 验证集指标表 | `reports/metrics/` | A（数据与评测） |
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
python scripts/00_check_data.py --split val
# 4. 规则基线
python scripts/01_rule_baseline.py --split val
# 5. 训练关联模型
python scripts/02_train_mlp.py --split val
# 6. 三种融合方式对比
python scripts/03_compare_fusion.py --split val
# 7. 生成测试集预测（教师评分用）
python scripts/04_predict_test.py
```

> 脚本名是约定，不是现状：D1–D2 建骨架时逐步补齐。

## 目录

```
configs/            实验配置（阈值、超参、split 定义）
src/common/         共享数据结构（schema）与配置加载
src/data/           数据读取、标定、位姿、候选折线、候选对生成
src/geom/           坐标变换、重采样、几何量
src/features/       关联特征工程
src/model/          规则基线 + MLP
src/fusion/         折线融合
src/eval/           关联指标 + 地图指标
scripts/            可复现命令入口（00–04）
tests/              单元测试 + 合成 fixture
sandbox/            个人草稿区（不进 git）
data/               原始数据（gitignore）
outputs/            中间产物、权重（gitignore）
predictions/        测试集输出（提交用，小文件可入库）
reports/            指标表、图、研究备忘录
```
