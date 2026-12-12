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
set "L=de"
if exist lang.txt set /p L=<lang.txt
set "Q=Auch den Ordner %~dp0 mit allen Modellen und erstellten Dateien loeschen? [j/N] "
if "%L%"=="en" set "Q=Also delete the folder %~dp0 with all models and created files? [y/N] "
set /p ALL="%Q%"
if /i "%ALL%"=="y" set "ALL=j"
if /i "%ALL%"=="j" (
  cd /d "%TEMP%"
  start "" /min cmd /c "timeout /t 2 >nul & rmdir /s /q "%~dp0""
  exit /b 0
)
pause