# MobileCount 密度图计数基线复现

论文：Wang P, et al. *MobileCount: An efficient encoder-decoder framework for real-time crowd counting*. Neurocomputing, 2020, 407: 292–299.

代码来源：PyTorch 2.0 适配版 [D-JaP/MobileCount-Pytorch2.0-mod](https://github.com/D-JaP/MobileCount-Pytorch2.0-mod.git)（基于 C³ Framework）。本目录只含代码与配置，**不含数据集**。

## 目录

```
reproduction/
  train.py              训练入口
  test-mae.py           测试示例（需改 dataRoot / model_path）
  config.py             DATASET / NET / GPU_ID / LR / epoch
  trainer.py
  requirements-autodl.txt
  datasets/SHHA|SHHB/   ShanghaiTech 加载与 setting.py
  models/MobileCount*.py
  scripts/prepare_shanghaitech.py   原始 jpg+mat → ProcessedData（img + den CSV）
```

`config.py` 默认：`DATASET='SHHA'`，`NET='MobileCount'`，`GPU_ID=[0]`，`LR=1e-4`，`MAX_EPOCH=500`。  
`datasets/*/setting.py` 的 `DATA_PATH` 指向仓库上级的 `ProcessedData/shanghaitech_part_{A,B}`。

## 数据（不要提交 Git）

官方 ShanghaiTech（Dropbox，2024）：

```
https://www.dropbox.com/scl/fi/dkj5kulc9zj0rzesslck8/ShanghaiTech_Crowd_Counting_Dataset.zip?rlkey=ymbcj50ac04uvqn8p49j9af5f&dl=1
```

校验：Part A 482 张（train 300 / test 182），Part B 716 张（train 400 / test 316），jpg 与 `GT_IMG_*.mat` 成对。

生成训练目录（与代码仓库同级的 `ProcessedData/`）：

```bash
python scripts/prepare_shanghaitech.py
```

A 用固定高斯 σ=4，B 用 σ=15，边长对齐 16 的倍数，密度图存 CSV。

## 木材端面：YOLO 框 → 点 → 密度图

Roboflow「Wood Log Counting」等检测集下载的是 **YOLOv8 TXT 框**。密度计数用框中心当点，不要重新画框。

```bash
# 依赖与 prepare_shanghaitech.py 相同：numpy scipy pandas pillow
python scripts/yolo_boxes_to_density.py ^
  --src E:\bishe_light_data\wood\annotated_dataset ^
  --dst E:\bishe_light_data\wood\ProcessedData\wood_log_counting
```

默认 `--sigma-mode box`：每个点的高斯 σ = 0.15 × 框的短边（像素），跟原木直径走。若要对齐 ShanghaiTech B，加 `--sigma-mode fixed --sigma 15`。

输出与人群数据同一套目录，**不要提交 Git**：

```
ProcessedData/wood_log_counting/
  train/img  train/den  train/points
  val/...    test/...
  manifest.json
```

`den/*.csv` 供 MobileCount 读取；`points/*.json` 保留中心点，方便核对。论文需保留 CC BY 4.0 署名。

## 环境与训练（AutoDL：PyTorch 2.0.1 + CUDA 11.8）

```bash
pip install easydict numpy scipy pandas pillow tensorboardX matplotlib torchvision
cd reproduction
python train.py
python test-mae.py   # 先改 model_path / dataRoot
```

论文参考值（MAE/MSE）：SHT A **89.4 / 146.0**，SHT B **9.0 / 15.4**。

注意：本仓库验证集默认是 **test**（原 README 承认会虚高）。论文规范应从训练集划 10% 作 val。

## 本仓库未包含

`results_reports/`（上游 fork 没有）、ProcessedData、datasets_raw、权重 `*.pth`。
