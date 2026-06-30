# 环境与数据完整性检查工具

`scripts/check_project.py` 是只读审计工具，不下载数据、不修改数据、不调用训练。

## 使用

在项目根目录运行：

```powershell
python scripts/check_project.py
```

默认检查：

- `nvidia-smi` 能否识别 NVIDIA GPU 和驱动；
- `nvcc` 能否识别 CUDA Toolkit；
- 若已安装 PyTorch，其 CUDA 是否可用；
- `data/public/` 下的 `dataset_manifest.json` 或 `manifest.json`；
- `data/my_capture/colmap/` 下完整的 COLMAP binary/text sparse model；
- `data/pretrained/` 下官方 3DGS 风格的 checkpoint。

当前数据目录为空时，manifest、COLMAP 和 checkpoint 会报告 `WARN`，这符合项目尚未下载数据的状态。

## 输出与退出码

结果等级：

- `PASS`：检查通过；
- `INFO`：补充信息，不影响通过；
- `WARN`：当前缺失或无法确认，但不一定是错误；
- `ERROR`：已有内容不完整、格式错误或引用路径不存在。

默认仅出现 `ERROR` 时返回退出码 1。使用严格模式后，`WARN` 也返回 1：

```powershell
python scripts/check_project.py --strict
```

机器可读输出：

```powershell
python scripts/check_project.py --json
```

检查外部目录：

```bash
python scripts/check_project.py \
  --public-data data/public/scene \
  --colmap data/my_capture/colmap \
  --pretrained data/pretrained
```

所有路径参数只会被读取。

## Dataset manifest

真实数据场景中使用 `dataset_manifest.json`。模板位于 `data/public/dataset_manifest.example.json`，不要在没有真实数据时把模板改名为正式 manifest。

必填字段：

| 字段 | 含义 |
|---|---|
| `name` | 数据集和场景名称 |
| `source_url` | 官方或可信公开来源的 HTTP(S) URL |
| `license` | 数据许可证或使用条款 |
| `data_type` | `multiview`、`rgbd` 或 `pretrained_3dgs` |

推荐记录 `downloaded_at` 和带 `algorithm`、`value` 的 `checksum`。可选路径 `images_path`、`colmap_path`、`checkpoint_path` 相对于 manifest 所在目录解析，存在时必须指向真实文件或目录。

## COLMAP 判定

完整模型必须在同一目录包含以下任意一组：

```text
cameras.bin  images.bin  points3D.bin
```

或：

```text
cameras.txt  images.txt  points3D.txt
```

工具还会寻找邻近的 `images/`、`input/` 或 `raw_images/` 并统计图像数量。它只判断结构完整性，不解析位姿质量；注册率和重投影误差仍需用 COLMAP 检查。

## 预训练 checkpoint 判定

官方 3DGS checkpoint 预期包含：

```text
<model>/
  cameras.json
  cfg_args
  point_cloud/
    iteration_<N>/
      point_cloud.ply
```

`point_cloud.ply` 缺失或为空是错误。`cameras.json` 缺失会警告；`cfg_args` 缺失会提示需要手工关联源数据。
