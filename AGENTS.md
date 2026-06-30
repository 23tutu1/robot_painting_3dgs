# 项目说明：Geometry-aware 3DGS 引导的机械臂彩色绘画规划

你正在帮助我开发一个科研原型项目，主题是：

**基于几何增强 3D Gaussian Splatting 的机械臂彩色绘画规划方法。**

本项目不是普通图片转绘画，也不是直接从一张 RGB 图生成笔触。
本项目需要从 3DGS / 几何增强 3DGS 阶段开始，将三维重建和渲染得到的几何信息用于机械臂绘画规划。

---

# 0. 当前实际情况

当前我还没有自己采集的多视图图像。

因此当前阶段不能训练我的真实场景 3DGS，但项目仍然需要从 3DGS 开始搭建。

当前允许使用：

- 官方 3D Gaussian Splatting 的开源代码
- 官方或公开的 sample scene / pretrained model
- 公开多视图数据集
- DN-Splatter / Normal-GS 等开源实现或论文思路

当前不允许使用：

- 随机生成的 synthetic demo 图冒充 3DGS 结果
- 普通单张图片冒充 3DGS 输入
- 文生图作为输入
- 普通图片滤镜式绘画

也就是说：

如果没有我的自采多视图数据，可以先使用开源 3DGS 样例数据或预训练模型跑通工程；
后续我采集自己的多视图图像后，再替换为自己的数据。

---

# 1. 总体目标

项目总流程为：

开源 3DGS 样例数据 / 之后自采多视图图像  
→ COLMAP / 相机位姿  
→ Baseline 3D Gaussian Splatting  
→ 几何增强 3DGS，例如 DN-Splatter / Normal-GS 思路  
→ 多通道渲染输出 RGB / Depth / Normal / Mask / Edge  
→ 有限调色板颜色抽象  
→ 几何重要性图  
→ 绘画层分解  
→ 候选彩色笔触生成  
→ residual-based stroke selection  
→ 绘制顺序规划  
→ 模拟机械臂彩色绘制结果

当前第一阶段不接真实机械臂，只完成：

**geometry-aware 3DGS / sample 3DGS scene → multi-pass rendering → robotic painting simulation**

---

# 2. 数据阶段说明

## 2.1 当前阶段数据来源

因为我现在没有自采多视图数据，所以当前阶段优先使用：

1. 官方 3DGS sample scene 或 pretrained model；
2. DN-Splatter 提供或支持的数据格式；
3. 公开多视图数据集。

Codex 不能自动编造数据。
Codex 不能生成假 demo 图代替 3DGS。
Codex 可以帮我写下载、整理、检查数据结构的脚本。

## 2.2 未来自采数据来源

后续我会自己准备：

- 围绕目标物体拍摄的视频；
- 从视频中抽帧得到多视图图像；
- 使用 COLMAP 估计相机位姿；
- 训练 baseline 3DGS；
- 训练或集成 geometry-aware 3DGS。

未来自采数据目录建议为：

```text
data/
  my_capture/
    raw_video/
    raw_images/
    colmap/
    masks/
    monocular_depth/
    monocular_normal/