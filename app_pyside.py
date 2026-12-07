# -*- coding: utf-8 -*-
"""国自然结题报告下载器 —— PySide6（NaiveUI 风格）入口。

运行：python app_pyside.py
或直接双击 启动.pyw（会自动选它；PySide6 缺失时回退到 tkinter 版）。
"""
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)


def _set_app_user_model_id():
    """让任务栏使用本程序图标，而不是 Python 的图标"""
    if os.name != 'nt':
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            'NSFC.ReportDownloader.1')
    except Exception:                              # noqa: BLE001
        pass


def _selftest():
    """打包后的自检：验证 Qt、UI 模块、图标资源、OCR 模型、PyMuPDF 是否齐全。

    用法：NSFC-Report-Downloader.exe --selftest
    结果写入 exe 同目录的 selftest.txt（无权限时写临时目录），退出码 0=全通过。
    """
    import tempfile
    import traceback
    from PIL import Image, ImageDraw, ImageFont

    lines = []
    ok = True

    def check(name, fn):
        nonlocal ok
        try:
            lines.append(f'[OK]   {name}: {fn()}')
        except Exception as e:                     # noqa: BLE001
            ok = False
            lines.append(f'[FAIL] {name}: {e}')
            lines.append(traceback.format_exc())

    def _versions():
        import numpy
        import PIL
        import PySide6
        import qfluentwidgets
        return (f'PySide6 {PySide6.__version__}, '
                f'qfluentwidgets {qfluentwidgets.__version__}, '
                f'numpy {numpy.__version__}, Pillow {PIL.__version__}')

    def _opencv_slim():
        """确认 opencv 只保留了 OCR 必需的检测内核。

        cv2 无法完全去掉：RapidOCR 的检测后处理要用 cv2.resize / dilate /
        findContours / minAreaRect / warpPerspective。但它的视频编解码后端
        opencv_videoio_ffmpeg（约 40MB）本程序永远用不到，打包时应被剔除。
        """
        import glob
        try:
            import cv2
        except Exception as e:                     # noqa: BLE001
            raise RuntimeError(f'cv2 不可用，OCR 将无法工作：{e}')
        root = os.path.dirname(os.path.abspath(cv2.__file__))
        ff = glob.glob(os.path.join(root, 'opencv_videoio_ffmpeg*'))

        # 真正调一次 OCR 需要的 cv2 函数，确认内核可用
        import numpy as _np
        img = _np.zeros((32, 32), dtype=_np.uint8)
        cv2.resize(img, (16, 16))
        cv2.dilate(img, _np.ones((3, 3), dtype=_np.uint8))
        cv2.findContours(img, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

        if ff:
            # 源码运行时 ffmpeg 属于系统安装的 opencv，天然存在，不算问题；
            # 打包产物里应该已被 scripts/prune_dist.py 剔除。
            if '__compiled__' in globals():
                raise RuntimeError(
                    f'ffmpeg 视频后端未被剔除：{os.path.basename(ff[0])}')
            return f'cv2 {cv2.__version__} 内核可用（源码模式，未做裁剪）'
        return f'cv2 {cv2.__version__} 内核可用，已剔除 ffmpeg 视频后端'

    def _qt_widgets():
        """真正实例化一遍 Fluent 控件，验证 Qt 插件与库文件齐全。

        自检入口本身没有创建 QApplication，这里临时建一个（offscreen 模式，
        不弹窗），用完销毁。
        """
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        own = QApplication.instance() is None
        inst = QApplication(sys.argv) if own else QApplication.instance()
        from qfluentwidgets import (CaptionLabel, LineEdit, PrimaryPushButton,
                                    ProgressBar, SwitchButton)
        made = [CaptionLabel('x'), LineEdit(), PrimaryPushButton('y'),
                SwitchButton(), ProgressBar()]
        for w in made:
            w.deleteLater()
        inst.processEvents()
        if own:
            inst.quit()
        return f'Fluent 控件实例化正常（{len(made)} 个）'

    def _ui():
        import ui.pages  # noqa: F401
        import ui.organisms  # noqa: F401
        return 'UI 模块导入正常'

    def _resource():
        from resources import asset
        p = asset('nsfc.ico')
        if not p:
            raise RuntimeError('未找到 assets/nsfc.ico')
        return p

    def _ocr_engine():
        import ocr
        good, msg = ocr.available()
        if not good:
            raise RuntimeError(msg)
        return msg

    def _ocr_run():
        import ocr
        img = Image.new('RGB', (520, 140), 'white')
        draw = ImageDraw.Draw(img)
        font = None
        for fp in (r'C:/Windows/Fonts/msyh.ttc', r'C:/Windows/Fonts/arial.ttf'):
            try:
                font = ImageFont.truetype(fp, 48)
                break
            except Exception:                      # noqa: BLE001
                pass
        if font is None:
            font = ImageFont.load_default()
        draw.text((20, 36), 'NSFC 12345', font=font, fill='black')
        items = ocr.ocr_page(img)
        if not items:
            raise RuntimeError('OCR 未识别出文字（模型可能缺失）')
        return f'识别 {len(items)} 行，首行 {items[0][0][:16]!r}'

    def _ocr_dlls():
        """ONNX Runtime 的 native DLL 与 OCR 模型文件是否都在"""
        import rapidocr_onnxruntime as _r
        # 打包后 __file__ 指向 dist 里的真实路径（find_spec 对编译模块不可靠）
        base = os.path.dirname(os.path.abspath(_r.__file__))
        models = os.path.join(base, 'models')
        need = ['ch_PP-OCRv4_det_infer.onnx', 'ch_PP-OCRv4_rec_infer.onnx']
        miss = [m for m in need if not os.path.isfile(os.path.join(models, m))]
        if miss:
            raise RuntimeError(f'缺少模型文件：{miss}（目录 {models}）')
        import onnxruntime
        return f'onnxruntime {onnxruntime.__version__}，模型 2 个齐全'

    def _pdf():
        import ocr
        pymupdf = ocr._pdf_lib()
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), 'selftest', fontsize=12)
        tmp = os.path.join(tempfile.gettempdir(), 'nsfc_selftest.pdf')
        doc.save(tmp)
        doc.close()
        again = pymupdf.open(tmp)
        n = len(again)
        again.close()
        return f'PyMuPDF 正常（{n} 页）'

    def _cleanup():
        """验证合成后清理中间图片的逻辑（含安全边界）"""
        import tempfile
        import nsfc_core as N
        with tempfile.TemporaryDirectory() as d:
            pdf = os.path.join(d, 'x.pdf')
            with open(pdf, 'wb') as f:
                f.write(b'%PDF-1.4' + b'0' * 64)
            pages = []
            for i in range(1, 4):
                p = os.path.join(d, f'x_p{i:03d}.png')
                Image.new('RGB', (20, 20)).save(p)
                pages.append((i, p, (20, 20)))
            rep = N.NsfcReport('x', out_dir=d, log=lambda *a: None)
            n, _ = rep.cleanup_images(pages, pdf, log=lambda *a: None)
            left = [f for f in os.listdir(d) if f.lower().endswith('.png')]
            if n != 3 or left:
                raise RuntimeError(f'清理异常：删除 {n} 个，残留 {left}')
            if not os.path.isfile(pdf):
                raise RuntimeError('PDF 被误删')
        return '清理 3/3 张图片，PDF 完好保留'

    check('Python 依赖', _versions)
    check('opencv 精简', _opencv_slim)
    check('UI 模块', _ui)
    check('图标资源', _resource)
    check('Fluent 控件', _qt_widgets)
    check('OCR 引擎', _ocr_engine)
    check('OCR 资源', _ocr_dlls)
    check('OCR 实际识别', _ocr_run)
    check('PDF 读写', _pdf)
    check('图片清理', _cleanup)

    report = '\n'.join(lines)
    if '__compiled__' in globals():                 # Nuitka 打包后
        base = os.path.dirname(os.path.abspath(sys.executable))
    else:
        base = APP_DIR
    try:
        out = os.path.join(base, 'selftest.txt')
        with open(out, 'w', encoding='utf-8') as f:
            f.write(report)
    except Exception:                              # noqa: BLE001
        out = os.path.join(tempfile.gettempdir(), 'nsfc_selftest_report.txt')
        with open(out, 'w', encoding='utf-8') as f:
            f.write(report)
    print(report)
    return 0 if ok else 1


def main():
    if '--selftest' in sys.argv:
        return _selftest()

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    _set_app_user_model_id()

    app = QApplication(sys.argv)
    app.setApplicationName('NSFC 结题报告下载器')
    app.setOrganizationName('NSFC')

    from resources import asset
    icon_path = asset('nsfc.ico')
    if icon_path:
        app.setWindowIcon(QIcon(icon_path))

    from ui.theme import apply_theme
    from ui.pages import MainWindow

    apply_theme(app)
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
