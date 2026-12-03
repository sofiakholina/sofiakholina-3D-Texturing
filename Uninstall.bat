@echo off
setlocal
rem Copyright (c) 2026 Sofia Kholina - https://github.com/sofiakholina
rem SPDX-License-Identifier: GPL-3.0-only
chcp 65001 >nul
if not exist "%~dp0tools\st_find.ps1" (
  echo Сначала распакуйте архив: правый клик по ZIP - "Извлечь все", затем запустите Uninstall.bat из распакованной папки.
  echo Unzip the archive first: right-click the ZIP - "Extract All", then run Uninstall.bat from the unpacked folder.
  echo.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\st_find.ps1" uninstall %*
set setup_exit=%errorlevel%
for %%A in (%*) do if /i "%%~A"=="--no-pause" exit /b %setup_exit%
echo.
pause
exit /b %setup_exit%
