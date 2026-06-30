# 论文与开源实现笔记

## 3D Gaussian Splatting

- 论文：Kerbl et al., *3D Gaussian Splatting for Real-Time Radiance Field Rendering*, SIGGRAPH 2023。
- 参考实现：[graphdeco-inria/gaussian-splatting](https://github.com/graphdeco-inria/gaussian-splatting)。
- 本项目用途：baseline、COLMAP 数据入口、相机模型、RGB 渲染与预训练场景。
- 注意：官方 baseline 主要面向新视角 RGB 合成；Depth/Normal 的统一导出需要适配或由 geometry-aware 分支提供。

## DN-Splatter

- 论文：Turkulainen et al., *DN-Splatter: Depth and Normal Priors for Gaussian Splatting and Meshing*, WACV 2025。
- 项目页：[DN-Splatter](https://maturk.github.io/dn-splatter/)。
- 代码：[maturk/dn-splatter](https://github.com/maturk/dn-splatter)。
- 关键点：将深度和法线先验用于 3DGS；支持深度损失、单目或深度导出的法线监督，并关注几何/网格质量。
- 本项目用途：geometry-aware 主线，提供对绘画规划有意义的 Depth/Normal。
- 风险：先验模型可能带来尺度和局部偏差；必须区分传感器深度、单目深度、渲染深度和 depth-derived normal。

## Normal-GS

- 论文：*Normal-GS: 3D Gaussian Splatting with Normal-Involved Rendering*，[arXiv:2410.20593](https://arxiv.org/abs/2410.20593)。
- 关键点：让法线参与渲染过程，缓解法线正则与颜色渲染之间的脱节。
- 本项目用途：第二阶段对照/消融，关注法线连续性是否改善方向性笔触和结构边缘。
- 当前决策：不作为首条工程主线；先用 DN-Splatter 跑通数据、监督、多通道输出和规划接口，再评估替换成本。

## Stroke-based robotic drawing planning

- 论文：Ilinkin, Song, Kim, *Stroke-based Rendering and Planning for Robotic Performance of Artistic Drawing*，[arXiv:2210.07590](https://arxiv.org/abs/2210.07590)。
- 核心启发：最终图像质量之外，绘制顺序本身也是艺术表现；利用分割与深度，让整体形状先被感知、局部细节随后出现。
- 本项目迁移：
  - 论文中的单图分割/深度由 3DGS 多视图一致的 Mask/Depth/Normal 替代或增强；
  - 使用区域层次和深度层次建立顺序约束；
  - 先画高结构收益笔触，再按 residual 填充；
  - 将换色、空行程和覆盖关系作为排序代价；
  - 保留 `progress_000` 到 `progress_100` 的过程证据。
- 当前不迁移：双臂协调、IK、碰撞检测、真实工具更换和机器人控制。

## 待验证问题

1. DN-Splatter 在选定公开数据上的 depth 定义、尺度与导出 API。
2. renderer 输出的 alpha、expected depth 与 median depth 中哪一种更适合区域排序。
3. Normal 的坐标系转换和面向相机一致性。
4. 几何重要性权重是否应随绘画层和进度变化。
5. “整体先出现”的过程指标如何设计用户研究或代理指标。
6. Normal-GS 与 DN-Splatter 在相同相机、数据和预算下的公平比较方案。

## 阅读记录规范

后续每篇论文应记录：问题、输入数据、核心方法、可用代码、许可证、输出通道、训练成本、与本项目接口、可复现实验和已知限制。论文结论与本项目推断分开书写。
