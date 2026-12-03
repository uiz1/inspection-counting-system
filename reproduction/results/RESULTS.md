# MobileCount 复现结果（规范化）

时区：Asia/Shanghai（北京时间）。机器可读副本：`shhb_mobilecount_2026-12-04.json`。

论文：Wang P, et al. *MobileCount: An efficient encoder-decoder framework for real-time crowd counting*. Neurocomputing, 2020, 407: 292–299。

计数指标是 **MAE / MSE**（每张图人数误差），不是分类准确率。

## ShanghaiTech Part B（已完成）

| 项目 | 值 |
|---|---|
| 网络 | MobileCount（非 x1.25 / x2） |
| 官方划分 | train 400 / test 316 |
| 验证 | 训练集 10%，seed=3035，n=40；**test 不参与选模型** |
| 训练 | 500 epoch，Adam `1e-4`，decay `0.995`，batch 6，crop `576×768` |
| 选模权重 | `all_ep_444_mae_9.5_mse_17.0.pth`（仅 `state_dict`，未入库） |
| 训练结束 | 2026-12-04 03:39 北京时间 |

| 集合 | n | MAE | MSE |
|---|---|---|---|
| 本复现 val（train 的 10%） | 40 | 9.51 | 13.09 |
| **本复现 test（官方 test）** | **316** | **10.45** | **16.92** |
| 论文 test | 316 | 9.0 | 15.4 |

相对论文 MAE +1.45、MSE +1.52。协议对齐（test 留到最后），差距来自：无 GCC 预训练、PyTorch 2.0 `F.interpolate`、以及用 train 子集做 val 而不是原仓库把 test 当 val。

评测命令（权重放在本地，不提交 Git）：

```bash
cd reproduction
python test-mae.py /path/to/all_ep_444_mae_9.5_mse_17.0.pth
```

期望输出形态：

```text
[TEST] n=316 MAE=10.4545 MSE=16.9178 model=...
```

## 尚未跑

- ShanghaiTech Part A（论文 89.4 / 146.0）
- MobileCount ×1.25 / ×2
- 木材端面迁移

## 入库边界

不提交：`ProcessedData/`、`*.pth`、`exp/`、完整 `train.log`。  
本目录只提交协议代码与上述指标。
