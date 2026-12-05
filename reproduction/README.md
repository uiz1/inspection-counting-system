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

数据源：[DIIF Log-End Image Dataset](https://doi.org/10.5281/zenodo.22894169)（CC BY 4.0）。YOLO 框中心当点，生成高斯密度 CSV。

已转换（Zenodo 自带 146 张图；另 125 张外源图未随 zip 分发，对应 label 已跳过）：

| split | images | points | missing_labels | mean count |
| ----- | -----: | -----: | -------------: | ---------: |
| train |    130 |    417 |              0 |        3.2 |
| val   |     12 |     53 |              0 |        4.4 |
| test  |      4 |      8 |              0 |        2.0 |

本机若已解压到 `E:\bishe_light_data\wood\annotated_dataset`，双击或运行：

```powershell
powershell -ExecutionPolicy Bypass -File reproduction\scripts\install_wood_processed.ps1
```

会把转换结果写到：

`E:\bishe_light_data\wood\ProcessedData\wood_log_counting`

等价命令：

```bash
python scripts/prepare_diif_logend.py ^
  --src E:\bishe_light_data\wood\annotated_dataset ^
  --dst E:\bishe_light_data\wood\ProcessedData\wood_log_counting
```

未解压时可省略 `--src`，脚本会从 Zenodo 下载 zip（md5 `d4cc4bba8f5c61d07677bd6b34c6999d`）。默认 `--max-side 1024`（原图最大约 4032，不缩会得到数 GB 的密度 CSV）。

输出与人群数据同一套目录，**不要提交 Git**：

```
ProcessedData/wood_log_counting/
  train/img  train/den  train/points
  val/...    test/...
  manifest.json
```

训练（GPU，验证走官方 `val`，不占用 `test`）。木材集很小，**不要从零训 500 epoch**，从 SHHB 权重微调：

```bash
export MOBILECOUNT_DATASET=WOOD
export MOBILECOUNT_PRETRAIN=/path/to/all_ep_444_mae_9.5_mse_17.0.pth
export MOBILECOUNT_LR=1e-5
export MOBILECOUNT_MAX_EPOCH=80
python train.py
python eval_split.py --data ../ProcessedData/wood_log_counting/test --model <best.pth>
```

已跑通（RTX 4060 Ti，2026-12-05 北京时间 15:50–15:56）：SHHB epoch 444 初始化，80 epoch，val 最好为 epoch 68。

| split | n | MAE | MSE | 说明 |
| ----- | -: | --: | --: | --- |
| val | 12 | **2.27** | 3.11 | 选模 |
| test | 4 | 5.39 | 8.26 | n=4，`IMG_7158` 单张误差 16 拉高 |

明细见 `results/wood_finetune.json`。权重不入库。

论文需保留 CC BY 4.0 署名。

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
