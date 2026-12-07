# -*- coding: utf-8 -*-
"""Fluent Design 风格的 PySide6 组件体系（基于 QFluentWidgets）。

Layers
------
tokens    设计变量：颜色 / 圆角 / 间距 / 字体
theme     Fluent 主题初始化（主题模式 / 主色 / 字体 / 补充 QSS）
organisms 组织：HeaderBar / DownloadCard / LogPanel / ResultCard / TipsCard / 对话框
pages     页面：MainWindow（FluentWindow + 导航）与 DownloadPage / AboutPage
worker    业务桥接：把 nsfc_core 放进 QThread
"""

__version__ = '1.4.0'
