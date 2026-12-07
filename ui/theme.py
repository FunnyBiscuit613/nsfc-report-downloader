# -*- coding: utf-8 -*-
"""Fluent 主题初始化：主题模式、主色、字体、以及少量补充 QSS。

qfluentwidgets 自带完整的 Fluent 控件样式，这里只做三件事：
1. 注册中文字体（个别无字体环境避免方块字）
2. 设置 Fluent 主题色与强调色
3. 补一小段 QSS：主窗口底色、日志区等 qfluentwidgets 未覆盖的细节
"""

import os

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from . import tokens as T

try:
    from qfluentwidgets import Theme, setTheme, setThemeColor
except Exception:                                      # noqa: BLE001
    Theme = None
    setTheme = setThemeColor = None


def ensure_fonts():
    """确保中文字体可用（离屏渲染等场景下字体库可能为空）。"""
    families = set(QFontDatabase.families())
    if any('YaHei' in f for f in families):
        return
    for path in (r'C:/Windows/Fonts/msyh.ttc', r'C:/Windows/Fonts/msyhbd.ttc',
                 r'C:/Windows/Fonts/simsun.ttc'):
        if os.path.exists(path):
            QFontDatabase.addApplicationFont(path)


def build_qss() -> str:
    """qfluentwidgets 之外的补充样式（尽量少写，保持 Fluent 原生观感）。"""
    return f"""
#Root {{
    background: {T.BG_BODY};
}}
QToolTip {{
    background: #ffffff;
    color: {T.TEXT_2};
    border: 1px solid {T.BORDER};
    border-radius: 4px;
    padding: 6px 8px;
}}
#Logo {{
    background: {T.PRIMARY};
    color: #ffffff;
    border-radius: {T.RADIUS_LG}px;
    font-size: 16px;
    font-weight: 700;
}}
"""


def scrollbar_qss() -> str:
    """细滚动条样式。只在需要的容器上局部应用，
    避免用应用级 QSS 覆盖 qfluentwidgets 控件内部样式。"""
    return f"""
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px 1px;
}}
QScrollBar::handle:vertical {{
    background: rgba(0, 0, 0, 0.20);
    min-height: 28px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical:hover {{
    background: rgba(0, 0, 0, 0.36);
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
    background: transparent;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 1px 2px;
}}
QScrollBar::handle:horizontal {{
    background: rgba(0, 0, 0, 0.20);
    min-width: 28px;
    border-radius: 3px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
    background: transparent;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}
"""


def log_qss() -> str:
    """日志区：等宽字体 + 浅纸色，便于长时间阅读"""
    return f"""
QPlainTextEdit {{
    background: {T.BG_CODE};
    border: 1px solid {T.BORDER_SOFT};
    border-radius: {T.RADIUS_MD}px;
    padding: 10px;
    color: {T.TEXT_2};
    font-family: {T.FONT_MONO};
    font-size: 12px;
    selection-background-color: #cdebd9;
    selection-color: {T.TEXT_1};
}}
"""


def apply_theme(app: QApplication) -> None:
    """给 QApplication 套上 Fluent 主题（字体 + 主题色 + 补充 QSS）。"""
    ensure_fonts()

    font = QFont()
    font.setFamilies(['Microsoft YaHei UI', 'Microsoft YaHei', 'Segoe UI'])
    font.setPixelSize(13)
    app.setFont(font)

    if setTheme is not None:
        setTheme(Theme.LIGHT)
    if setThemeColor is not None:
        setThemeColor(T.PRIMARY)

    app.setStyleSheet(build_qss())
