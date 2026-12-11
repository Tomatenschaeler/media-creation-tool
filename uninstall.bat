@echo off
rem Uninstall: removes shortcuts, the Apps entry and the Claude/LM Studio connections; optionally the whole folder.
setlocal
set "PYTHONHOME="
set "PYTHONPATH="
cd /d "%~dp0"
taskkill /F /IM MediaCreationTool.exe >nul 2>&1
if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe mct\cli.py chat-stop >nul 2>&1
  .venv\Scripts\python.exe setup.py --uninstall
)
echo.
set "ALL="
set /p ALL="Auch den Ordner %~dp0 mit allen Modellen und erstellten Dateien loeschen? [j/N] "
if /i "%ALL%"=="j" (
  cd /d "%TEMP%"
  start "" /min cmd /c "timeout /t 2 >nul & rmdir /s /q "%~dp0""
  exit /b 0
)
pause