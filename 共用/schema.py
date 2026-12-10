"""共享数据结构。

两个人都会 import 这个文件。**改之前必须先在群里说一声。**
规则：字段只能往末尾加，并且给默认值；不要改名、不要删字段。
加完字段后跑 `python -m pytest tests/` 确认没把别人的代码弄坏。
"""

from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

#: 关联模型的输入特征，顺序固定。改顺序 = 已训练的权重全部作废。
FEATURE_NAMES: List[str] = [
    "dist_mean",          # 两条折线采样点之间的平均距离（米）
    "dist_min",           # 最小距离（米）
    "dist_max",           # 最大距离（米）
    "dist_hausdorff",     # 双向 Hausdorff 距离（米）
    "heading_diff_mean",  # 平均方向差（度，0–90）
    "heading_diff_max",   # 最大方向差（度）
    "overlap_len",        # 投影重叠长度（米）
    "overlap_ratio",      # 重叠长度 / 较短折线长度
    "endpoint_dist",      # 四条端点组合里的最小距离（米）
    "length_ratio",       # 短折线长度 / 长折线长度
    "curvature_diff",     # 平均曲率差的绝对值
    "delta_t",            # 两帧时间差（秒）
    "range_m",            # 该观测到自车的距离（米）
]


@dataclass
class Polyline:
    """一帧里的一条候选折线（米制，世界坐标）。"""

    polyline_id: str                 # 全局唯一，例如 "scene-1094_f0012_L03"
    scene: str                       # 场景名
    frame_idx: int                   # 帧序号（从 0 开始）
    timestamp_us: int                # 时间戳（微秒）
    source: str                      # "map" = 官方地图裁切扰动；"image" = 真实图像提取
    pts: np.ndarray                  # (N, 2) 世界坐标，单位米，按行驶方向排序
    conf: float = 1.0                # 置信度，地图裁切给 1.0
    gt_instance: Optional[str] = None  # 真值实例 ID；没有真值时是 None


@dataclass
class Pair:
    """一对待判断的候选折线。"""

    a: Polyline
    b: Polyline
    label: Optional[int] = None      # 1 = 同一实例，0 = 不同实例，None = 无真值
    features: Optional[np.ndarray] = None  # 长度 13，顺序见 FEATURE_NAMES

    def __post_init__(self) -> None:
        if self.features is not None and len(self.features) != len(FEATURE_NAMES):
            raise ValueError(
                f"特征维度是 {len(self.features)}，应该等于 {len(FEATURE_NAMES)}"
            )
