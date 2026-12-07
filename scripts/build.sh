#!/usr/bin/env bash
# ===========================================================================
#  NSFC 结题报告下载器 —— Nuitka 精简打包（bash 版，逻辑与 build_nuitka.bat 一致）
#
#  体积优化要点：
#    1. pymupdf 整体不参与编译（--nofollow-import-to=pymupdf）
#       —— 硬编译会生成 140MB 的 module.pymupdf.mupdf.c，gcc 必然 OOM。
#          构建后由 scripts/postbuild_fix.py 把 .py/.pyd/.dll 原样补进产物。
#    2. cv2 保留本体但剔除 40MB 的 opencv_videoio_ffmpeg（视频后端，OCR 用不到）。
#    3. 不收集 QtWebEngine / QtQuick / Qt3D / Multimedia 等用不到的 Qt 模块。
#    4. 不带 MSVC 运行库副本。
# ===========================================================================
set -e
cd "$(dirname "$0")/.."

PY="${NSFC_PYTHON:-python}"

if [ ! -f "assets/nsfc.ico" ]; then
    echo "[1/4] 生成图标..."
    "$PY" assets/make_icon.py
fi

echo "[2/4] 检查旧产物..."
if [ -d build/app_pyside.build ] || [ -d build/app_pyside.dist ]; then
    echo "  警告：build\\ 下已有旧产物。"
    echo "  Nuitka 会自动覆盖 .dist，但 .build 残留可能影响增量编译。"
    echo "  如遇异常请手动删除 build\\app_pyside.build 后重跑。"
fi

echo "[3/4] Nuitka 编译中..."
"$PY" -m nuitka app_pyside.py \
  --standalone \
  --enable-plugins=pyside6 \
  --include-qt-plugins=platforms,styles,imageformats,iconengines \
  --windows-console-mode=disable \
  --windows-icon-from-ico=assets/nsfc.ico \
  --include-data-dir=assets=assets \
  --include-package=ui \
  --include-module=ocr \
  --include-package=qfluentwidgets \
  --include-package-data=qfluentwidgets \
  --include-module=crypto_aes \
  --include-module=nsfc_core \
  --include-package=rapidocr_onnxruntime \
  --include-package-data=rapidocr_onnxruntime \
  --nofollow-import-to=onnxruntime.tools \
  --nofollow-import-to=onnxruntime.transformers \
  --nofollow-import-to=onnxruntime.quantization \
  --nofollow-import-to=pymupdf \
  --nofollow-import-to=PyQt5 \
  --nofollow-import-to=PyQt6 \
  --nofollow-import-to=tkinter \
  --include-windows-runtime-dlls=no \
  --company-name="NSFC Tools" \
  --product-name="NSFC Report Downloader" \
  --file-description="NSFC Final Report Downloader" \
  --file-version=1.4.0 \
  --product-version=1.4.0 \
  --copyright="For personal research use" \
  --assume-yes-for-downloads \
  --mingw64 \
  --output-dir=build \
  --output-filename=NSFC-Report-Downloader.exe

echo
echo "[4/4] 后置处理（pymupdf 拷贝 + cv2 瘦身）..."
"$PY" scripts/postbuild_fix.py build/app_pyside.dist
"$PY" scripts/prune_dist.py build/app_pyside.dist

echo
echo "===== 完成 ====="
"$PY" -c "
import os,sys
d=os.path.join('build','app_pyside.dist')
t=sum(os.path.getsize(os.path.join(r,f)) for r,_,fs in os.walk(d) for f in fs)
print(f'产物目录: {os.path.abspath(d)}')
print(f'总占用:   {t/1024/1024:.1f} MB')
"
