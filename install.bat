@echo off
rem local-media installer for Windows. Usage: install.bat [--video] [--no-fast]
where python >nul 2>nul || (echo Python 3 is required. Installing via winget... & winget install -e --id Python.Python.3.12 & echo Re-open this window and run install.bat again. & pause & exit /b 1)
python "%~dp0installer\install.py" %*
pause
