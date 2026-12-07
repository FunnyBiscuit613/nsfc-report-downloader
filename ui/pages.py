# -*- coding: utf-8 -*-
"""Pages / Templates —— 把 Organisms 装配成完整页面（Fluent Design）。

这一层是原子设计的最外层：只做布局编排、信号接线、状态流转，
不含具体控件绘制与业务实现。

窗口用 qfluentwidgets 的 FluentWindow：原生 Win11 云母 / 圆角 / 标题栏，
左侧导航切换「下载」与「关于」两页。
"""

import os
import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QScrollArea, QVBoxLayout,
                               QWidget)

from qfluentwidgets import (BodyLabel, CaptionLabel, FluentIcon as FIF,
                            FluentWindow, NavigationItemPosition, ScrollArea,
                            StrongBodyLabel, SubtitleLabel)

from . import tokens as T
from .theme import scrollbar_qss
from .organisms import (CaptchaDialog, DownloadCard, HeaderBar, LogPanel, StatusDot,
                        NDialog, ResultCard, TipsCard)
from .worker import DownloadWorker


def _ocr_status():
    """OCR 是否可用。放在函数里导入，避免启动时就拉起重依赖。"""
    try:
        import ocr as _ocr
        return _ocr.available()
    except Exception as e:                         # noqa: BLE001
        return False, str(e)


def _default_dir():
    p = os.path.join(os.path.expanduser('~'), 'Downloads')
    return p if os.path.isdir(p) else os.path.abspath('.')


class DownloadPage(QWidget):
    """下载页：左侧设置 + 结果，右侧日志"""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window_ = window
        self.worker = None
        self._last_pdf = ''
        self.setObjectName('DownloadPage')

        OCR_OK, OCR_MSG = _ocr_status()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(HeaderBar(OCR_OK, OCR_MSG))

        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(24, 18, 24, 20)
        bl.setSpacing(16)

        # ---- 左列：设置 + 结果 + 说明（可滚动） ----
        left_wrap = QWidget()
        left = QVBoxLayout(left_wrap)
        left.setContentsMargins(0, 0, 8, 0)
        left.setSpacing(14)

        self.card = DownloadCard(_default_dir(), OCR_OK, OCR_MSG)
        self.result = ResultCard()
        self.tips = TipsCard()
        left.addWidget(self.card)
        left.addWidget(self.result)
        left.addWidget(self.tips)
        left.addStretch(1)

        self.left_scroll = ScrollArea()
        self.left_scroll.setWidgetResizable(True)
        self.left_scroll.setFrameShape(QFrame.NoFrame)
        self.left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.left_scroll.setWidget(left_wrap)
        self.left_scroll.setStyleSheet(
            'QScrollArea { background: transparent; border: none; }'
            + scrollbar_qss())

        self.log = LogPanel()
        bl.addWidget(self.left_scroll, 5)
        bl.addWidget(self.log, 6)
        outer.addWidget(body, 1)

        # 底部状态条
        self.state_label = None
        self.footer = QWidget()
        fl = QHBoxLayout(self.footer)
        fl.setContentsMargins(24, 0, 24, 10)
        fl.setSpacing(8)
        self.footer_dot = StatusDot(T.SUCCESS, 8)
        fl.addWidget(self.footer_dot)
        self.footer_text = CaptionLabel('就绪')
        self.footer_text.setStyleSheet(f'color: {T.TEXT_3}; font-size: 12px;')
        fl.addWidget(self.footer_text)
        fl.addStretch(1)
        hint = CaptionLabel('Pillow · numpy · RapidOCR · PyMuPDF · PySide6')
        hint.setStyleSheet(f'color: {T.TEXT_4}; font-size: 12px;')
        fl.addWidget(hint)
        outer.addWidget(self.footer)

        # ---- 接线 ----
        self.card.start_clicked.connect(self.start)
        self.card.open_dir_clicked.connect(
            lambda: self._open_dir(self.card.values()['out']))
        self.card.clear_clicked.connect(self._clear)
        self.card.input_url.textChanged.connect(
            lambda: self.card.set_invalid_url(False))
        self.result.open_pdf_clicked.connect(self._open_last_pdf)
        self.result.open_dir_clicked.connect(
            lambda: self._open_dir(self.card.values()['out']))

    # ------------------------------------------------------------------ #
    def start(self):
        v = self.card.values()
        if not v['url']:
            self.card.set_invalid_url(True)
            NDialog('缺少报告链接',
                    '请先粘贴结题报告详情页链接，或填写 32 位项目 ID。',
                    'warning', parent=self.window_).exec()
            return

        out = v['out'] or _default_dir()
        try:
            os.makedirs(out, exist_ok=True)
        except Exception as e:                     # noqa: BLE001
            NDialog('目录不可用', f'无法创建保存目录：\n{out}\n\n{e}',
                    'error', parent=self.window_).exec()
            return

        self.result.setVisible(False)
        self.card.set_running(True)
        self.card.set_status('正在启动…', 'run')
        self.set_task_state('任务进行中', 'run')
        self.log.append('=' * 52)
        self.log.append(f'开始任务：{out}')

        self.worker = DownloadWorker(v['url'], out, v['manual'], v['ocr'],
                                     keep_images=not v['clean'], parent=self)
        self.worker.log.connect(self.log.append)
        self.worker.progress.connect(
            lambda i, t: self.card.set_progress(i, t, '下载'))
        self.worker.ocr_progress.connect(
            lambda i, t: self.card.set_progress(i, t, 'OCR'))
        self.worker.phase.connect(self._on_phase)
        self.worker.captcha_requested.connect(self._on_captcha)
        self.worker.finished_ok.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_phase(self, phase):
        text = {'download': '正在下载页面',
                'ocr': '正在识别文字',
                'pdf': '正在合成 PDF'}
        msg = text.get(phase, '处理中…')
        self.card.set_status(msg, 'run')
        self.set_task_state(msg, 'run')

    def _on_captcha(self, bg_bytes, jig_bytes):
        dlg = CaptchaDialog(bg_bytes, jig_bytes, self.window_)
        ok = dlg.exec()
        if self.worker:
            self.worker.provide_captcha(dlg.pos if ok else None)

    def _on_done(self, r):
        self.card.set_running(False)
        self.card.progress.setValue(100)
        self.card.phase.setText('')
        if r['failed']:
            self.card.set_status(f"完成，缺失 {len(r['failed'])} 页", 'err')
            self.set_task_state('完成（有缺失页）', 'err')
        else:
            self.card.set_status(f"完成，共 {r['total']} 页", 'ok')
            self.set_task_state('完成', 'ok')

        self.result.show_result(r)
        self.tips.setVisible(False)
        self.left_scroll.verticalScrollBar().setValue(0)
        self._last_pdf = r['pdf']

        if self.card.values()['open_pdf'] and os.path.isfile(r['pdf']):
            try:
                os.startfile(r['pdf'])              # noqa: S606
            except Exception:                       # noqa: BLE001
                pass

    def _on_failed(self, msg):
        self.card.set_running(False)
        self.card.set_status('任务失败', 'err')
        self.set_task_state('任务失败', 'err')
        self.log.append(f'[错误] {msg}')
        NDialog('下载失败', msg, 'error', parent=self.window_).exec()

    # ------------------------------------------------------------------ #
    def _open_dir(self, path):
        if path and os.path.isdir(path):
            os.startfile(path)                      # noqa: S606

    def _open_last_pdf(self):
        p = self._last_pdf
        if p and os.path.isfile(p):
            os.startfile(p)                         # noqa: S606

    def _clear(self):
        self.card.input_url.clear()
        self.card.set_invalid_url(False)
        self.log.clear_log()
        self.card.progress.setValue(0)
        self.card.phase.setText('')
        self.card.set_status('就绪', 'idle')
        self.result.setVisible(False)
        self.tips.setVisible(True)
        self.set_task_state('就绪', 'ok')

    def set_state_label(self, label):
        """兼容旧接口：MainWindow 传入自己的状态标签时，这里保持独立的状态条。

        页面内部已有 footer 状态条，因此这里只做兼容占位，不重复显示。
        """
        self.state_label = label

    def set_task_state(self, text, tone='ok'):
        """更新页脚状态条（圆点 + 文字）"""
        color = T.TONE_COLORS.get(tone, T.TEXT_3)
        self.footer_dot.set_color(color)
        self.footer_text.setText(text)
        self.footer_text.setStyleSheet(f'color: {color}; font-size: 12px;')

    def is_busy(self):
        return self.worker is not None and self.worker.isRunning()


class AboutPage(QWidget):
    """关于页：版本、技术栈、依赖体积说明"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('AboutPage')

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 28, 36, 28)
        lay.setSpacing(16)

        lay.addWidget(SubtitleLabel('关于本程序'))
        lay.addWidget(BodyLabel(
            '国自然（NSFC）结题报告全文抓取工具：解析详情页链接 → 自动过图形码 → '
            '逐页抓取报告图片 → 合成 PDF，可选叠加 OCR 不可见文字层，'
            '让扫描件也能搜索与复制。'))

        from . import __version__
        rows = [
            ('版本', __version__),
            ('界面', 'PySide6 + QFluentWidgets（Fluent Design / Win11 云母）'),
            ('网络', 'Python 标准库 urllib（无第三方 HTTP 依赖）'),
            ('图像', 'Pillow + numpy'),
            ('PDF', 'PyMuPDF'),
            ('OCR', 'RapidOCR（ONNX Runtime，CPU 即可，无需 Tesseract）'),
            ('打包', 'Nuitka standalone'),
        ]
        card = QWidget()
        card.setStyleSheet(
            f'background: {T.BG_CARD}; border: 1px solid {T.BORDER_SOFT};'
            f'border-radius: {T.RADIUS_LG}px;')
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 16, 20, 16)
        cl.setSpacing(10)
        for k, v in rows:
            row = QHBoxLayout()
            row.setSpacing(16)
            key = CaptionLabel(k)
            key.setFixedWidth(52)
            key.setStyleSheet(f'color: {T.TEXT_3}; font-size: 12px;')
            val = BodyLabel(v)
            val.setWordWrap(True)
            val.setStyleSheet(f'color: {T.TEXT_2}; font-size: 13px;')
            row.addWidget(key, 0, Qt.AlignTop)
            row.addWidget(val, 1)
            cl.addLayout(row)
        lay.addWidget(card)

        note = CaptionLabel(
            '仅用于个人科研资料整理，请遵守数据来源网站的使用条款，'
            '不要用于批量分发或商业用途。')
        note.setWordWrap(True)
        note.setStyleSheet(f'color: {T.TEXT_4}; font-size: 12px;')
        lay.addWidget(note)
        lay.addStretch(1)


class MainWindow(FluentWindow):
    """主窗口：Fluent 导航容器"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle('NSFC 结题报告下载器')
        self.resize(1180, 800)
        self.setMinimumSize(1000, 680)
        self.setMicaEffectEnabled(True)

        try:
            from PySide6.QtGui import QIcon
            from resources import asset
            ico = asset('nsfc.ico')
            if ico:
                self.setWindowIcon(QIcon(ico))
        except Exception:                           # noqa: BLE001
            pass

        self.download_page = DownloadPage(self)
        self.about_page = AboutPage()

        self.addSubInterface(self.download_page, FIF.DOWNLOAD,
                             '下载', NavigationItemPosition.TOP)
        self.addSubInterface(self.about_page, FIF.INFO,
                             '关于', NavigationItemPosition.BOTTOM)

        self._center_on_screen()

    def _center_on_screen(self):
        try:
            from PySide6.QtGui import QGuiApplication
            scr = QGuiApplication.primaryScreen().availableGeometry()
            self.move(scr.center() - self.rect().center())
        except Exception:                           # noqa: BLE001
            pass

    def set_task_state(self, text, tone='ok'):
        """转发到下载页的页脚状态条"""
        self.download_page.set_task_state(text, tone)

    def closeEvent(self, e):
        if self.download_page.is_busy():
            NDialog('任务进行中',
                    '下载或识别尚未结束，请等待完成后再关闭窗口。',
                    'warning', parent=self).exec()
            e.ignore()
            return
        super().closeEvent(e)
