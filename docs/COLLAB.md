# 协作约定（COLLAB）

> 本文件是**唯一**的协作规则来源。有歧义、有分歧，改这里，然后 PR。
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
| 主分支 | `main` —— 只放**能跑通的代码 + 团队共享文档** |
| 个人分支 | `feat/<name>` 代码；`log/<name>` 个人计划书/进度书 |
| 交付 | 代码 + 运行命令 + 验证指标 + 测试预测 + 地图图示 + 一页备忘录 |

**三条铁律**

1. `main` 上的每个提交都必须能跑：`python scripts/00_check_data.py --split val` 不报错。
2. 不往 `main` 直接 push。一律走 PR，另一人 review 后 squash merge。
3. 数据、权重、中间产物不进 git（`.gitignore` 已经写好，别用 `git add -f` 绕过）。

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

### 3.2 文件所有权（防合并冲突的第一道防线）

| 路径 | 所有者 | 别人能做什么 |
| --- | --- | --- |
| `src/data/**` `src/geom/**` `src/eval/**` | A | 只读；需要改就发 issue / 提 PR 给 A |
| `src/features/**` `src/fusion/**` | B | 只读；同上 |
| `src/model/rule_baseline.py` | A | 只读 |
| `src/model/mlp.py` | B | 只读 |
| `configs/**` | B | A 提 PR 改 |
| `docs/COLLAB.md` `README.md` | 共享 | 谁改谁 PR，另一人 approve |
| `tests/**` | 共享 | 各测自己那层 |
| `reports/**` | 共享（A 主导） | B 只加自己实验的图 |

> 跨所有权改动**不是禁止**，是"必须走 PR + 对方 review"。这条能省掉 80% 的合并冲突。

### 3.3 交接点

| 时刻 | 交接内容 | 形式 |
| --- | --- | --- |
| D1 晚 | A 交出 `tests/fixtures/` 合成样例（3 帧、10 条折线、含 GT ID） | 提交到 `main` |
| D2 晚 | **数据 schema 冻结**（§5.1），`load_split()` 可用 | `main` 上打 tag `schema-v1` |
| D5 | 规则基线跑通，指标口径确认 | 检查点 PR |
| D9 | 三种融合的指标表齐全 | 检查点 PR |

---

## 4. 分支模型

```
main                     ← 只放可运行代码 + 团队共享文档
 ├── feat/<name>         ← 每人长期开发分支，PR 回 main
 └── log/<name>          ← 个人计划书 / 进度书，永久不合并
```

### 4.1 规则

| 分支 | 命名 | 生命周期 | 能否进 main |
| --- | --- | --- | --- |
| `main` | — | 永久 | — |
| `feat/songrui`、`feat/<组员>` | `feat/<拼音或英文名>` | 全程，可反复提交 | ✅ 只通过 PR |
| `log/songrui`、`log/<组员>` | `log/<name>`（**孤立分支**） | 全程 | ❌ **永不合并** |
| `fix/<简短描述>` | 临时 | 修完即删 | ✅ 通过 PR |

- 小改动（改个阈值、修个 typo）也走 `feat/<name>` 提交，再 PR。**不要**为每个小改动开新分支，两人项目会乱。
- `feat/<name>` 合并后不要删，继续用；只是合并时把 main merge 回来一次（`git merge main`），别 rebase 已推送的历史。

### 4.2 个人计划书 / 进度书怎么"只在自己分支、不进 main"

这是本仓库的正式约定（不是变通）：

**做法：单独一条**孤立分支** `log/<name>`（与 main 无共同历史、只含笔记），物理上放在另一个工作目录（git worktree）。**

```bash
# 一次性创建（在仓库根目录执行）。--orphan 很关键：分支里只有笔记，没有代码
git worktree add --orphan -b log/<name> ../fsvmc-notes-<name>

# 之后每天都在这个目录里写计划书和进度书
cd ../fsvmc-notes-<name>
#   docs/PLAN-<name>.md      我要做什么
#   docs/PROGRESS-<name>.md  我做了什么
git add . && git commit -m "log: 2026-12-11 进度" && git push -u origin log/<name>
```

组员的一次性命令（把 `songrui` 换成自己的名字）：

```bash
cd <仓库路径>
git worktree add --orphan -b log/<组员> ../fsvmc-notes-<组员>
```

> 为什么要 `--orphan`：普通 `git worktree add -b log/x` 会把整个代码库也 checkout 到笔记目录里，你在那个目录改代码就会提交到 `log/x` 分支上 —— 一个很难发现的坑。孤立分支目录里只有两个 md 文件，改代码必须回主仓库。

为什么用 worktree 而不是切分支：

- 主目录永远停在 `feat/<name>`，**写日志不用切分支、不用 stash**，不会把没写完的代码带进日志提交。
- 想手滑把日志提交到 `feat` 都做不到 —— 那个目录里根本没有这些文件。
- `log/<name>` 分支永远不 PR，`main` 里就永远没有它。

**如果不想用 worktree**（少一个目录，但每次要切分支）：

```bash
git checkout log/songrui
# 写文件
git add . && git commit -m "log: ..." && git push
git checkout feat/songrui
```

这个方式的风险是：切分支前忘了提交代码 → `checkout` 报错或把改动带走。**新手更推荐 worktree。**

**为什么两条分支都要有 `docs/` 前缀 + 名字**：两人各写 `<name>.md` 而不是共用一个 `PROGRESS.md`。即使哪天真的合并，也是两个不同文件、零冲突；共用文件则每行都要打架。

**禁止**：把 `docs/PROGRESS-*.md`、`docs/PLAN-*.md` 提交到 `feat/<name>` 或 `main`。如果你已经在 `feat` 上不小心提交了：

```bash
git switch feat/songrui
git rm --cached docs/PROGRESS-songrui.md docs/PLAN-songrui.md   # 只取消跟踪，文件还在
git commit -m "chore: 移出个人笔记"
```
然后把文件挪到 worktree 目录里重新提交到 `log/songrui`。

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
> 改变已有字段含义 → 必须在 PR 里 @ 对方，并且当天合完。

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

## 6. 提交与 PR

### 6.1 提交信息

```
<type>: <一句话，中文可以>

feat:   新功能
fix:    修 bug
exp:    实验（改动/参数，不改接口）
docs:   文档
test:   测试
chore:  杂活（gitignore、依赖）
log:    【仅 log/<name> 分支】进度书/计划书
```

例：`feat: add hausdorff distance feature`、`exp: mlp hidden 32->16, val F1 0.81->0.84`

**一次提交只做一件事。** 不要"今天写完了"这种 mega-commit —— 出问题时没法回退，也没法 review。

### 6.2 PR 检查清单（抄进 PR 描述）

- [ ] `python scripts/00_check_data.py --split val` 通过
- [ ] `python -m pytest tests/ -q` 通过
- [ ] 没提交 `data/` `outputs/` 权重，没提交 `docs/PLAN-*` `docs/PROGRESS-*`
- [ ] 改了指标口径/配置默认值 → 已在 PR 里说明并 @ 对方
- [ ] 新增/修改了图或指标 → 附一行结果数字（例：`val F1 0.83`）

### 6.3 合并方式

- 用 **squash merge**（GitHub PR 页面的 "Squash and merge"），`main` 历史保持一条线。
- 合并后两人都执行：`git checkout feat/<name> && git merge main`，把 main 拉回自己分支。
- 谁合并谁负责确认 `main` 仍能跑。

### 6.4 冲突处理

1. 先 `git merge main` 到自己分支，在**自己分支上**解冲突，不要反向。
2. 冲突出现在 `configs/` 或 `docs/COLLAB.md` → 停下来在群里说一声，确认以谁为准再解。
3. 冲突出现在 `src/**` 的同一个函数 → 说明违反了 §3.2，解完之后在群里复盘一句"这个文件以后归谁"。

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
| 两人接口对不上 | D5 合并时大面积冲突 | fixture 先行 + schema 早冻结 + §3.2 文件所有权 |
| 测试集泄漏 | val 调参调太狠 | val 选阈值/超参，test **只跑一次**；报告里写清哪个数字来自 val、哪个来自 test |

---

## 9. 计划书 / 进度书规则

两条分支、两个文件、各写各的：

| 文件 | 位置 | 什么时候写 |
| --- | --- | --- |
| `docs/PLAN-<name>.md` | `log/<name>` 分支 | 每天开始前更新"今天要做什么"，可以写得很细（任务拆到 15 分钟粒度都行） |
| `docs/PROGRESS-<name>.md` | `log/<name>` 分支 | 每天结束后写"做了什么 / 卡在哪 / 明天第一件事" |

要求（对自己，不是对评分）：

- 进度书里**记数字**，不只记"完成了"。例：`val: P=0.82 R=0.75 误合并=0.11，比昨天 R+0.05（加了 overlap_ratio）`。
- 卡住超过 30 分钟就写进进度书，并在群里同步 —— 两周项目里，闷头卡半天是最贵的错误。
- 进度书里记**场景号和折线 ID**（例：`scene-1094 f07 p03 与 f11 p02 误合并`），后面写备忘录和案例直接从这里抄。

---

## 10. 常用命令速查

```bash
git switch -c feat/songrui            # 首次建个人分支
git merge main                        # 把 main 拉回自己分支
git worktree add -b log/songrui ../fsvmc-notes-songrui   # 个人笔记工作目录
git worktree list                     # 看当前有哪些工作目录
git branch -a                         # 看所有分支
git log --oneline --graph --all -20   # 看分支图
```
