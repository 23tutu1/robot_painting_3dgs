# 多视图数据采集与 COLMAP 准备

本文用于后续自采数据；当前阶段应使用官方/公开真实多视图场景或预训练模型。

## 当前无自采数据

推荐按以下顺序启动：

1. 从 [Graphdeco-INRIA 官方 3DGS 仓库](https://github.com/graphdeco-inria/gaussian-splatting)列出的预训练模型中选一个小场景，验证 checkpoint、相机和 RGB 渲染接口。
2. 需要运行 baseline 时，使用官方列出的 Tanks & Temples / Deep Blending COLMAP 数据，避免自行猜测位姿格式。
3. 进入几何增强阶段时，选择 [DN-Splatter](https://github.com/maturk/dn-splatter)明确支持的数据格式；优先选择有真实深度的公开 RGB-D 场景，或按其流程生成并记录单目 depth/normal priors。

不要从互联网随意取一张图片，也不要生成伪多视图。每个场景应建立 `dataset_manifest.json`，至少记录来源、许可、下载日期、校验值、场景名称、图像数量、相机格式、深度来源与法线来源。

## 自采前准备

- 优先使用支持锁定曝光、白平衡、焦距和对焦的相机。
- 清洁镜头，关闭美颜、HDR 合成、数字防抖裁切和会改变内参的动态变焦。
- 目标物体保持静止；光照保持恒定，避免移动阴影和频闪。
- 纹理不足、镜面、透明区域会使 COLMAP 匹配困难；可改善环境漫反射与背景纹理，但不要改变研究对象外观。
- 在画面中保留稳定背景特征，避免目标占满每一帧。

## 拍摄轨迹

1. 围绕对象完成一圈或多圈连续拍摄，相邻视角保持约 70%–90% 视觉重叠。
2. 保持缓慢、稳定运动，避免运动模糊；同时覆盖水平、略俯视和略仰视角度。
3. 保证目标各侧面被多次看到，不只走单一平面圆周。
4. 焦距固定，不使用数码变焦；尽量保持目标大小适中。
5. 在轨迹交汇处重复观察部分区域，帮助闭环匹配。
6. 对小物体可规划两到三圈不同高度的环绕；具体帧数根据纹理、分辨率和显存再定，不把固定帧数当作质量保证。

## 视频抽帧

- 保留原视频，不覆盖：`data/my_capture/raw_video/`。
- 抽帧到 `data/my_capture/raw_images/`，文件名采用固定宽度递增编号。
- 先按时间间隔抽取，再剔除模糊、重复、曝光突变和目标移动帧。
- 抽帧密度应确保相邻图有足够重叠，又避免大量近重复图拖慢 COLMAP。
- 不对抽帧图做非等比缩放；若统一缩放，记录原始尺寸与缩放比例。
- 对固定焦距视频，COLMAP 可优先尝试 single-camera 假设；若设备在录制中改变焦距，则不能强行共享同一内参。

## COLMAP 流程

建议保留标准结构：

```text
data/my_capture/
  raw_video/
  raw_images/
  colmap/
    database.db
    sparse/
      0/
        cameras.bin
        images.bin
        points3D.bin
    dense/
  masks/
  monocular_depth/
  monocular_normal/
```

执行阶段：

1. `feature_extractor`：提取特征，选择符合相机实际情况的相机模型。
2. `sequential_matcher`：视频帧优先；照片集合可用 exhaustive 或 vocab-tree matcher。
3. `mapper`：完成增量 SfM。
4. `image_undistorter`：按 3DGS 训练格式生成无畸变图像和相机。
5. 使用 COLMAP 的 model analyzer 或 GUI 检查注册率、重投影误差、相机轨迹和稀疏点云。
6. 将数据转换为官方 3DGS 所需布局；转换前备份原始 COLMAP 模型。

## 质量门槛

- 大多数有效图像已注册；未注册帧不是连续的大段视角。
- 相机轨迹平滑且围绕目标，不出现明显飞点或孤立相机。
- 稀疏点云覆盖目标主要表面，重投影误差无明显异常。
- 图像之间曝光和白平衡基本一致。
- 训练/验证视角提前划分并固定。

若质量不达标，应先修正采集、抽帧或匹配，不直接依靠 3DGS 掩盖位姿问题。

## Mask、Depth 与 Normal

- `masks/` 保存前景或有效区域，必须与无畸变训练图像对齐。
- `monocular_depth/` 和 `monocular_normal/` 是辅助先验，不等同于真实传感器深度。
- 所有先验都记录模型、权重版本、输入尺寸、归一化和坐标系。
- 若采集设备提供可靠 RGB-D，应保留标定、深度尺度、RGB-depth 对齐方法和无效值规则。
