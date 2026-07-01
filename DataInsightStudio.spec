# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for DataInsight Studio.
Build:  pyinstaller DataInsightStudio.spec
Produces a standalone offline Windows executable in dist/ with a branded icon
and a launch splash screen.
"""
from PyInstaller.utils.hooks import collect_all, copy_metadata, collect_dynamic_libs

ICON = "installer/assets/icon.ico"
SPLASH_IMG = "installer/assets/splash.png"

# Set False if you ever want a smaller, torch-free build.
TORCH_REQUIRED = True

datas = [("app", "app"), (".streamlit", ".streamlit")]
binaries = []
hiddenimports = [
    "streamlit", "streamlit.web.cli", "streamlit.runtime.scriptrunner.magic_funcs",
    "scipy.stats",
]

# The app/ folder is bundled as DATA and imported at runtime, so PyInstaller's
# static analysis can't see what those modules import. We therefore FULLY collect
# every third-party package the app uses (modules + submodules + data files).
# This is what fixes "No module named 'reportlab.lib'" and similar.
for pkg in ["streamlit", "plotly", "altair", "reportlab", "openpyxl",
            "scipy", "matplotlib", "pandas", "numpy", "sklearn"]:
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hiddenimports += h
    except Exception:
        pass

# PyTorch is bundled IN FULL (framework + CUDA runtime). This is LARGE
# (~2.5 GB with CUDA). With TORCH_REQUIRED = True the build STOPS with a clear
# message if torch isn't installed, so you never accidentally ship a torch-free
# exe. Install the CUDA build first (see requirements-ml.txt), then rebuild.
if TORCH_REQUIRED:
    try:
        import torch  # noqa: F401
    except Exception as e:
        raise SystemExit(
            "\n[BUILD STOPPED] TORCH_REQUIRED is True but PyTorch is not installed "
            "in this Python environment.\n"
            "Install the CUDA build first, e.g.:\n"
            "    pip install torch torchvision --index-url "
            "https://download.pytorch.org/whl/cu128\n"
            "Then run the build again. (To build without torch, set "
            "TORCH_REQUIRED = False at the top of this spec.)\n"
            f"Original import error: {e}\n"
        )

# Fully collect torch + torchvision: every module, submodule, data file AND the
# native CUDA / cuDNN / cuBLAS DLLs they load dynamically at runtime.
_torch_pkgs = ["torch", "torchvision"] if TORCH_REQUIRED else []
for pkg in _torch_pkgs:
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hiddenimports += h
        binaries += collect_dynamic_libs(pkg)
    except Exception:
        if TORCH_REQUIRED and pkg == "torch":
            raise

for pkg in ["streamlit", "pandas", "numpy", "plotly", "reportlab", "openpyxl",
            "matplotlib", "scipy", "sklearn", "torch"]:
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass

block_cipher = None

# UPX must NOT compress native torch/CUDA DLLs — it corrupts them and the app
# crashes on launch. Disable UPX entirely for torch builds (it saves little on a
# multi-GB bundle anyway), and keep an explicit exclude list as a safety net.
USE_UPX = not TORCH_REQUIRED
UPX_EXCLUDE = [
    "c10.dll", "c10_cuda.dll", "torch_cpu.dll", "torch_cuda.dll",
    "torch_python.dll", "fbgemm.dll", "asmjit.dll",
    "cudnn*.dll", "cublas*.dll", "cublasLt*.dll", "cudart*.dll",
    "cufft*.dll", "curand*.dll", "cusolver*.dll", "cusparse*.dll",
    "nvrtc*.dll", "nvToolsExt*.dll", "zlibwapi.dll",
    "vcruntime140.dll", "msvcp140.dll",
]

a = Analysis(
    ["launcher.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Branded splash shown while the app boots; closed by launcher.py when ready.
splash = Splash(
    SPLASH_IMG,
    binaries=a.binaries,
    datas=a.datas,
    text_pos=None,
    minify_script=True,
    always_on_top=True,
)

exe = EXE(
    pyz, a.scripts, splash, [],
    exclude_binaries=True,
    name="DataInsightStudio",
    debug=False, bootloader_ignore_signals=False, strip=False,
    upx=USE_UPX,
    console=True,           # TEMPORARY: shows a log window so startup errors
                            # are visible while we get the build stable. Set
                            # back to False once it launches reliably.
    icon=ICON,
)
coll = COLLECT(
    exe, splash.binaries, a.binaries, a.zipfiles, a.datas,
    strip=False, upx=USE_UPX, upx_exclude=UPX_EXCLUDE,
    name="DataInsightStudio",
)
