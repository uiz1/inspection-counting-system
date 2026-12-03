import os
import random

import torchvision.transforms as standard_transforms
from torch.utils.data import DataLoader
import misc.transforms as own_transforms
from .SHHB import SHHB
from .setting import cfg_data
from config import cfg


def split_train_val(img_dir, seed=3035, val_ratio=0.1):
    """Paper-style split: 10% of *train* images as val. Test set is never used here."""
    files = [f for f in os.listdir(img_dir) if os.path.isfile(os.path.join(img_dir, f))]
    files.sort()
    rng = random.Random(seed)
    rng.shuffle(files)
    n_val = max(1, int(len(files) * val_ratio))
    val_files = files[:n_val]
    train_files = files[n_val:]
    return train_files, val_files


def loading_data():
    mean_std = cfg_data.MEAN_STD
    log_para = cfg_data.LOG_PARA
    train_main_transform = own_transforms.Compose([
    	own_transforms.RandomCrop(cfg_data.TRAIN_SIZE),
    	own_transforms.RandomHorizontallyFlip()
    ])
    img_transform = standard_transforms.Compose([
        standard_transforms.ToTensor(),
        standard_transforms.Normalize(*mean_std)
    ])
    gt_transform = standard_transforms.Compose([
        own_transforms.LabelNormalize(log_para)
    ])
    restore_transform = standard_transforms.Compose([
        own_transforms.DeNormalize(*mean_std),
        standard_transforms.ToPILImage()
    ])

    train_root = cfg_data.DATA_PATH + '/train'
    train_files, val_files = split_train_val(train_root + '/img', seed=cfg.SEED, val_ratio=0.1)
    print('[split] SHHB train=%d val=%d (from train, seed=%s); test held out' % (
        len(train_files), len(val_files), cfg.SEED))

    train_set = SHHB(train_root, 'train', main_transform=train_main_transform,
                     img_transform=img_transform, gt_transform=gt_transform, file_list=train_files)
    train_loader = DataLoader(train_set, batch_size=cfg_data.TRAIN_BATCH_SIZE, num_workers=8, shuffle=True, drop_last=True)

    val_set = SHHB(train_root, 'val', main_transform=None,
                   img_transform=img_transform, gt_transform=gt_transform, file_list=val_files)
    val_loader = DataLoader(val_set, batch_size=cfg_data.VAL_BATCH_SIZE, num_workers=8, shuffle=False, drop_last=False)

    return train_loader, val_loader, restore_transform
