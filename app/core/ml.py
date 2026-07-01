"""
PyTorch / GPU foundation for machine-learning features.

This is the base layer for future ML models (forecasting nets, anomaly
detection, embeddings, etc.). It's lazy and optional: if PyTorch isn't
installed the app still runs and these helpers simply report CPU/unavailable.

Install the NVIDIA-GPU build of PyTorch (for your RTX 3050 / CUDA 12.x):

    pip install torch --index-url https://download.pytorch.org/whl/cu121

Then in your code:

    from core import ml
    dev = ml.device()            # "cuda" if your GPU is ready, else "cpu"
    model = MyModel().to(dev)    # train / run on the GPU
"""
from __future__ import annotations


def torch_available() -> bool:
    try:
        import torch  # noqa: F401
        return True
    except Exception:
        return False


def device() -> str:
    """Return 'cuda' when an NVIDIA GPU is usable, otherwise 'cpu'."""
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def to_device(obj):
    """Move a torch tensor or module to the best available device."""
    try:
        return obj.to(device())
    except Exception:
        return obj


def gpu_status() -> dict:
    """Report PyTorch / CUDA / GPU details for display and diagnostics."""
    info = {"torch": False, "torch_version": None, "cuda": False,
            "device": "cpu", "name": None,
            "vram_total_gb": None, "vram_free_gb": None}
    try:
        import torch
        info["torch"] = True
        info["torch_version"] = torch.__version__
        if torch.cuda.is_available():
            info["cuda"] = True
            info["device"] = "cuda"
            info["name"] = torch.cuda.get_device_name(0)
            try:
                free, total = torch.cuda.mem_get_info()
                info["vram_total_gb"] = round(total / 1e9, 1)
                info["vram_free_gb"] = round(free / 1e9, 1)
            except Exception:
                pass
    except Exception:
        pass
    return info
