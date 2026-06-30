# 方法设计

## 研究问题

目标不是把一张 RGB 图风格化，也不是把每个 3D Gaussian 解释成笔触，而是利用多视图重建得到的三维外观与几何，在选定相机视角的二维画布上生成有限颜色、几何感知、可执行排序的彩色笔触。

## 1. 三维场景表示

### Baseline

采用 [Graphdeco-INRIA 官方 3D Gaussian Splatting](https://github.com/graphdeco-inria/gaussian-splatting)。它提供原论文参考实现、COLMAP 数据转换、训练、渲染和预训练模型，是最清晰的 baseline。

### Geometry-aware 主线

第一阶段采用 [DN-Splatter](https://maturk.github.io/dn-splatter/)。其核心是把 depth 与 normal priors 加入 3DGS 优化，使表面几何更适合后续边缘、方向和层次计算。

Normal-GS 的 normal-involved rendering 很有研究价值，但第一阶段更需要稳定的数据处理和直接的深度/法线接口。因此将 Normal-GS 放入后续对照实验，而不是主线依赖。

## 2. 多通道渲染

对每个选定相机，以相同分辨率和投影参数输出：

- **RGB**：颜色与有限调色板目标。
- **Depth**：优先使用沿相机光轴或射线的期望深度；必须固定定义并写入 metadata。
- **Normal**：geometry-aware 模型输出的渲染法线；若由 depth 反算，则标记为 derived normal，不能混作模型法线。
- **Alpha/Mask**：alpha accumulation 表示像素被 Gaussian 覆盖的程度；结合深度有效性形成有效 Mask。对象前景 mask 若来自数据集或分割模型，应单独保存来源。
- **Edge**：不是 3DGS 原生属性；由 RGB 梯度、Depth 不连续、Normal 夹角变化和 Mask 边界融合得到。

建议的重要性图为：

```text
I_geo = w_c E_rgb + w_d E_depth + w_n E_normal + w_m E_mask + w_s S
```

各项先在 Mask 内稳健归一化。深度梯度需考虑尺度，法线边缘使用相邻单位法线夹角，避免直接对可视化 PNG 求梯度。

## 3. 有限调色板

在有效 Mask 内进行感知颜色空间量化，调色板大小由实验配置控制。背景可单独处理，避免大量背景像素主导聚类。每个像素保留目标调色板颜色和量化 residual。

颜色层不直接决定全部顺序；还要结合遮挡关系、区域层级与几何重要性。

## 4. 绘画层分解

建议层级：

1. 画布底色与远背景；
2. 大面积低频色块；
3. 主体大形体与主要明暗；
4. 深度/法线决定的结构线和表面方向；
5. 局部高对比细节与高光。

Depth 用于前后层次和遮挡关系，Normal 用于笔触切向方向，Mask 限制有效区域，Edge 与几何重要性控制细节预算。

## 5. 候选笔触生成

笔触定义在画布坐标中，至少包含：

```text
id, layer, color, control_points, width, opacity,
region_id, depth_bin, orientation, expected_gain
```

候选来源包括区域主轴、结构边缘切线、法线投影形成的表面方向场、规则填充和 residual 高值区域。Gaussian 仅通过渲染通道影响候选，不建立 Gaussian-to-stroke 映射。

## 6. Residual-based stroke selection

维护目标抽象图 `T`、当前画布 `C_k` 和 residual `R_k`。对候选笔触 `s` 模拟局部覆盖，评价：

```text
score(s) =
  color_error_reduction
  + λ_geo geometry_coverage
  + λ_edge edge_alignment
  - λ_over overpaint
  - λ_len path_cost
  - λ_switch color_switch_cost
```

每次选择高收益候选并更新受影响区域。可先按层分配预算，再层内贪心；后续再研究 beam search 或批量选择。

## 7. Stroke sequence planning

[Ilinkin、Song 与 Kim 的工作](https://arxiv.org/abs/2210.07590)强调绘画“表演过程”：利用分割和深度，使对象轮廓/大形体较早出现，细节逐步填入。这里将其转化为：

1. 由 Mask、颜色区域和深度分箱建立 region hierarchy。
2. 先排序背景与大形体，再排序对象内部结构和细节。
3. 每个区域先选择稀疏但高结构收益的笔触，使形状快速可辨。
4. 随进度增加笔触密度，并转向 residual 较高的局部区域。
5. 在不破坏艺术层次的前提下，减少换色和空行程。

最终计划可以表示为有向无环约束：遮挡/绘画层约束是硬边，同层内再按收益、颜色和路径代价优化。此阶段仅生成二维 stroke order，不求机械臂关节轨迹。

## 8. Progressive drawing

按最终 stroke sequence 逐笔重放。默认关键帧：

- `progress_000.png`：空白画布；
- `progress_025.png`：完成前 25% 笔触；
- `progress_050.png`：完成前 50%；
- `progress_075.png`：完成前 75%；
- `progress_100.png`：完成全部笔触。

百分比按笔触数量定义，并额外记录累计长度、换色次数、各层完成度和 residual，避免只看最终图。可以同时输出逐笔帧，但不能省略上述五个进度节点。

## 9. 评估设计

- 图像：颜色误差、SSIM/感知误差（仅作为外观参考）。
- 几何：深度边缘覆盖、法线方向一致性、mask 越界率。
- 规划：笔触数、总长度、空行程、换色数、重复覆盖率。
- 过程：25%/50%/75% 中间帧的轮廓覆盖与区域可辨识度。
- 消融：去掉 depth、normal、层次顺序、residual selection 后分别比较。
