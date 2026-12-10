# 连续前视图像序列中的矢量地图融合一致性

从连续前视图像序列出发，把每帧独立提取/裁切出的**米制折线候选**关联到同一地图实例，融合成连续、可追溯的车道分隔线矢量地图。

- 数据：nuScenes v1.0-mini，6 个场景 / 99 张前视图像，含标定、参考位姿、官方地图分隔线
- 划分：train / val / test 各 2 个**互不重复**的场景（课程包给定）
- 输入：逐帧米制折线候选（两种来源）+ 参考位姿
- 输出：关联结果（哪些折线属于同一实例）+ 融合后的连续折线地图
- 不算：图像主干训练、相机轨迹估计（位姿已给）

## 任务要产出的东西

| 交付物 | 位置 | 负责人 |
| --- | --- | --- |
| 可复现代码 + 运行命令 | `src/` `scripts/` | 全员 |
| 验证集指标表 | `reports/metrics/` | A（数据与评测） |
| 测试集预测结果 | `predictions/test/` | A |
| 带米制坐标的地图图示 | `reports/figures/` | A |
| 研究备忘录（一页） | `reports/memo.md` | 全员 |
| 进度书 / 计划书 | 个人 `log/<name>` 分支 | 各人自己 |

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
src/data/           数据读取、标定、位姿、候选折线
src/geom/           坐标变换、重采样、几何量
src/features/       关联特征工程
src/model/          规则基线 + MLP
src/fusion/         折线融合
src/eval/           关联指标 + 地图指标
scripts/            可复现命令入口（00–04）
tests/              单元测试 + 合成 fixture
data/               原始数据（gitignore）
outputs/            中间产物、权重（gitignore）
predictions/        测试集输出（提交用，小文件可入库）
reports/            指标表、图、研究备忘录
```

## 协作

改代码前请先读 [docs/COLLAB.md](docs/COLLAB.md)：分支模型、文件所有权、接口约定、PR 流程都在里面。
