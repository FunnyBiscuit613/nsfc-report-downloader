# -*- coding: utf-8 -*-
"""Organisms —— 有业务含义的复合区块（Fluent Design）。

对应原子设计中的 Organisms：品牌头、下载设置卡、日志面板、结果卡、
使用说明、以及两个对话框（人工验证 / 通用提示）。
每个 Organism 只通过信号对外沟通，页面层负责编排。
"""

import os

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QPlainTextEdit, QSizePolicy, QVBoxLayout,
                               QWidget)

from qfluentwidgets import (BodyLabel, CaptionLabel, CardWidget, CheckBox,
                            Dialog, LineEdit, MessageBoxBase, PrimaryPushButton,
                            ProgressBar, PushButton, StrongBodyLabel,
                            SubtitleLabel, SwitchButton, TextEdit,
                            TransparentPushButton)

from . import tokens as T


# --------------------------------------------------------------------------- #
# 通用小工具
# --------------------------------------------------------------------------- #
def _zh_switch(checked=True):
    """中文开关。qfluentwidgets 开源版不带翻译文件，tr('On') 会显示英文，
    这里显式指定中英文案。"""
    sw = SwitchButton()
    sw.setOnText('开')
    sw.setOffText('关')
    sw.setChecked(checked)
    return sw


def _divider(vertical=False):
    """1px 分隔线"""
    line = QFrame()
    line.setFixedHeight(1) if not vertical else line.setFixedWidth(1)
    line.setStyleSheet(f'background: {T.DIVIDER}; border: none;')
    return line


class FieldLabel(BodyLabel):
    """表单字段名"""

    def __init__(self, text='', parent=None):
        # FluentLabelBase 的 __init__ 被 singledispatchmethod 接管，
        # 子类里必须按 (text) / (parent) 两路分别调用，不能直接透传两个位置参数。
        if parent is None:
            super().__init__(text)
        else:
            super().__init__(text, parent)
        self.setStyleSheet(f'color: {T.TEXT_2}; font-size: 13px;')


class StatusDot(QWidget):
    """状态圆点"""

    def __init__(self, color=T.TEXT_4, diameter=8, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self._d = diameter
        self.setFixedSize(diameter, diameter)

    def set_color(self, color):
        self._color = QColor(color)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(0, 0, self._d, self._d)


class PathPicker(QWidget):
    """路径输入 + 浏览按钮"""

    def __init__(self, path='', parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        self.edit = LineEdit()
        self.edit.setText(path)
        self.edit.setFixedHeight(T.CONTROL_H)
        self.edit.setPlaceholderText('选择保存报告的文件夹')

        self.btn = PushButton('浏览…')
        self.btn.setFixedHeight(T.CONTROL_H)
        self.btn.clicked.connect(self._browse)

        lay.addWidget(self.edit, 1)
        lay.addWidget(self.btn)

    def _browse(self):
        start = self.path() or os.path.expanduser('~')
        p = QFileDialog.getExistingDirectory(self, '选择保存目录', start)
        if p:
            self.edit.setText(os.path.normpath(p))

    def path(self):
        return self.edit.text().strip()

    def set_path(self, p):
        self.edit.setText(p)

    def setEnabled(self, ok):                       # noqa: N802
        super().setEnabled(ok)
        self.edit.setEnabled(ok)
        self.btn.setEnabled(ok)


# --------------------------------------------------------------------------- #
# 品牌头
# --------------------------------------------------------------------------- #
class HeaderBar(QWidget):
    def __init__(self, ocr_ok=True, ocr_text='', parent=None):
        super().__init__(parent)
        self.setFixedHeight(78)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(24, 0, 24, 0)
        lay.setSpacing(14)

        logo = QLabel('N')
        logo.setObjectName('Logo')
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignCenter)
        lay.addWidget(logo)

        box = QVBoxLayout()
        box.setSpacing(2)
        box.addWidget(SubtitleLabel('NSFC 结题报告下载器'))
        sub = CaptionLabel('国家自然科学基金 · 结题报告全文抓取与 PDF 合成')
        sub.setStyleSheet(f'color: {T.TEXT_3};')
        box.addWidget(sub)
        lay.addLayout(box)
        lay.addStretch(1)

        # OCR 引擎状态
        dot = StatusDot(T.SUCCESS if ocr_ok else T.WARNING, 8)
        lay.addWidget(dot)
        state = CaptionLabel('OCR 已就绪' if ocr_ok else 'OCR 未安装')
        state.setStyleSheet(
            f'color: {T.SUCCESS if ocr_ok else T.WARNING}; font-size: 12px;')
        lay.addWidget(state)
        if not ocr_ok and ocr_text:
            state.setToolTip(ocr_text)

        ver = CaptionLabel('v1.3')
        ver.setStyleSheet(f'color: {T.TEXT_4}; font-size: 12px;')
        lay.addSpacing(6)
        lay.addWidget(ver)


# --------------------------------------------------------------------------- #
# 卡片基类：标题 + 副标题 + 内容区
# --------------------------------------------------------------------------- #
class SectionCard(CardWidget):
    def __init__(self, title, subtitle='', parent=None):
        super().__init__(parent)
        self.setBorderRadius(T.RADIUS_LG)

        self.vbox = QVBoxLayout(self)
        self.vbox.setContentsMargins(T.CARD_PAD, T.CARD_PAD - 4, T.CARD_PAD,
                                     T.CARD_PAD - 2)
        self.vbox.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(8)
        tbox = QVBoxLayout()
        tbox.setSpacing(3)
        tbox.addWidget(StrongBodyLabel(title))
        if subtitle:
            sub = CaptionLabel(subtitle)
            sub.setStyleSheet(f'color: {T.TEXT_3}; font-size: 12px;')
            tbox.addWidget(sub)
        head.addLayout(tbox)
        head.addStretch(1)
        self._head = head
        self.vbox.addLayout(head)

    def add_head_widget(self, w):
        self._head.addWidget(w)


# --------------------------------------------------------------------------- #
# 下载设置卡片
# --------------------------------------------------------------------------- #
class DownloadCard(SectionCard):
    start_clicked = Signal()
    open_dir_clicked = Signal()
    clear_clicked = Signal()

    def __init__(self, default_dir='', ocr_ok=True, ocr_text='', parent=None):
        super().__init__('下载设置',
                         '粘贴项目详情页链接，或直接填 32 位项目 ID', parent)

        # 报告链接
        self.input_url = LineEdit()
        self.input_url.setFixedHeight(T.CONTROL_H)
        self.input_url.setPlaceholderText('https://kd.nsfc.cn/finalDetails?id=…')
        self.input_url.setClearButtonEnabled(True)
        self.vbox.addWidget(FieldLabel('报告链接 / ID'))
        self.vbox.addWidget(self.input_url)

        # 保存目录
        self.picker_dir = PathPicker(default_dir)
        self.vbox.addWidget(FieldLabel('保存目录'))
        self.vbox.addWidget(self.picker_dir)

        # 开关（Fluent SwitchButton 自带「开/关」文字，无需额外标注）
        self.chk_manual = _zh_switch(True)
        self.vbox.addWidget(self._switch_row(
            '人工验证兜底', '自动过滑块失败时，弹窗让你手动点选缺口', self.chk_manual))

        self.chk_ocr = _zh_switch(ocr_ok)
        self.chk_ocr.setEnabled(ocr_ok)
        row = self._switch_row(
            '生成可搜索 PDF（OCR）',
            '叠加不可见文字层，版式不变但可搜索 / 复制', self.chk_ocr)
        if not ocr_ok:
            row.setToolTip(ocr_text or '未安装 OCR 引擎')
        self.vbox.addWidget(row)

        self.chk_open = _zh_switch(True)
        self.vbox.addWidget(self._switch_row(
            '完成后打开 PDF', '任务结束时自动用系统默认阅读器打开', self.chk_open))

        # 默认打开：合成 PDF 后删掉中间图片，只留成品
        self.chk_clean = _zh_switch(True)
        self.vbox.addWidget(self._switch_row(
            '合成后删除图片', 'PDF 校验通过后清理中间页面图片，只保留成品 PDF', self.chk_clean))

        self.vbox.addWidget(_divider())

        # 操作行
        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_start = PrimaryPushButton('开始下载')
        self.btn_start.setMinimumWidth(112)
        self.btn_open = PushButton('打开目录')
        self.btn_clear = TransparentPushButton('清空')
        self.btn_start.clicked.connect(self.start_clicked)
        self.btn_open.clicked.connect(self.open_dir_clicked)
        self.btn_clear.clicked.connect(self.clear_clicked)
        row.addWidget(self.btn_start)
        row.addWidget(self.btn_open)
        row.addWidget(self.btn_clear)
        row.addStretch(1)
        self.vbox.addLayout(row)

        # 进度
        self.progress = ProgressBar()
        self.progress.setValue(0)
        self.vbox.addWidget(self.progress)

        st = QHBoxLayout()
        st.setSpacing(8)
        self.dot = StatusDot(T.TEXT_4, 8)
        self.status = CaptionLabel('就绪')
        self.status.setStyleSheet(f'color: {T.TEXT_3}; font-size: 12px;')
        st.addWidget(self.dot)
        st.addWidget(self.status)
        st.addStretch(1)
        self.phase = CaptionLabel('')
        self.phase.setStyleSheet(f'color: {T.TEXT_4}; font-size: 12px;')
        st.addWidget(self.phase)
        self.vbox.addLayout(st)

    @staticmethod
    def _switch_row(title, desc, switch):
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(12)
        box = QVBoxLayout()
        box.setSpacing(2)
        box.addWidget(FieldLabel(title))
        d = CaptionLabel(desc)
        d.setStyleSheet(f'color: {T.TEXT_4}; font-size: 12px;')
        d.setWordWrap(True)
        box.addWidget(d)
        lay.addLayout(box, 1)
        lay.addWidget(switch, 0, Qt.AlignVCenter)
        return w

    # ---------- 对外状态 ----------
    def values(self):
        return {
            'url': self.input_url.text().strip(),
            'out': self.picker_dir.path(),
            'manual': self.chk_manual.isChecked(),
            'ocr': self.chk_ocr.isChecked(),
            'open_pdf': self.chk_open.isChecked(),
            'clean': self.chk_clean.isChecked(),
        }

    def set_path(self, p):
        self.picker_dir.set_path(p)

    def set_running(self, running: bool):
        self.input_url.setEnabled(not running)
        self.picker_dir.setEnabled(not running)
        for w in (self.chk_manual, self.chk_ocr, self.chk_open, self.chk_clean):
            w.setEnabled(not running)
        self.btn_start.setEnabled(not running)
        self.btn_start.setText('下载中…' if running else '开始下载')
        if running:
            self.progress.setValue(0)

    def set_progress(self, i, total, phase_text=''):
        total = max(1, total)
        self.progress.setValue(int(100 * i / total))
        if phase_text:
            self.phase.setText(f'{phase_text} {i}/{total}')
        self.status.setText(f'正在处理第 {i}/{total} 页…')

    def set_status(self, text, tone='idle'):
        color = T.TONE_COLORS.get(tone, T.TEXT_3)
        self.dot.set_color(color)
        self.status.setText(text)
        self.status.setStyleSheet(f'color: {color}; font-size: 12px;')

    def set_invalid_url(self, bad=True):
        """链接为空时把输入框描边标红"""
        self.input_url.setStyleSheet(
            f'LineEdit {{ border: 1px solid {T.ERROR}; }}' if bad else '')


# --------------------------------------------------------------------------- #
# 日志面板
# --------------------------------------------------------------------------- #
class LogPanel(SectionCard):
    def __init__(self, parent=None):
        super().__init__('运行日志', '实时输出下载与识别过程', parent)

        tools = QWidget()
        tl = QHBoxLayout(tools)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(2)
        self.btn_copy = TransparentPushButton('复制')
        self.btn_clear = TransparentPushButton('清空')
        self.btn_copy.clicked.connect(self._copy)
        self.btn_clear.clicked.connect(lambda: self.view.clear())
        tl.addStretch(1)
        tl.addWidget(self.btn_copy)
        tl.addWidget(self.btn_clear)
        self.add_head_widget(tools)

        self.view = QPlainTextEdit()
        self.view.setObjectName('LogView')
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(4000)
        self.view.setPlaceholderText('等待任务开始…')
        self.view.setStyleSheet(
            f'QPlainTextEdit {{ background: {T.BG_CODE};'
            f' border: 1px solid {T.BORDER_SOFT};'
            f' border-radius: {T.RADIUS_MD}px; padding: 10px;'
            f' color: {T.TEXT_2}; font-family: {T.FONT_MONO}; font-size: 12px; }}')
        from .theme import log_qss
        self.view.setStyleSheet(log_qss())
        self.vbox.addWidget(self.view, 1)

        foot = QHBoxLayout()
        self.chk_auto = CheckBox('自动滚动')
        self.chk_auto.setChecked(True)
        foot.addWidget(self.chk_auto)
        foot.addStretch(1)
        self.count = CaptionLabel('0 行')
        self.count.setStyleSheet(f'color: {T.TEXT_4}; font-size: 12px;')
        foot.addWidget(self.count)
        self.vbox.addLayout(foot)

        self._lines = 0

    def append(self, text):
        self.view.appendPlainText(text)
        self._lines += 1
        if self._lines % 10 == 0:
            self.count.setText(f'{self._lines} 行')
        if self.chk_auto.isChecked():
            bar = self.view.verticalScrollBar()
            bar.setValue(bar.maximum())

    def clear_log(self):
        self.view.clear()
        self._lines = 0
        self.count.setText('0 行')

    def text(self):
        return self.view.toPlainText()

    def _copy(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.view.toPlainText())


# --------------------------------------------------------------------------- #
# 结果卡片
# --------------------------------------------------------------------------- #
class StatBox(QWidget):
    def __init__(self, label, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.value = SubtitleLabel('—')
        self.value.setStyleSheet(
            f'color: {T.TEXT_1}; font-size: 22px; font-weight: 600;')
        lab = CaptionLabel(label)
        lab.setStyleSheet(f'color: {T.TEXT_3}; font-size: 12px;')
        lay.addWidget(self.value)
        lay.addWidget(lab)

    def set_value(self, v, color=None):
        self.value.setText(str(v))
        if color:
            self.value.setStyleSheet(
                f'color: {color}; font-size: 22px; font-weight: 600;')


class ResultCard(SectionCard):
    open_pdf_clicked = Signal()
    open_dir_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__('下载结果', '', parent)
        self.setVisible(False)

        stats = QHBoxLayout()
        stats.setSpacing(32)
        self.st_total = StatBox('全文页数')
        self.st_ok = StatBox('成功下载')
        self.st_miss = StatBox('缺失页码')
        self.st_pdf = StatBox('PDF 页数')
        self.st_clean = StatBox('已清理图片')
        for w in (self.st_total, self.st_ok, self.st_miss, self.st_pdf,
                  self.st_clean):
            stats.addWidget(w)
        stats.addStretch(1)
        self.vbox.addLayout(stats)

        self.tip = CaptionLabel('')
        self.tip.setWordWrap(True)
        self.tip.setStyleSheet(f'color: {T.TEXT_3}; font-size: 12px;')
        self.tip.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.vbox.addWidget(self.tip)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_pdf = PrimaryPushButton('打开 PDF')
        self.btn_dir = PushButton('打开目录')
        self.btn_pdf.clicked.connect(self.open_pdf_clicked)
        self.btn_dir.clicked.connect(self.open_dir_clicked)
        row.addWidget(self.btn_pdf)
        row.addWidget(self.btn_dir)
        row.addStretch(1)
        self.vbox.addLayout(row)

    def show_result(self, r):
        self.setVisible(True)
        self.st_total.set_value(r['total'], T.TEXT_1)
        self.st_ok.set_value(r['ok'], T.SUCCESS)
        miss = '无' if not r['failed'] else '、'.join(map(str, r['failed']))
        self.st_miss.set_value(miss, T.ERROR if r['failed'] else T.SUCCESS)
        self.st_pdf.set_value(r['pdf_pages'], T.TEXT_1)

        parts = []
        if r.get('failed'):
            parts.append(f'缺失页：{miss}。可重新下载补齐。')
        suffix = '（含 OCR 文字层，可搜索 / 复制）' if r.get('ocr') else '（纯图片）'
        parts.append(f"文件：{r['pdf']}{suffix}")

        n_rm = r.get('images_removed') or 0
        if n_rm:
            size = (r.get('bytes_freed') or 0) / 1024 / 1024
            self.st_clean.set_value(n_rm, T.SUCCESS)
            parts.append(f'已删除 {n_rm} 个中间图片，释放 {size:.1f} MB。')
        else:
            self.st_clean.set_value('—', T.TEXT_4)

        self.tip.setText('\n'.join(parts))


# --------------------------------------------------------------------------- #
# 使用说明
# --------------------------------------------------------------------------- #
class TipsCard(SectionCard):
    def __init__(self, parent=None):
        super().__init__('使用说明', '三步完成下载', parent)

        tips = [
            ('1', '粘贴 kd.nsfc.cn 的详情页链接，或 32 位项目 ID'),
            ('2', '选择保存目录（默认「下载」文件夹）'),
            ('3', '点击开始下载，程序自动过图形码、逐页抓取并合成 PDF'),
            ('4', 'PDF 校验通过后自动删除中间图片，只保留成品 PDF'),
        ]
        for i, text in tips:
            row = QHBoxLayout()
            row.setSpacing(10)
            badge = QLabel(i)
            badge.setFixedSize(20, 20)
            badge.setAlignment(Qt.AlignCenter)
            badge.setStyleSheet(
                f'background: {T.PRIMARY_SOFT}; color: {T.PRIMARY};'
                f'border-radius: 10px; font-size: 11px; font-weight: 700;')
            row.addWidget(badge, 0, Qt.AlignTop)
            lab = CaptionLabel(text)
            lab.setWordWrap(True)
            lab.setStyleSheet(f'color: {T.TEXT_2}; font-size: 12px;')
            row.addWidget(lab, 1)
            self.vbox.addLayout(row)

        note = CaptionLabel(
            'OCR 文字层不改变版式，只让 PDF 可搜索 / 复制；不需要时关闭开关即可。'
            '「合成后删除图片」只在 PDF 校验通过后才清理，若校验失败会保留图片以便排查。'
            '下载过程中请勿关闭窗口。')
        note.setWordWrap(True)
        note.setStyleSheet(f'color: {T.TEXT_4}; font-size: 12px;')
        self.vbox.addWidget(note)


# --------------------------------------------------------------------------- #
# 通用对话框（Fluent MessageBox）
# --------------------------------------------------------------------------- #
class NDialog(MessageBoxBase):
    """Fluent 提示框，用法：NDialog(title, msg, kind, parent).exec()"""

    def __init__(self, title, message, kind='info', ok_text='确定',
                 cancel_text='', parent=None):
        super().__init__(parent)
        self.title_label = SubtitleLabel(title)
        self.body_label = BodyLabel(message)
        self.body_label.setWordWrap(True)
        self.body_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        self.viewLayout.addWidget(self.title_label)
        self.viewLayout.addWidget(self.body_label)

        self.yesButton.setText(ok_text)
        if cancel_text:
            self.cancelButton.setText(cancel_text)
        else:
            self.cancelButton.hide()
            self.widget.setMinimumWidth(400)

        kind_colors = {
            'info': T.INFO, 'success': T.SUCCESS,
            'warning': T.WARNING, 'error': T.ERROR,
        }
        self.title_label.setStyleSheet(
            f'color: {kind_colors.get(kind, T.TEXT_1)}; font-size: 17px;'
            f' font-weight: 600;')


# --------------------------------------------------------------------------- #
# 人工验证（点选缺口）
# --------------------------------------------------------------------------- #
class CaptchaCanvas(QWidget):
    picked = Signal(int)

    def __init__(self, bg: QImage, jig: QImage, scale=2, parent=None):
        super().__init__(parent)
        self.bg = bg
        self.jig = jig
        self.scale = scale
        self.hover = None
        self.setFixedSize(bg.width() * scale, bg.height() * scale)
        self.setCursor(Qt.CrossCursor)

    def _piece_w(self):
        return self.jig.width()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRect(0, 0, self.width(), self.height()), self.bg)
        if self.hover is not None:
            w = self.jig.width() * self.scale
            h = self.jig.height() * self.scale
            p.drawImage(QRect(self.hover, 0, w, h), self.jig)
            p.setPen(QPen(QColor(T.PRIMARY), 2))
            p.drawRect(self.hover, 0, w - 1, h - 1)

    def _clamp(self, x):
        w = self._piece_w() * self.scale
        return max(0, min(self.width() - w, x))

    def mouseMoveEvent(self, e):
        self.hover = self._clamp(
            int(e.position().x() - self._piece_w() * self.scale / 2))
        self.update()

    def leaveEvent(self, _e):
        self.hover = None
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            x = self._clamp(
                int(e.position().x() - self._piece_w() * self.scale / 2))
            self.picked.emit(int(round(x / self.scale)))


class CaptchaDialog(MessageBoxBase):
    """自动识别失败时的人工兜底：在背景图上点一下缺口位置"""

    def __init__(self, bg_bytes, jig_bytes, parent=None):
        super().__init__(parent)
        self.pos = None

        bg = QImage.fromData(bg_bytes)
        jig = QImage.fromData(jig_bytes)

        self.viewLayout.addWidget(SubtitleLabel('请完成图形码验证'))
        hint = CaptionLabel('在图片中点击拼图缺口的位置；点错可以再点一次。')
        hint.setStyleSheet(f'color: {T.TEXT_3}; font-size: 12px;')
        self.viewLayout.addWidget(hint)

        self.canvas = CaptchaCanvas(bg, jig)
        self.canvas.picked.connect(self._on_pick)
        self.viewLayout.addWidget(self.canvas, 0, Qt.AlignHCenter)

        self.yesButton.hide()
        self.cancelButton.setText('取消')
        self.widget.setMinimumWidth(self.canvas.width() + 48)

    def _on_pick(self, x):
        self.pos = (x, 5)
        self.accept()
