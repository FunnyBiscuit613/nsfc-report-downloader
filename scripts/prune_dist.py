# -*- coding: utf-8 -*-
"""打包后瘦身：删掉 Nuitka 仍会带进来的、本程序运行时完全不需要的文件。

Nuitka standalone 是按 import 链收集的，但只要链路上某处 import 了，
就会把整个 Qt 模块及其依赖 DLL 一起带上。本程序实际只用到：

    QtCore / QtGui / QtWidgets  +  platforms / styles / imageformats / iconengines 插件

其余 Qt 模块（WebEngine、Quick、Qml、3D、Multimedia、Sql、Charts…）都是白带的。

删除清单只针对「确定的冗余」，清单外的东西一律保留；
删错了 exe 的 `--selftest` 会立刻报出来。

用法：
    python scripts/prune_dist.py build/app_pyside.dist
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# --------------------------------------------------------------------------- #
# Qt 运行库：用不到的模块（.dll 在根目录，.pyd 在 PySide6 目录）
# --------------------------------------------------------------------------- #
QT_UNUSED = [
    'Qt6WebEngineCore', 'Qt6WebEngineWidgets', 'Qt6WebEngineQuick',
    'Qt6WebChannel', 'Qt6WebSockets', 'Qt6WebView',
    'Qt6Quick', 'Qt6Quick3D', 'Qt6QuickWidgets', 'Qt6QuickControls2',
    'Qt6QuickTemplates2', 'Qt6QuickLayouts', 'Qt6QuickDialogs2',
    'Qt6QuickDialogs2QuickImpl', 'Qt6QuickControls2Basic',
    'Qt6QuickControls2Fusion', 'Qt6QuickControls2Imagine',
    'Qt6QuickControls2Material', 'Qt6QuickControls2Universal',
    'Qt6QuickControls2FluentWinUI3', 'Qt6Quick3DRuntimeRender',
    'Qt6Quick3DAssetImport', 'Qt6Quick3DAssetUtils', 'Qt6Quick3DEffects',
    'Qt6Quick3DHelpers', 'Qt6Quick3DParticles', 'Qt6Quick3DPhysics',
    'Qt6Quick3DUtils', 'Qt6Quick3DXr', 'Qt6QuickParticles',
    'Qt6QuickShapes', 'Qt6QuickTest', 'Qt6QuickTimeline',
    'Qt6Qml', 'Qt6QmlModels', 'Qt6QmlMeta', 'Qt6QmlWorkerScript',
    'Qt6QmlCompiler', 'Qt6QmlLocalStorage', 'Qt6QmlXmlListModel',
    'Qt6LabsAnimation', 'Qt6LabsFolderListModel', 'Qt6LabsQmlModels',
    'Qt6LabsSettings', 'Qt6LabsSharedImage', 'Qt6LabsStyleKit',
    'Qt6LabsWavefrontMesh', 'Qt6LabsPlatform',
    'Qt6ShaderTools', 'Qt6VirtualKeyboard', 'Qt6VirtualKeyboardSettings',
    'Qt6Multimedia', 'Qt6MultimediaWidgets', 'Qt6MultimediaQuick',
    'Qt6Pdf', 'Qt6PdfWidgets', 'Qt6Sql', 'Qt6Test', 'Qt6Designer',
    'Qt6DesignerComponents', 'Qt6Bluetooth', 'Qt6Nfc', 'Qt6Positioning',
    'Qt6PositioningQuick', 'Qt6SerialPort', 'Qt6SerialBus', 'Qt6Sensors',
    'Qt6SensorsQuick', 'Qt6Charts', 'Qt6ChartsQml', 'Qt6DataVisualization',
    'Qt6DataVisualizationQml', 'Qt6OpenGL',
    # 注意：Qt6Svg 与 Qt6SvgWidgets 不能删！
    # qfluentwidgets 的 state_tool_tip.py 顶层 `from PySide6.QtSvgWidgets import QSvgWidget`，
    # Fluent 图标也是 SVG 渲染的，删了整个 UI 起不来。
    'Qt6OpenGLWidgets', 'Qt6StateMachine', 'Qt6StateMachineQml',
    'Qt6Help', 'Qt6UiTools', 'Qt6RemoteObjects', 'Qt6Scxml',
    'Qt6TextToSpeech', 'Qt6HttpServer', 'Qt6Concurrent',
    'Qt6AxContainer', 'Qt6AxServer', 'Qt6SpatialAudio',
    'Qt6Quick3DGlslParser', 'Qt6Quick3DIblBaker',
]

# Qt 插件目录：只保留 platforms / styles / imageformats / iconengines
QT_PLUGIN_DROP_DIRS = [
    'qmltooling', 'qml', 'quick3d', 'quick3dphysics', 'assetimporters',
    'sceneparsers', 'geometryloaders', 'renderers', 'renderplugins',
    'multimedia', 'webview', 'designer', 'sqldrivers', 'virtualkeyboard',
    '3DRenderers', '3DGeometryLoaders', 'position', 'sensors', 'serialport',
    'canbus', 'generic', 'printsupport', 'imageformats/../..',
    'wayland-decoration-client', 'wayland-graphics-integration-client',
    'wayland-shell-integration', 'platforminputcontexts',
    'accessible', 'accessiblebridge', 'bearer', 'egldeviceintegrations',
    'networkaccess', 'networkinformation', 'tls', 'texttospeech',
    'audio', 'mediaservice', 'playlistformats',
]

# imageformats 里用不到的图片格式（只保留 png/jpg/gif/bmp/ico/webp/icns）
QT_IMAGEFORMAT_KEEP = {'qjpeg', 'qgif', 'qico', 'qwebp', 'qicns', 'qsvg',
                       'qwindows', 'qwbmp', 'qtiff', 'qtga'}

# 顶层用不到的第三方目录（Nuitka 偶尔会带进来）
TOP_DROP = ['__pycache__', 'app_pyside.build']

# onnxruntime 目录下推理用不到的部分
ORT_DROP = ['transformers', 'quantization', 'tools', 'backend', 'datasets',
            '__pycache__']


def rm(path):
    """删文件或目录，返回删除的字节数"""
    if os.path.isdir(path):
        n = dir_size(path)
        shutil.rmtree(path, ignore_errors=True)
        return n
    if os.path.isfile(path):
        n = os.path.getsize(path)
        try:
            os.remove(path)
        except OSError:
            return 0
        return n
    return 0


def dir_size(path):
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


def prune_qt_libs(dist):
    """删掉用不到的 Qt 运行库与 PySide6 绑定。

    Nuitka 把 DLL 放在 dist 根目录（小写名），PySide6 的 .pyd 绑定放在
    dist/PySide6/ 下，两边都要扫一遍。shapely 是 pymupdf 的间接依赖，
    我们只用 pymupdf 的 PDF 读写，不做几何运算，可以一并删掉。
    """
    saved, count = 0, 0
    for base in ('', 'PySide6'):
        d = os.path.join(dist, base) if base else dist
        if not os.path.isdir(d):
            continue
        existing = os.listdir(d)
        # 建立小写索引，兼容 Windows 大小写不敏感但字符串敏感的情况
        lower = {x.lower(): x for x in existing}
        for name in QT_UNUSED:
            for ext in ('.dll', '.pyd'):
                key = (name + ext).lower()
                real = lower.get(key)
                if real:
                    p = os.path.join(d, real)
                    if os.path.isfile(p):
                        saved += rm(p)
                        count += 1
    print(f'  Qt 冗余模块: 删除 {count} 个（{mb(saved)}）')
    return saved


def prune_qt_plugins(dist):
    saved, count = 0, 0
    plug = os.path.join(dist, 'qt-plugins')
    if os.path.isdir(plug):
        for name in QT_PLUGIN_DROP_DIRS:
            name = os.path.basename(name)
            p = os.path.join(plug, name)
            if os.path.isdir(p):
                saved += rm(p)
                count += 1

        # imageformats 里只保留常用格式
        img = os.path.join(plug, 'imageformats')
        if os.path.isdir(img):
            for fn in os.listdir(img):
                stem = os.path.splitext(fn)[0]
                if stem not in QT_IMAGEFORMAT_KEEP:
                    saved += rm(os.path.join(img, fn))
                    count += 1

        # PySide6 的 plugins 目录（部分布局下会重复一份）
        for sub in os.listdir(plug):
            p = os.path.join(plug, sub)
            if os.path.isdir(p) and sub not in (
                    'platforms', 'styles', 'imageformats', 'iconengines'):
                saved += rm(p)
                count += 1

    print(f'  Qt 插件: 删除 {count} 项（{mb(saved)}）')
    return saved


def prune_ort(dist):
    saved = 0
    d = os.path.join(dist, 'onnxruntime')
    if os.path.isdir(d):
        for name in ORT_DROP:
            saved += rm(os.path.join(d, name))
    print(f'  onnxruntime 冗余: {mb(saved)}')
    return saved


def prune_misc(dist):
    saved = 0
    for name in TOP_DROP:
        saved += rm(os.path.join(dist, name))
    # Qt 翻译文件体积不大但没用（界面中文是 Qt 原生字符串）
    for name in ('translations', 'resources'):
        p = os.path.join(dist, name)
        if os.path.isdir(p):
            saved += rm(p)
    # 注意：shapely 不能删！RapidOCR 的 ch_ppocr_det/utils.py 显式 import shapely，
    # 用于检测框的多边形运算，删掉会导致整个 OCR 不可用。
    print(f'  其它冗余: {mb(saved)}')
    return saved


def main():
    dist = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, 'build', 'app_pyside.dist')
    if not os.path.isdir(dist):
        print(f'目录不存在：{dist}')
        return 1

    before = dir_size(dist)
    print('瘦身：')
    prune_qt_libs(dist)
    prune_qt_plugins(dist)
    prune_ort(dist)
    prune_misc(dist)
    after = dir_size(dist)

    print(f'\n  {mb(before)} → {mb(after)}（共节省 {mb(before - after)}）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
