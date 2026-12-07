"""Rastgele tohumların sabitlenmesi (öneri 2.18)."""

import os
import random


def tohum_sabitle(tohum: int = 42) -> int:
    """Python, NumPy ve (kuruluysa) PyTorch tohumlarını sabitler."""
    os.environ["PYTHONHASHSEED"] = str(tohum)
    random.seed(tohum)
    try:
        import numpy as np

        np.random.seed(tohum)
    except ImportError:
        pass
    try:
        import torch

        torch.manual_seed(tohum)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(tohum)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    except ImportError:
        pass
    return tohum
