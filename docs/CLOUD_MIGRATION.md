# Linux 云 GPU 迁移

## 1. 本机推送到 GitHub

`external/`、`outputs/` 和数据目录已被 `.gitignore` 排除。

```powershell
git init
git add .
git commit -m "Prepare geometry-aware 3DGS pipeline"
git branch -M main
git remote add origin https://github.com/<USER>/<REPO>.git
git push -u origin main
```

## 2. 云 GPU 克隆

选择 Ubuntu 22.04、NVIDIA GPU、可用 CUDA 的实例：

```bash
git clone https://github.com/<USER>/<REPO>.git
cd <REPO>
python3 -m venv .venv
source .venv/bin/activate
```

## 3. 克隆 DN-Splatter

```bash
git clone https://github.com/maturk/dn-splatter.git external/dn-splatter
```

## 4. 安装依赖

先确认 GPU，再安装到当前虚拟环境：

```bash
python scripts/01_setup_geometry_3dgs.py
python scripts/01_setup_geometry_3dgs.py --install
```

若云平台的 PyTorch/CUDA 需要固定版本，先按平台说明安装匹配的 PyTorch，再执行 `--install`。

## 5. 放置数据和 checkpoint

由你在云端上传真实公开数据与已训练 DN-Splatter checkpoint。不要提交到 Git。

```text
data/public/<scene>/
outputs/<dn-training-run>/config.yml
```

本流程不自动下载数据，也不训练模型。

## 6. 运行三个核心脚本

```bash
python scripts/01_setup_geometry_3dgs.py
python scripts/02_render_gs_channels.py \
  --config outputs/<dn-training-run>/config.yml \
  --split eval
python scripts/03_run_robot_painting.py
```

第二步只接受真实 DN-Splatter checkpoint。缺少通道时会写入 `outputs/gs_render/<channel>.MISSING` 并停止，不会伪造。

## 7. 下载结果回本机

在本机 PowerShell 执行：

```powershell
scp -r <USER>@<HOST>:<REMOTE_REPO>/outputs ./
```

也可以先在云端打包：

```bash
tar -czf outputs.tar.gz outputs/
```

然后使用云平台文件管理器下载 `outputs.tar.gz`。
