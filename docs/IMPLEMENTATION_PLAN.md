# 实施计划

## 目标与验收原则

第一阶段交付一条可复现但不连接真实机械臂的链路：

```text
真实公开多视图/预训练场景
→ 3DGS 多通道渲染
→ 几何感知的彩色笔触规划
→ 有明确顺序的渐进绘画仿真
```

任何结果必须能追溯到场景、检查点、相机、配置和代码版本。不得用生成图或单图滤镜结果填补缺失的 3DGS 输出。

## 阶段 0：环境与数据清单

1. 记录 GPU、驱动、CUDA、Python 与操作系统。
2. 编写小型下载清单和校验脚本，但由用户明确执行下载。
3. 在 `data/public/` 或 `data/pretrained/` 保存数据，或保存指向外部磁盘的链接。
4. 每份数据记录来源 URL、许可、校验值、场景名、相机格式和是否包含检查点。

验收：数据目录不是人工伪造图；场景包含多视图图像和位姿，或包含可验证来源的预训练 3DGS 与相机。

## 阶段 1：Baseline 3DGS

采用 [Graphdeco-INRIA 官方实现](https://github.com/graphdeco-inria/gaussian-splatting)作为论文 baseline。先使用官方预训练模型验证加载和 RGB 渲染，再用公开 COLMAP 场景完成可复现实验。

计划输出：

- 固定评估视角的 RGB；
- alpha/accumulation（需要对 rasterizer 做最小适配时单独维护补丁）；
- 相机内外参与渲染分辨率；
- checkpoint、迭代数和运行配置。

验收：相同 checkpoint 与相机能重复得到一致的 RGB，且不修改官方核心算法。

## 阶段 2：Geometry-aware 3DGS

第一主线采用 [DN-Splatter](https://github.com/maturk/dn-splatter)：

- 方法明确引入 depth 与 normal priors；
- 已提供深度损失、法线监督和相关数据处理选项；
- 输出需求和本项目的 Depth/Normal 几何重要性计算直接对应；
- 基于 Nerfstudio 生态，数据解析、渲染与导出更适合快速建立研究原型。

[Normal-GS](https://arxiv.org/abs/2410.20593)强调 normal-involved rendering，适合作为第二阶段对照：比较法线参与着色后，边缘稳定性、法线连续性和方向笔触是否改善。首阶段不选它作为主线，是为了先降低代码整合与多通道导出风险，而不是否定其方法价值。

验收：同一评估相机导出对齐的 RGB、Depth、Normal 和有效性 Mask；记录深度单位/尺度及法线坐标系。

## 阶段 3：统一多通道导出

为不同后端定义同一 scene-view manifest：

```text
outputs/renders/<scene>/<method>/<view_id>/
  rgb.png
  depth.npy
  depth_vis.png
  normal.npy
  normal_vis.png
  alpha.npy
  mask.png
  edge.png
  camera.json
  metadata.json
```

- `rgb.png`：颜色渲染。
- `depth.npy`：浮点深度真值；可视化图不参与数值计算。
- `normal.npy`：三通道浮点单位法线；元数据注明 world 或 camera 坐标系。
- `alpha.npy`：累积不透明度。
- `mask.png`：由 alpha 阈值、深度有效性和可选前景掩膜组合得到。
- `edge.png`：融合 RGB 边缘、深度不连续和法线不连续得到。

验收：所有通道像素级对齐；无效深度和法线有明确掩膜；数值数组与可视化文件分离。

## 阶段 4：二维几何感知绘画规划

1. 在 Mask 内进行有限调色板量化。
2. 由颜色边缘、深度梯度、法线梯度、显著性和 mask 边界构成几何重要性图。
3. 分成背景、大形体、结构边缘、局部细节和高光等绘画层。
4. 在二维画布生成曲线/带宽笔触候选，而不是把 Gaussian 直接映射成 stroke。
5. 用当前画布与目标抽象图的 residual 评价候选收益，并加入几何覆盖、重复覆盖和长度正则。
6. 选择笔触后局部更新 residual，直到达到预算或改善阈值。

验收：关闭 Depth/Normal 后退化为外观基线；开启几何项后，结构边界与表面方向的覆盖可量化改善。

## 阶段 5：Stroke sequence planning

参考 [Stroke-based Rendering and Planning for Robotic Performance of Artistic Drawing](https://arxiv.org/abs/2210.07590) 的核心思想：分割对象、利用深度组织层次，并让大形体尽早可辨、细节逐步出现。

本项目的改造方案：

- 用 3DGS 的 Depth/Normal/Mask 替代单图估计结果；
- 先按背景与前景、对象/区域、绘画层建立层次；
- 每层先安排能快速表达轮廓与主方向的高收益笔触，再填充内部和细节；
- 同一层内以 residual gain 为主，兼顾换色次数、空行程、笔触连续性和颜料覆盖关系；
- 输出抽象的二维 stroke plan；真实机器人运动学留到后续阶段。

验收：任意中间比例都能观察到“整体先出现、细节后完善”，且顺序日志可重放。

## 阶段 6：渐进绘制输出

执行有序笔触列表并保存：

```text
progress_000.png
progress_025.png
progress_050.png
progress_075.png
progress_100.png
strokes.json
progress_manifest.json
```

以累计执行笔触数达到 `0%、25%、50%、75%、100%` 为默认切点；同时在 manifest 中记录实际笔触索引、累计路径长度、换色次数和 residual。后续可附加逐笔帧和视频，但五个关键帧是必选交付物。

## 阶段 7：实验与消融

- baseline 3DGS 与 DN-Splatter 的 RGB/几何质量；
- RGB-only 与 RGB+Depth+Normal 规划；
- 无序/贪心顺序与层次化 artistic sequence；
- 不同调色板大小、笔触预算和几何权重；
- 指标：颜色误差、边缘覆盖、几何边界一致性、笔触数、总路径、换色数和中间帧可辨识度。

## 开源与自研边界

| 部分 | 来源 |
|---|---|
| COLMAP 位姿与稀疏重建 | COLMAP 开源工具 |
| baseline 训练/渲染 | Graphdeco-INRIA 官方 3DGS |
| 深度/法线监督 3DGS | DN-Splatter |
| 可选 Normal-GS 对照 | 论文/官方公开实现可用时集成 |
| 单目先验模型 | DN-Splatter 推荐的开源依赖，记录模型与许可 |
| 通道统一、manifest、质量检查 | 本项目实现 |
| 调色板、重要性图、分层 | 本项目实现 |
| 候选笔触与 residual selection | 本项目实现 |
| stroke sequence 与渐进仿真 | 本项目实现 |
| ROS/MoveIt/机械臂控制 | 当前不实现 |

## 下一项建议任务

先编写“数据与环境审计工具”：只检查 GPU/CUDA、目录、数据来源 manifest、COLMAP 文件和 checkpoint 完整性；再由用户选择并下载一个官方预训练场景。此步骤小、可验证，也不会触发训练。
