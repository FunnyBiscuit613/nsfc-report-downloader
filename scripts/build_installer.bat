@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."

REM ===========================================================================
REM  制作 Windows 安装包（Inno Setup）
REM
REM  前置：先跑 build_nuitka.bat 生成 build\app_pyside.dist
REM  产物：output\NSFC-Report-Downloader-Setup-<版本>.exe
REM
REM  体积优化：lzma2/ultra64 + 固实压缩，340MB 目录压到约 87MB。
REM ===========================================================================

REM 查找 Inno Setup 编译器（优先 7，其次 6）
set "ISCC="
if exist "%ProgramFiles%\Inno Setup 7\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"

if not defined ISCC (
    echo [错误] 未找到 Inno Setup 编译器 ISCC.exe
    echo        请先安装 Inno Setup 6 或 7：https://jrsoftware.org/isdl.php
    pause
    exit /b 1
)

if not exist "build\app_pyside.dist\NSFC-Report-Downloader.exe" (
    echo [错误] 未找到 build\app_pyside.dist\NSFC-Report-Downloader.exe
    echo        请先运行 build_nuitka.bat 完成程序打包
    pause
    exit /b 1
)

echo.
echo === 编译安装包 ===
echo 编译器: %ISCC%
echo.

"%ISCC%" installer.iss

if errorlevel 1 (
    echo.
    echo [失败] 安装包编译出错，请查看上面的输出。
    pause
    exit /b 1
)

echo.
echo ===== 完成 =====
echo 安装包位于 output\ 目录
dir /b output\*.exe

endlocal
