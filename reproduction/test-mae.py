"""Evaluate a checkpoint on the held-out *test* split (not val)."""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import torch
import torchvision.transforms as standard_transforms
from PIL import Image

from config import cfg
from models.CC import CrowdCounter
from misc.utils import AverageMeter

if cfg.DATASET == 'SHHB':
    from datasets.SHHB.setting import cfg_data
elif cfg.DATASET == 'SHHA':
    from datasets.SHHA.setting import cfg_data
else:
    raise SystemExit('test-mae.py currently supports SHHA/SHHB')

mean_std = cfg_data.MEAN_STD
img_transform = standard_transforms.Compose([
    standard_transforms.ToTensor(),
    standard_transforms.Normalize(*mean_std),
])
dataRoot = os.path.join(cfg_data.DATA_PATH, 'test')
LOG_PARA = cfg_data.LOG_PARA


def main():
    model_path = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('MODEL_PATH', '')
    if not model_path or not os.path.isfile(model_path):
        raise SystemExit('usage: python test-mae.py /path/to/best.pth')
    files = sorted(
        f for f in os.listdir(os.path.join(dataRoot, 'img'))
        if os.path.isfile(os.path.join(dataRoot, 'img', f))
    )
    test(files, model_path)


def test(file_list, model_path):
    net = CrowdCounter(cfg.GPU_ID, cfg.NET)
    state = torch.load(model_path, map_location='cuda:0')
    net.load_state_dict(state)
    net.cuda()
    net.eval()

    maes = AverageMeter()
    mses = AverageMeter()

    for filename in file_list:
        imgname = os.path.join(dataRoot, 'img', filename)
        denname = os.path.join(dataRoot, 'den', os.path.splitext(filename)[0] + '.csv')
        den = pd.read_csv(denname, sep=',', header=None).values.astype(np.float32)
        img = Image.open(imgname)
        if img.mode == 'L':
            img = img.convert('RGB')
        img_t = img_transform(img).unsqueeze(0).cuda()
        with torch.no_grad():
            pred_map = net.test_forward(img_t)
        pred_map = pred_map.cpu().numpy()[0, 0]
        gt_count = float(np.sum(den))
        pred_cnt = float(np.sum(pred_map) / LOG_PARA)
        maes.update(abs(gt_count - pred_cnt))
        mses.update((gt_count - pred_cnt) ** 2)

    mae = maes.avg
    mse = float(np.sqrt(mses.avg))
    print('[TEST] n=%d MAE=%.4f MSE=%.4f model=%s' % (len(file_list), mae, mse, model_path))


if __name__ == '__main__':
    main()
