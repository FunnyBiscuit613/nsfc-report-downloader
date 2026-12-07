@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

REM ===========================================================================
REM  NSFC 结题报告下载器 —— Nuitka 精简打包
REM
REM  体积优化要点（每一项都踩过坑）：
REM
REM   1. pymupdf 整体不参与 C 编译 —— --nofollow-import-to=pymupdf
REM      它的 mupdf.py 有 2.7MB，硬编译会生成 140MB 的单个 .c 文件，
REM      gcc 编译必然 "cc1.exe: out of memory"（旧脚本就是这么失败的）。
REM      而真正的重活在预编译好的 _mupdf.pyd / mupdfcpp64.dll 里，
REM      .py 只是薄封装，构建后由 scripts\postbuild_fix.py 原样补进去。
REM
REM   2. cv2 保留内核、剔除 ffmpeg —— opencv_videoio_ffmpeg510_64.dll 有 40MB，
REM      是视频编解码后端。本程序只做图像 OCR，用不到，删掉省 40MB。
REM      （注意：cv2 不能整个去掉，RapidOCR 的检测后处理要用
REM        resize / dilate / findContours / minAreaRect / warpPerspective）
REM
REM   3. onnxruntime 只留推理所需，排除 tools / transformers / quantization
REM
REM   4. 不收集 QtWebEngine / QtQuick / Qt3D / Multimedia 等用不到的 Qt 模块
REM      （只保留 QtCore + QtGui + QtWidgets）
REM
REM   5. 不带 MSVC 运行库副本 —— --include-windows-runtime-dlls=no
REM ===========================================================================

set "PY=python"
if defined NSFC_PYTHON set "PY=%NSFC_PYTHON%"

set "OUTDIR=%~dp0build"
set "DIST=%OUTDIR%\app_pyside.dist"

if not exist "assets\nsfc.ico" (
    echo [1/4] 生成图标...
    "%PY%" assets\make_icon.py
)

echo.
echo [2/4] 清理旧产物...
if exist "%OUTDIR%\app_pyside.build" rmdir /s /q "%OUTDIR%\app_pyside.build"
if exist "%DIST%" rmdir /s /q "%DIST%"

echo.
echo [3/4] Nuitka 编译中（首次约 8-15 分钟）...
echo.

"%PY%" -m nuitka app_pyside.py ^
  --standalone ^
  --enable-plugins=pyside6 ^
  --include-qt-plugins=platforms,styles,imageformats,iconengines ^
  --windows-console-mode=disable ^
  --windows-icon-from-ico=assets/nsfc.ico ^
  --include-data-dir=assets=assets ^
  --include-package=ui ^
  --include-module=ocr ^
  --include-package=qfluentwidgets ^
  --include-package-data=qfluentwidgets ^
  --include-module=crypto_aes ^
  --include-module=nsfc_core ^
  --include-package=rapidocr_onnxruntime ^
  --include-package-data=rapidocr_onnxruntime ^
  --nofollow-import-to=onnxruntime.tools ^
  --nofollow-import-to=onnxruntime.transformers ^
  --nofollow-import-to=onnxruntime.quantization ^
  --nofollow-import-to=pymupdf ^
  --nofollow-import-to=PyQt5 ^
  --nofollow-import-to=PyQt6 ^
  --nofollow-import-to=tkinter ^
  --include-windows-runtime-dlls=no ^
  --company-name="NSFC Tools" ^
  --product-name="NSFC Report Downloader" ^
  --file-description="NSFC Final Report Downloader" ^
  --file-version=1.4.0 ^
  --product-version=1.4.0 ^
  --copyright="For personal research use" ^
  --assume-yes-for-downloads ^
  --mingw64 ^
  --output-dir="%OUTDIR%" ^
  --output-filename=NSFC-Report-Downloader.exe

if errorlevel 1 (
    echo.
    echo [失败] 编译出错，请查看上面的日志。
    pause
    exit /b 1
)

echo.
echo [4/4] 后置处理...
"%PY%" scripts\postbuild_fix.py "%DIST%"
"%PY%" scripts\prune_dist.py "%DIST%"

echo.
echo ===== 打包完成 =====
echo 产物目录: %DIST%
"%PY%" -c "import os;b=r'%DIST%';t=sum(os.path.getsize(os.path.join(r,f)) for r,_,fs in os.walk(b) for f in fs);print(f'总占用:   {t/1024/1024:.1f} MB')"
echo.
echo 建议执行自检确认依赖齐全（结果写入 selftest.txt）:
echo   "%DIST%\NSFC-Report-Downloader.exe" --selftest
echo.
pause
