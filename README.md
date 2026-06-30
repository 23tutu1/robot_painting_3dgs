# Geometry-aware 3DGS 引导的机械臂彩色绘画规划

本项目研究如何从真实多视图重建出发，把 3D Gaussian Splatting（3DGS）提供的外观与几何信息转化为可排序、可分层、可渐进展示的彩色笔触计划。

当前阶段不接入真实机械臂，目标是完成：

```text
公开/官方多视图场景或预训练 3DGS
  → baseline 3DGS
  → geometry-aware 3DGS
  → RGB / Depth / Normal / Mask / Edge
  → 颜色抽象与几何重要性
  → 分层候选笔触
  → residual-based selection
  → stroke sequence planning
  → progressive robotic painting simulation
```

## 当前边界

- 输入必须来自真实多视图数据、COLMAP 场景或公开预训练 3DGS；不以普通单张图片、文生图或随机图代替。
- 当前只搭建工程结构和实施计划，不下载大型仓库、不训练模型、不生成 demo 数据。
- 复用成熟的 3DGS CUDA rasterizer，不从零实现完整渲染器。
- Gaussian 是场景表示，不与绘画笔触一一对应；笔触在渲染后的二维规划空间中生成和筛选。
- 当前输出二维绘画仿真与执行顺序，不包含 ROS、MoveIt、逆运动学或真实机械臂控制。

## 推荐技术路线

- **Baseline**：[Graphdeco-INRIA 官方 3DGS](https://github.com/graphdeco-inria/gaussian-splatting)，用于建立可复现的 RGB 新视角渲染基准。
- **Geometry-aware 主线**：[DN-Splatter](https://github.com/maturk/dn-splatter)，第一阶段优先于 Normal-GS。它围绕深度和法线先验提供较完整的训练、渲染与数据准备路径，和本项目所需的 Depth/Normal 通道直接匹配。
- **Normal-GS**：[Normal-GS 论文](https://arxiv.org/abs/2410.20593)作为后续对照或消融方向，用于研究 normal-involved rendering 对几何质量和笔触方向的影响，不作为首个工程主线。

## 无自采数据时如何启动

优先级如下：

1. 使用官方 3DGS 发布的预训练模型和对应场景，先验证固定相机视角的 RGB 渲染与目录接口。
2. 使用官方提供的 Tanks & Temples / Deep Blending COLMAP 数据，训练或复现实验时保持其真实多视图与相机位姿。
3. 为 DN-Splatter 选择其文档支持的公开 RGB-D 或多视图数据；需要深度/法线先验时严格按其预处理流程生成并记录来源。

预训练模型只适合先跑通渲染接口。要比较 baseline 与 geometry-aware 方法，应在同一公开多视图场景、相同相机划分和输出分辨率下重新训练或使用可比检查点。

## 目录

```text
configs/                 实验配置（后续添加）
data/
  public/                公开多视图数据或其软链接
  pretrained/            官方/公开检查点或其软链接
  my_capture/
    raw_video/
    raw_images/
    colmap/
    masks/
    monocular_depth/
    monocular_normal/
docs/                    方法、实施、采集与论文笔记
external/                外部仓库放置规则，不纳入本仓库源码
outputs/
  renders/               RGB/Depth/Normal/Mask/Edge
  painting/              笔触计划与渐进绘制帧
scripts/                 下载、检查、适配脚本（后续添加）
src/
  rendering/             多通道导出适配
  planning/              绘画规划
  simulation/            笔触仿真与渐进输出
```

详细阶段计划见 [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)，方法设计见 [docs/METHOD.md](docs/METHOD.md)。

## 环境与数据检查

只读检查 CUDA、数据来源 manifest、COLMAP 结构和预训练 3DGS checkpoint：

```powershell
python scripts/check_project.py
```

空数据目录会产生预期的警告，不会生成或下载任何数据。参数、退出码和 manifest 格式见 [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md)。

Linux 云 GPU 迁移与三个核心命令见 [docs/CLOUD_MIGRATION.md](docs/CLOUD_MIGRATION.md)。

## 结果约定

每个场景、视角和实验均保留配置与相机信息。渐进绘制至少输出：

```text
progress_000.png
progress_025.png
progress_050.png
progress_075.png
progress_100.png
```

这些帧按已执行笔触数占总笔触数的比例生成；`progress_000` 是空白画布，`progress_100` 是完整模拟结果。
