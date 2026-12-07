# -*- coding: utf-8 -*-
"""打包后置处理：把被 Nuitka 排除的「预编译二进制包」按需补进产物。

为什么需要这一步
----------------
pymupdf 的核心 `mupdf.py` 有 2.7 MB，Nuitka 编译它会生成 140 MB 的单个 .c 文件，
gcc 编译时必然内存耗尽（cc1.exe: out of memory）。而它真正的重活都在预编译好的
`_mupdf.pyd`（13 MB）与 `mupdfcpp64.dll`（26 MB）里——**Python 层的 .py 只是薄封装**，
完全没必要让 Nuitka 重编译。

所以策略是：
    `--nofollow-import-to=pymupdf`  让 Nuitka 完全不碰它
    本脚本                          把 .py 原样复制 + 把 .pyd/.dll 复制过去

同理，cv2 只需要保留 OCR 检测后处理用到的部分：
    resize / dilate / findContours / minAreaRect / getPerspectiveTransform / warpPerspective
用到的是 `cv2.pyd` 本体，而 `opencv_videoio_ffmpeg510_64.dll`（40 MB）是视频编解码后端，
本程序永远用不到，删掉不影响任何 OCR 功能。

用法：
    python scripts/postbuild_fix.py build/app_pyside.dist
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# sysconfig 比手工拼路径可靠（Windows 上 os.__file__ 是 Lib/os.py）
import sysconfig                                             # noqa: E402
SP = sysconfig.get_paths()['purelib']

# --------------------------------------------------------------------------- #
# pymupdf：纯 Python 文件清单（layout / mupdf-devel / 测试脚本都不需要）
# --------------------------------------------------------------------------- #
PYMUPDF_PY = [
    '__init__.py', '__main__.py', '_apply_pages.py', '_build.py',
    '_table_headers.py', '_table_refine.py', '_table_spans.py', '_table_union.py',
    '_textsearch.py', '_wxcolors.py', 'extra.py', 'features.py', 'mupdf.py',
    'mupdf_info.py', 'pymupdf.py', 'table.py', 'tgif.py',
    'unified_field_model.py', 'utils.py',
]
PYMUPDF_BIN = ['_mupdf.pyd', '_extra.pyd', '_features.pyd', '_tgif.pyd',
               'mupdfcpp64.dll']

# --------------------------------------------------------------------------- #
# cv2：保留本体，剔除 ffmpeg 视频后端与示例
# --------------------------------------------------------------------------- #
CV2_DROP = ['opencv_videoio_ffmpeg510_64.dll', 'samples', 'data', '__pycache__']

# fitz 是 pymupdf 的旧包名 shim，一并处理（有些环境只有 fitz）
FITZ_PY = ['__init__.py', '__main__.py']


def size_of(path):
    total = 0
    for dirpath, _dirnames, filenames in os.walk(path):
        for fn in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, fn))
            except OSError:
                pass
    return total


def mb(n):
    return f'{n / 1024 / 1024:.1f} MB'


def copy_pymupdf(dist):
    src = os.path.join(SP, 'pymupdf')
    dst = os.path.join(dist, 'pymupdf')
    if not os.path.isdir(src):
        print('  [跳过] 系统未安装 pymupdf')
        return 0

    os.makedirs(dst, exist_ok=True)
    n = 0
    for fn in PYMUPDF_PY:
        s = os.path.join(src, fn)
        if os.path.isfile(s):
            shutil.copy2(s, os.path.join(dst, fn))
            n += 1
    for fn in PYMUPDF_BIN:
        s = os.path.join(src, fn)
        if os.path.isfile(s):
            shutil.copy2(s, os.path.join(dst, fn))
            n += 1
        else:
            print(f'  [警告] 缺少 {fn}')

    # fitz 旧包名：拷一份同名 shim，保证 `import fitz` 也能用
    fitz_dst = os.path.join(dist, 'fitz')
    fitz_src = os.path.join(SP, 'fitz')
    if os.path.isdir(fitz_src):
        os.makedirs(fitz_dst, exist_ok=True)
        for fn in os.listdir(fitz_src):
            if fn.endswith('.py'):
                shutil.copy2(os.path.join(fitz_src, fn), os.path.join(fitz_dst, fn))

    total = size_of(dst)
    print(f'  pymupdf: 补入 {n} 个文件（{mb(total)}）')
    return total


def prune_cv2(dist):
    src = os.path.join(SP, 'cv2')
    dst = os.path.join(dist, 'cv2')
    if os.path.isdir(dst):
        # Nuitka 已带回 cv2，只需剔除用不到的部分
        pass
    elif os.path.isdir(src):
        # 完全没带回：整目录复制后剔除冗余
        shutil.copytree(src, dst)
    else:
        print('  [跳过] 系统未安装 opencv')
        return 0

    saved = 0
    for name in CV2_DROP:
        p = os.path.join(dst, name)
        if os.path.isdir(p):
            saved += size_of(p)
            shutil.rmtree(p, ignore_errors=True)
            print(f'  cv2: 删除目录 {name}（{mb(saved) if saved else "0 MB"}）')
        elif os.path.isfile(p):
            saved += os.path.getsize(p)
            os.remove(p)
            print(f'  cv2: 删除 {name}（{mb(os.path.getsize(p)) if os.path.exists(p) else ""}）')

    total = size_of(dst)
    print(f'  cv2: 保留 {mb(total)}（节省约 {mb(saved)}）')
    return total


def main():
    dist = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, 'build', 'app_pyside.dist')
    if not os.path.isdir(dist):
        print(f'目录不存在：{dist}')
        return 1

    print('后置处理：')
    before = size_of(dist)
    copy_pymupdf(dist)
    prune_cv2(dist)
    after = size_of(dist)

    print(f'\n  处理前 {mb(before)} → 处理后 {mb(after)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
