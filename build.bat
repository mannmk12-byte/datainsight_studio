@echo off
REM ===========================================================
REM  DataInsight Studio - one-click build (Windows)
REM  Builds the standalone app, then the branded installer.
REM  Run by double-clicking this file, or:  build.bat
REM ===========================================================
setlocal
cd /d "%~dp0"

echo.
echo ====== [1/4] Installing Python dependencies ======
python -m pip install -r requirements.txt
if errorlevel 1 goto :err

echo.
echo ====== [2/4] Installing PyTorch (CUDA build) to embed in the exe ======
REM  The spec has TORCH_REQUIRED = True, so torch MUST be installed here or the
REM  build will stop. This is the CUDA 12.8 GPU build. For a different CUDA
REM  version change cu128 below (or use cpu for the CPU-only build).
python -c "import torch" 2>NUL
if not errorlevel 1 (
  echo  PyTorch already installed - skipping.
) else (
  python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
  if errorlevel 1 goto :err
)

echo.
echo ====== [3/4] Building the app with PyInstaller (this embeds torch + CUDA) ======
python -m PyInstaller --noconfirm DataInsightStudio.spec
if errorlevel 1 goto :err

echo.
echo ====== [4/4] Building the Windows installer (Inno Setup) ======
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo.
  echo  [!] Inno Setup was not found.
  echo      The standalone app is ready in:  dist\DataInsightStudio\
  echo      To also build the installer, install Inno Setup from
  echo      https://jrsoftware.org/isdl.php  then run this script again.
  goto :done
)
"%ISCC%" "installer\DataInsightStudio.iss"
if errorlevel 1 goto :err

echo.
echo ====== DONE ======
echo  Standalone app : dist\DataInsightStudio\DataInsightStudio.exe
echo  Installer       : dist\DataInsightStudio-Setup.exe
goto :done

:err
echo.
echo  [X] A step failed. Scroll up to see the error message.

:done
echo.
pause
