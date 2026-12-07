@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY=python"
if defined NSFC_PYTHON set "PY=%NSFC_PYTHON%"

"%PY%" 启动.pyw
if errorlevel 1 pause
