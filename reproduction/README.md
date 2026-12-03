# MobileCount 密度图计数基线复现

论文：Wang P, et al. *MobileCount: An efficient encoder-decoder framework for real-time crowd counting*. Neurocomputing, 2020, 407: 292–299.

代码来源：PyTorch 2.0 适配版 [D-JaP/MobileCount-Pytorch2.0-mod](https://github.com/D-JaP/MobileCount-Pytorch2.0-mod.git)（基于 C³ Framework）。本目录只含代码、配置与**规范化指标**，**不含数据集和权重**。

已完成 Part B 的数字见 [`results/RESULTS.md`](results/RESULTS.md) 与 [`results/shhb_mobilecount_2026-12-04.json`](results/shhb_mobilecount_2026-12-04.json)。

## 目录

```
reproduction/
  train.py              训练入口
  test-mae.py           官方 test 评测：python test-mae.py /path/to/best.pth
  config.py             默认 DATASET=SHHB, NET=MobileCount, MAX_EPOCH=500
  trainer.py
  requirements-autodl.txt
  datasets/SHHA|SHHB/   加载器：train 的 10% 作 val，test 留到 test-mae.py
  models/MobileCount*.py
  scripts/prepare_shanghaitech.py
  results/              规范化 MAE/MSE（无权重）
```

`config.py` 默认：`DATASET='SHHB'`，`NET='MobileCount'`，`GPU_ID=[0]`，`LR=1e-4`，`MAX_EPOCH=500`（可用环境变量覆盖）。  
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

## 环境与训练

```bash
pip install easydict numpy scipy pandas pillow tensorboardX matplotlib torchvision
cd reproduction
python train.py
python test-mae.py /path/to/best.pth
```

验证集：`seed=3035` 从 **train** 划 10%。选模用 val；`test-mae.py` 只打官方 test。

## Part B 结果摘要（2026-12-04，北京时间）

| | MAE | MSE |
|---|---|---|
| 论文 MobileCount test | 9.0 | 15.4 |
| 本复现 test（n=316，epoch 444） | **10.45** | **16.92** |
| 本复现 val（n=40，仅选模） | 9.51 | 13.09 |

权重文件名：`all_ep_444_mae_9.5_mse_17.0.pth`（体积约 13MB，gitignore，不入库）。

## 本仓库未包含

ProcessedData、datasets_raw、`exp/`、`*.pth`。
