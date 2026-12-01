@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%~dp0tools\flash_wizard.py"
    goto :done
)

where python >nul 2>nul
if %errorlevel%==0 (
    python "%~dp0tools\flash_wizard.py"
    goto :done
)

where python3 >nul 2>nul
if %errorlevel%==0 (
    python3 "%~dp0tools\flash_wizard.py"
    goto :done
)

echo [错误] 未检测到 Python 3。请先从 https://www.python.org/downloads/ 安装 Python 3（安装时勾选 Add Python to PATH）。

:done
echo.
pause
