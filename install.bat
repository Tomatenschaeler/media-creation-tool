@echo off
rem Media Creation Tool installer. "This folder only": everything (Python, engines, models) stays in this folder.
rem "Normal app": setup.py copies the program to %LOCALAPPDATA%\Programs\Media Creation Tool and runs this file there.
rem Usage: install.bat [--accept-licenses] [--app | --portable] [--uninstall]
setlocal
rem another Python's settings must not leak into ours
set "PYTHONHOME="
set "PYTHONPATH="
cd /d "%~dp0"
set "UV_PYTHON_INSTALL_DIR=%~dp0python"
set "UV_CACHE_DIR=%~dp0.cache\uv"
if not exist "tools\uv.exe" (
  echo uv ...
  powershell -NoProfile -Command "$ErrorActionPreference='Stop'; Invoke-WebRequest https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip -OutFile uv.zip; Expand-Archive uv.zip tools -Force; Remove-Item uv.zip" || goto :fail
)
if not exist ".venv\Scripts\python.exe" (
  tools\uv.exe venv --python 3.11 --python-preference only-managed .venv || goto :fail
)
tools\uv.exe pip install --python .venv\Scripts\python.exe --quiet piper-tts trimesh numpy pillow || goto :fail
.venv\Scripts\python.exe setup.py %*
set "RC=%errorlevel%"
if not defined MCT_NESTED pause
exit /b %RC%
:fail
echo Installation fehlgeschlagen / Installation failed.
if not defined MCT_NESTED pause
exit /b 1
