import os

from easydict import EasyDict as edict

__C_WOOD = edict()
cfg_data = __C_WOOD

__C_WOOD.STD_SIZE = (768, 1024)
__C_WOOD.TRAIN_SIZE = (576, 768)
__C_WOOD.DATA_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "ProcessedData", "wood_log_counting")
)

# Train-split pixel stats after --max-side 1024 conversion (130 images).
__C_WOOD.MEAN_STD = (
    [0.5148442108362957, 0.5241640432233041, 0.5380424271507886],
    [0.1556352150902271, 0.1510686117473334, 0.21512910370915372],
)

__C_WOOD.LABEL_FACTOR = 1
__C_WOOD.LOG_PARA = 2550.0
__C_WOOD.RESUME_MODEL = ""
__C_WOOD.TRAIN_BATCH_SIZE = 4
__C_WOOD.VAL_BATCH_SIZE = 1
