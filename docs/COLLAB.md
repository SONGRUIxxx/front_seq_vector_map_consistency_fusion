# 协作约定（COLLAB）

> 本文件是**唯一**的协作规则来源。有歧义、有分歧，改这里，然后在群里说一句。
> 代码可以各写各的，但这里的东西必须两人一致，否则一定会在合并时打架。

---

## 0. 一页速览

| 项 | 内容 |
| --- | --- |
| 目标 | 跨帧折线关联 → 融合成连续、可追溯的米制矢量地图 |
| 人数 | 2 人 |
| 周期 | 2 周（14 天） |
| 硬件 | 普通电脑 CPU，无 GPU 需求 |
| 数据 | nuScenes v1.0-mini：6 场景 / 99 张前视图，train·val·test 各 2 场景 |
| 已给 | 标定、参考位姿、官方地图分隔线、逐帧米制折线候选（两种来源） |
| 不要求 | 训练图像主干、估计相机轨迹 |
| 分支 | **只有 `main` 一条** —— 没有个人分支、没有 PR、没有 review |
| 个人笔记 | `PLAN.md` / `PROGRESS.md` 放仓库根目录，**已 gitignore，永不入库** |
| 个人草稿 | `sandbox/<name>/`，同样 gitignore |
| 交付 | 代码 + 运行命令 + 验证指标 + 测试预测 + 地图图示 + 一页备忘录 |

**五条铁律**

1. `main` 上的每个提交都必须能跑：`python scripts/00_check_data.py --split val` 不报错。
2. 只改自己负责的目录（§3.2）。要动别人的文件，先在群里打一行字。
3. 每天开工 `git pull --rebase`，推之前再 `git pull --rebase` 一次，冲突在本地解。
4. 数据、权重、中间产物、个人笔记都不进 git（`.gitignore` 已写好，别用 `git add -f` 绕过）。
5. 一次提交只做一件事。

---

## 1. 评分项对照：我们具体要交什么

| 分值 | 要求 | 落在哪里 | 负责人 |
| --- | --- | --- | --- |
| 20 | 基础数据上实现**距离 + 方向**规则关联 | `src/model/rule_baseline.py` | A |
| 30 | 训练**小型 MLP**，并验证**至少一项自选改动** | `src/model/mlp.py` + 消融实验 | B |
| 30 | 比较**直接叠加 / 规则融合 / 模型融合** | `src/fusion/` + `scripts/03_compare_fusion.py` | B（A 出指标） |
| — | 报告关联 P/R、错误合并率、地图覆盖率、重复覆盖长度、横向误差 | `reports/metrics/` | A |
| — | 展示**至少一处对的和一处并错的**案例 | `reports/figures/` | A |
| 20 | 加分项三选一（见 §1.2） | 待定 | 待定 |

### 1.1 必交指标的定义（先统一口径，再写代码）

| 指标 | 定义 | 越大越好 |
| --- | --- | --- |
| 关联精确率 P | 预测"同实例"的折线对里，真为同实例的比例 | ↑ |
| 关联召回率 R | 真同实例对里，被预测出来的比例 | ↑ |
| 错误合并率 | 预测同实例、但真为**不同**实例（尤其相邻平行线）的比例 —— 这是本题的**核心失败模式** | ↓ |
| 地图覆盖率 | GT 地图总长中，被融合结果在 `lat_tol` 内覆盖的比例 | ↑ |
| 重复覆盖长度(m) | 融合结果中，同一真实例被多条折线重复覆盖的长度 —— 直接对应"重复线" | ↓ |
| 横向误差(m) | 融合折线到最近 GT 折线的距离：mean / median / P95 | ↓ |

> `lat_tol` 默认 0.5 m，写进 `configs/default.yaml`，**两人用同一个值**，改了就同时改配置并说明。

### 1.2 加分项（三选一，最高 20 分）

| 选项 | 做什么 | 需要谁 |
| --- | --- | --- |
| 加分一 | 冻结方案跑**真实 RGB 候选**，对比两种候选来源差异，定位**一个**失败原因 | A 主导（数据），B 配合 |
| 加分二 | 固定关联结果，**等权融合 vs 近场优先**，分析远处首观测在驶近后如何被修正 | B 主导 |
| 加分三 | 注入**逐帧随机横移**与**连续同向偏移**，测出开始误合并相邻真线的**误差阈值** | A 主导（数据注入），B 配合 |

**建议**：优先做**加分三**。它复用现成数据（官方地图扰动），不需要真实图像候选的额外调试，实验对照最干净，最容易写出"证据 + 分析"。加分一是最有说服力但最花时间；加分二是最省力但容易写成泛泛而谈。

---

## 2. 技术路线（数据流）

```
数据包 (poses / calib / 官方地图 / 候选折线)
        │
        ▼
[1] 读取 & 对齐               src/data/
    · 逐帧候选折线（车辆坐标系，米）
    · 位姿 → 世界坐标系变换
        │
        ▼
[2] 折线规整化                src/geom/
    · 等弧长重采样（0.5 m）
    · 排序、去重、方向归一
        │
        ▼
[3] 候选对生成                src/data/pairs.py
    · 空间门控（例：10 m 内才配对）→ 否则 O(n²) 且全是平凡负样本
    · 标签来自 GT 实例 ID
        │
        ▼
[4] 特征工程                  src/features/
    · 点到线距离（mean/min/max/Hausdorff）
    · 方向差（按重叠长度加权）
    · 重叠弧长、端点距离、长度比、曲率差、Δt、离相机距离
        │
        ├──► [5a] 规则基线：d < d_thr 且 θ < θ_thr     src/model/rule_baseline.py
        └──► [5b] MLP：特征 → P(同实例)                src/model/mlp.py
        │
        ▼
[6] 关联 → 聚类成实例（并查集 / 传递闭包）
        │
        ▼
[7] 融合：等权 / 近场优先 / 长度加权            src/fusion/
    · 每个输出点保留来源：(scene, frame, polyline_id, point_idx)  ← 「可追溯」
        │
        ▼
[8] 指标 + 图                                 src/eval/  +  reports/
```

**关键设计决定（先定，别中途改）**

- 坐标系：统一到**世界坐标系**做关联（位姿已给，直接乘）。别在车辆坐标系里做跨帧比较。
- 折线方向：统一成"沿行驶方向"再算方向差，否则相差 180° 的同一段线会被算成不同实例。
- 候选对：**只配对空间上接近的**。这道题 90% 的负样本靠空间门控就能排除，剩下的才是"相邻平行线"这种难样本 —— 难样本才值得建模。
- 标签：`label = 1` 当且仅当两折线 GT 实例 ID 相同。RGB 来源没有实例 ID 时，用"到最近官方地图折线距离 < 阈值"回填，**并在报告里写上这个阈值是标注假设**。

---

## 3. 分工

### 3.1 两个角色

| | A（数据与评测） | B（模型与融合） |
| --- | --- | --- |
| 职责 | 数据读取、坐标变换、候选对、标注、全部指标、可视化、规则基线 | 特征工程、MLP、自选改动消融、三种融合、加分项实验 |
| 产出 | `src/data/` `src/geom/` `src/eval/` `src/model/rule_baseline.py` `scripts/00` `scripts/01` `scripts/04` `reports/figures/` | `src/features/` `src/model/mlp.py` `src/fusion/` `scripts/02` `scripts/03` `configs/` |
| 阻塞风险 | 无 | 依赖 A 的 schema → 用 D1 的 fixture 解耦 |

> **分工还没定**，定了之后把名字填到 A / B 上，并同步改 README 的表格。

### 3.2 文件所有权（防冲突的第一道防线）

| 路径 | 所有者 | 别人能做什么 |
| --- | --- | --- |
| `src/data/**` `src/geom/**` `src/eval/**` | A | 只读；需要改就在群里说 |
| `src/features/**` `src/fusion/**` | B | 只读；同上 |
| `src/model/rule_baseline.py` | A | 只读 |
| `src/model/mlp.py` | B | 只读 |
| `configs/**` | B | A 改之前说一声 |
| `src/common/schema.py` | 共享 | **改之前必须说一声**（两边都依赖它） |
| `docs/COLLAB.md` `README.md` | 共享 | 谁改谁负责知会对方 |
| `tests/**` | 共享 | 各测自己那层 |
| `reports/**` | 共享（A 主导） | B 只加自己实验的图 |
| `sandbox/**` | 各人 | 不设限，反正不进 git |

> 跨所有权改动**不是禁止**，是"先在群里说一句，改完让对方看一眼"。这条能省掉 80% 的冲突。

### 3.3 交接点

| 时刻 | 交接内容 | 形式 |
| --- | --- | --- |
| D1 晚 | A 交出 `tests/fixtures/` 合成样例（3 帧、10 条折线、含 GT ID） | 提交到 `main` |
| D2 晚 | **数据 schema 冻结**（§5.1），`load_split()` 可用 | `main` 上打 tag `schema-v1` |
| D5 | 规则基线跑通，指标口径确认 | 检查点 |
| D9 | 三种融合的指标表齐全 | 检查点 |

---

## 4. 主干模型：只有 main 一条分支

```
main  ← 唯一的分支。两个人都在这里提交。
```

### 4.1 为什么不用分支

两人、两周、没有线上版本，**冲突的概率远低于"项目做不完"的概率**。

个人分支在主流实践里本来就是反模式：分支活得越久，合并越难。它的唯一收益是"隔离没写完的代码"，而这个收益可以用纪律换掉。

代价（接受就行）：

| 代价 | 缓解办法 |
| --- | --- |
| 没写完的代码推上去，对方拉到就是坏的 | 只在能跑的时候推；调不动的东西放 `sandbox/<name>/` |
| 没有 review | 推完在群里喊一句，让对方看一眼 commit |
| 出问题只能按 commit 回滚 | 一次提交只做一件事，别 mega-commit |

**什么时候该重新考虑分支**，出现任意一条就上：

- 两人开始改**同一批文件**（比如一起调 `build_pairs.py` 的输出格式）
- 有人的改动要**几天才能跑通**，但另一个人需要 `main` 保持可用
- 想回滚一个改动，却发现它和别的改动混在一个大 commit 里

### 4.2 为什么不用"每人一个顶层文件夹"

代码按**职责**分目录（`src/data`、`src/model`…），**不按人分**。按人分有三个具体坏处：

- import 路径会变成 `song.src.data...` / `yu.src.data...`，两边代码没法互相调用
- 共同要用的东西（schema、config、指标函数）不知道放谁的目录
- 人一换，目录名就开始骗人

想要"个人地盘"，用 `sandbox/<name>/`：放草稿、一次性脚本、notebook、试错代码。

**唯一一条硬规矩：`src/` 不许 import `sandbox/` 里的东西。**

草稿写好了，把整理过的版本挪进 `src/`（按职责放），草稿本身留着或删掉都行。

### 4.3 个人计划书 / 进度书

`PLAN.md`（我要做什么）和 `PROGRESS.md`（我做了什么）放在**仓库根目录**。

`.gitignore` 里已经排除了它们，所以：

- `git status` 看不见它们，`git add .` 也不会加进去
- 只给自己看，不上传，不备份到 GitHub
- **永远不要 `git add -f PLAN.md`** —— 那是唯一能绕过 gitignore 把它塞进 main 的方式

想备份就单独开一个仓库，或者扔云盘。想让组员看，念给他听或者截图。

---

## 5. 接口约定（并行开发的命根子）

### 5.1 数据结构（schema v0，D2 用真实数据确认后升 v1）

**折线（一条候选）**

```python
Polyline = {
    "polyline_id": "s1094_f07_p03",   # 全局唯一：场景_帧_序号
    "scene":       "scene-1094",
    "frame_idx":   7,                 # 场景内帧序号，从 0 递增
    "timestamp_us": 1533151603547590,
    "source":      "map_perturbed" | "rgb",
    "pts":         np.ndarray,        # (N, 2) float32, 车辆坐标系, 米, x 前 y 左
    "conf":        float,             # 0~1；map_perturbed 恒为 1.0
    "gt_instance": str | None,        # GT 实例 ID；rgb 来源若无则 None，再由回填脚本填
}
```

**关联候选对**

```python
Pair = {
    "a": "s1094_f07_p03",
    "b": "s1094_f11_p02",
    "label": 0 | 1,           # 同实例 = 1
    "features": np.ndarray,   # (D,) float32，D 由 FEATURE_NAMES 决定
}
```

**特征名表**（`src/features/spec.py`，用于画图和写报告，顺序即列序）

```python
FEATURE_NAMES = [
    "dist_mean", "dist_min", "dist_max", "dist_hausdorff",
    "heading_diff_mean", "heading_diff_max",
    "overlap_len", "overlap_ratio",
    "endpoint_dist", "length_ratio", "curvature_diff",
    "delta_t", "range_m",              # range_m：到相机的平均距离，近场/远场
]
```

### 5.2 函数签名（冻结后只加不改）

```python
# src/data/dataset.py          A 负责
def load_split(split: str, root: Path) -> list[Polyline]:
    """split ∈ {"train","val","test"}；返回该 split 全部场景的候选折线。"""

def to_world(pl: Polyline, pose: Pose) -> np.ndarray:
    """车辆坐标 (N,2) → 世界坐标 (N,2)。pose 给 yaw 与平移。

# src/data/pairs.py            A 负责
def build_pairs(polys: list[Polyline], gate_m: float) -> list[Pair]:
    """仅生成空间上可能相关的候选对（含标签）。gate_m 来自 config。"""

# src/features/compute.py      B 负责
def extract(pair: Pair, polys_by_id: dict) -> np.ndarray:
    """返回 (D,)，顺序与 FEATURE_NAMES 一致。"""

# src/model/rule_baseline.py   A 负责
def predict_pairs(pairs: list[Pair], d_thr: float, theta_thr_deg: float) -> np.ndarray:
    """返回 (len(pairs),) 的 0/1。"""

# src/model/mlp.py             B 负责
class AssocMLP:
    def fit(self, X, y, **kw) -> "AssocMLP": ...
    def predict_proba(self, X) -> np.ndarray: ...

# src/fusion/cluster.py        B 负责
def cluster(pairs: list[Pair], probs: np.ndarray, thr: float) -> list[list[str]]:
    """并查集；返回实例 → polyline_id 列表。"""

# src/fusion/merge.py          B 负责
def merge(instances, polys_by_id, mode: str) -> list[Polyline]:
    """mode ∈ {"direct","rule","model"}；输出折线带 provenance 列表。"""

# src/eval/metrics.py          A 负责
def eval_association(pred_labels, gt_labels) -> dict:
    """{'precision','recall','f1','wrong_merge_rate','n_pairs'}"""

def eval_map(fused: list[Polyline], gt_map: list[Polyline], lat_tol: float) -> dict:
    """{'coverage','duplicate_len_m','lat_err_mean','lat_err_median','lat_err_p95'}"""
```

> **改动规则**：往 `Pair` 加字段 → 只加在末尾、给默认值 → 不需要全员同步。
> 改变已有字段含义 → 必须在群里说，并且当天改完。
> **`FEATURE_NAMES` 的顺序谁都不许动** —— 动了不报错，只是模型输入整体错位。

### 5.3 数据目录（不进 git）

```
data/
├── raw/                    # 课程包原始内容（解压后原样）
├── meta/
│   ├── scenes.json         # split → 场景列表
│   └── calib.json
├── candidates/
│   ├── map_perturbed/      # 基础数据：官方地图裁切 + 扰动
│   └── rgb/                # 加分数据：真实图像提取，含误检漏检
└── gt/
    └── map_lines.json      # 官方地图分隔线（世界坐标）
```

---

## 6. 提交与推送

### 6.1 提交信息

```
<type>: <一句话，中文可以>

feat:   新功能
fix:    修 bug
exp:    实验（改参数/特征，不改接口）
docs:   文档
test:   测试
chore:  杂活（gitignore、依赖）
```

例：`feat: add hausdorff distance feature`、`exp: mlp hidden 32->16, val F1 0.81->0.84`

**一次提交只做一件事。** 不要"今天写完了"这种 mega-commit —— 出问题时没法回退。

### 6.2 推送前自检

- [ ] `python scripts/00_check_data.py --split val` 通过
- [ ] `python -m pytest tests/ -q` 通过
- [ ] 没有提交 `data/` `outputs/` 权重；没有用 `git add -f` 绕过 gitignore
- [ ] 改了指标口径或配置默认值 → 已在群里说过
- [ ] 新增/修改了图或指标 → 附一行结果数字（例：`val F1 0.83`）

### 6.3 推送流程

```bash
git pull --rebase     # 先同步
git push              # 再推
```

`git push` 被拒（`rejected - non-fast-forward`）= 对方在你之前推了。**再 `git pull --rebase` 一次**，冲突在本地解完再推。

**禁止 `git push --force`。** 那会抹掉对方的提交。

### 6.4 冲突处理

1. 冲突一定在**自己本地**解决，解完 commit 再推。
2. 冲突出现在 `configs/` 或 `docs/COLLAB.md` → 停下来在群里说一声，确认以谁为准。
3. 冲突出现在 `src/**` 的同一个函数 → 说明违反了 §3.2，解完之后复盘一句"这个文件以后归谁"。

> **注意**：git 只能发现"文本冲突"，发现不了"语义冲突"。
> 比如你改了 `Pair.features` 的顺序、对方改了读它的模型代码 —— 两处不冲突，合并得很干净，但模型输入全错位了，还不报错。
> 这种只能靠 §5.2 的契约冻结 + `tests/` + 群里说一句来防。

---

## 7. 里程碑（14 天）

| 天 | A（数据与评测） | B（模型与融合） | 共同 |
| --- | --- | --- | --- |
| D1 | 环境装好；数据解压到位；写 `tests/fixtures/` 合成样例 | 环境装好；按 fixture 写特征骨架 | 建骨架、定 COLLAB |
| D2 | 位姿变换验证（把折线投到官方地图上出图）；**schema 冻结** | 特征 v1 在 fixture 上跑通 | tag `schema-v1` |
| D3 | 规则基线 + 三组指标实现 | 特征 v1 在真实数据上跑通，看分布 | — |
| D4 | 验证集网格搜阈值；出第一张指标表 | MLP 训练跑通，出第一版 P/R | 对齐指标口径 |
| D5 | 案例图工具（叠加可视化） | MLP 调参 | **检查点 1**：main 有可复现基线 |
| D6 | 重复覆盖长度 / 覆盖率指标打磨 | 自选改动 A/B 实验设计 | — |
| D7 | 错误合并案例分析（找相邻平行线难例） | 自选改动 A/B 跑完，出对照表 | — |
| D8 | 直接叠加 vs 规则融合的图与数字 | 三种融合实现 | — |
| D9 | 融合后指标表齐全 | 加分项实验搭起来 | **检查点 2**：三种融合可对比 |
| D10 | 加分项数据注入 / 真实候选跑通 | 加分项主实验 | — |
| D11 | 加分项指标与图 | 加分项分析撰写 | — |
| D12 | 案例定稿（1 对 + 1 错，带米制坐标） | 消融表定稿 | — |
| D13 | 测试集预测脚本 + 跑出 `predictions/test/` | 研究备忘录起草 | 交叉 review |
| D14 | 图示、命令、复现说明最终检查 | 备忘录定稿 | **提交** |

**时间不够时的取舍顺序**（从先砍到后砍）：加分项 → 自选改动的第二个变体 → 融合方式的分析深度。
**不能砍的**：三组指标、1 对 + 1 错案例、三种融合的对比、测试集预测。

---

## 8. 风险与对策

| 风险 | 症状 | 对策 |
| --- | --- | --- |
| 位姿/坐标系搞错 | 叠加图整体偏移、旋转 | D2 必须出"折线投到官方地图"的图人工确认；单位（米 vs 厘米）、手性（x 前 y 左）先小样本核对 |
| 关联退化成"距离阈值" | MLP 与规则基线几乎一样 | 检查特征是否都被归一化；加入 `range_m`、`overlap_ratio`、`curvature_diff` 这类规则基线用不到的信号；做 hard negative（相邻平行线）分析 |
| 负样本太简单，P 虚高 | P 0.99 但没有意义 | 用**空间门控后的候选对**报指标，并在报告里写明门控值；另外单独报"难例子集"（最近邻距离 < 1.5 m 且方向差 < 10°）上的 P/R |
| 错误合并率居高不下 | 相邻两条真线被并成一条 | 这是本题的正式难点，不要靠调阈值掩盖；用聚类层面的约束（一个实例在一帧内最多一条折线）来兜底 |
| 两人接口对不上 | D5 时大面积返工 | fixture 先行 + schema 早冻结 + §3.2 文件所有权 |
| 测试集泄漏 | val 调参调太狠 | val 选阈值/超参，test **只跑一次**；报告里写清哪个数字来自 val、哪个来自 test |

---

## 9. 计划书 / 进度书规则

两个文件，放在**仓库根目录**，**已 gitignore，只给自己看**：

| 文件 | 什么时候写 |
| --- | --- |
| `PLAN.md` | 每天开始前更新"今天要做什么"，可以细到 15 分钟粒度 |
| `PROGRESS.md` | 每天收工前 5 分钟写"做了什么 / 卡在哪 / 明天第一件事" |

要求（对自己，不是对评分）：

- 进度书里**记数字**，不只记"完成了"。例：`val: P=0.82 R=0.75 误合并=0.11，比昨天 R+0.05（加了 overlap_ratio）`
- 卡住超过 30 分钟就写进进度书，并在群里同步 —— 两周项目里，闷头卡半天是最贵的错误
- 进度书里记**场景号和折线 ID**（例：`scene-1094 f07 p03 与 f11 p02 误合并`），后面写备忘录和案例直接从这里抄

> 想让组员看你的笔记：念给他听、截图，或者单独开一个仓库。**不要 `git add -f`。**

---

## 10. 常用命令速查

```bash
git pull --rebase            # 开工第一件事 / 推之前再拉一次
git status                   # 推之前看自己改了哪些文件
git push                     # 被拒（非快进）就再 pull --rebase
git log --oneline -10        # 最近改了什么
git show <commit>            # 某次改动的细节
git add -p                   # 逐块挑选要提交的改动（mega-commit 的解药）
git switch -c tmp-try        # 想试危险操作时临时开一条分支，试完 git switch main && git branch -D tmp-try
```
