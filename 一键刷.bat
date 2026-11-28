@echo off
chcp 936 >nul
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
set "PYTHONIOENCODING=gbk"

rem 半自动：自己开好 MuMu + 外星仔，双击这个文件，剩下的交给脚本。
rem   - 不会去拉起模拟器（你已经开了）
rem   - 跑完也不会关模拟器（--keep-emulator），想关自己点右上角
rem 想传参数：一键刷.bat --rounds 3 / --state / --force

if not exist "%PY%" (
  echo [!] 找不到 %PY%
  echo     先建好 .venv，或改本文件里的 PY
  pause
  exit /b 1
)

echo ============================================================
echo  外星仔加速器 - 半自动刷额度
echo  前提：MuMu 已开、外星仔已登录，停在主界面就行
echo  日志：output\adwatch.log
echo ============================================================
echo.

"%PY%" "%~dp0src\scripts\adwatch.py" --keep-emulator %*
set "RC=%ERRORLEVEL%"

echo.
echo ============================================================
echo  结束（退出码 %RC%）  模拟器没关，要用自己关
echo  看进度：把本文件加上 --state 再双击
echo ============================================================
pause
