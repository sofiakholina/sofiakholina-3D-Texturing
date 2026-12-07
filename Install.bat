@echo off
setlocal
rem Copyright (c) 2026 Sofia Kholina - https://github.com/sofiakholina
rem SPDX-License-Identifier: GPL-3.0-only
chcp 65001 >nul
if not exist "%~dp0tools\st_find.ps1" (
  echo Распакуйте ZIP-архив и запустите Install.bat из распакованной папки.
  echo Extract the ZIP archive and run Install.bat from the extracted folder.
  echo.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\st_find.ps1" %*
set setup_exit=%errorlevel%
for %%A in (%*) do if /i "%%~A"=="--no-pause" exit /b %setup_exit%
echo.
pause
exit /b %setup_exit%
