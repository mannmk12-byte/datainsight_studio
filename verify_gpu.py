"""
Quick check that PyTorch can see and use your NVIDIA GPU.

Run:  python verify_gpu.py
"""
try:
    import torch
except ImportError:
    print("PyTorch is not installed yet. Install the GPU build with:")
    print("  pip install torch --index-url https://download.pytorch.org/whl/cu121")
    raise SystemExit(1)

print("PyTorch version :", torch.__version__)
print("CUDA available  :", torch.cuda.is_available())

if torch.cuda.is_available():
    print("GPU             :", torch.cuda.get_device_name(0))
    free, total = torch.cuda.mem_get_info()
    print(f"VRAM            : {free/1e9:.1f} GB free / {total/1e9:.1f} GB total")
    # tiny compute test on the GPU
    a = torch.rand(2000, 2000, device="cuda")
    b = torch.rand(2000, 2000, device="cuda")
    c = (a @ b).sum().item()
    print("GPU compute test: OK  (result =", round(c, 1), ")")
    print(f"\n✅ Your {torch.cuda.get_device_name(0)} is ready for PyTorch ML.")
else:
    print("\n⚠️  CUDA not available. Check that:")
    print("   1. Your NVIDIA driver is installed/updated.")
    print("   2. You installed the CUDA build of torch:")
    print("      pip install torch --index-url https://download.pytorch.org/whl/cu121")
