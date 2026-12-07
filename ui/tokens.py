# -*- coding: utf-8 -*-
"""Fluent 设计变量（Design Tokens）。

颜色 / 圆角 / 间距 / 字号集中在这里，上层组件只引用变量不写死数值。
配色对齐 Fluent Design（Win11）语义色，主色沿用品牌绿。
"""

# ---------- 品牌与语义色 ----------
PRIMARY = '#18a058'
PRIMARY_HOVER = '#36ad6a'
PRIMARY_PRESSED = '#0c7a43'
PRIMARY_SOFT = '#e8f5ee'

INFO = '#0078d4'
INFO_SOFT = '#e5f3fb'
SUCCESS = '#0f7b0f'
SUCCESS_SOFT = '#dff6dd'
WARNING = '#9d5d00'
WARNING_SOFT = '#fff4ce'
ERROR = '#c42b1c'
ERROR_SOFT = '#fde7e9'

# ---------- 文本与背景（浅色） ----------
TEXT_1 = '#1f2225'
TEXT_2 = '#333639'
TEXT_3 = '#767c82'
TEXT_4 = '#a6abb2'

BG_BODY = '#f3f3f3'
BG_CARD = '#ffffff'
BG_HOVER = '#f3f4f6'
BG_CODE = '#fafafa'

BORDER = '#e0e0e6'
BORDER_SOFT = '#efeff5'
DIVIDER = '#efeff5'

# ---------- 几何 ----------
RADIUS_SM = 4
RADIUS_MD = 6
RADIUS_LG = 8

CONTROL_H = 34
CONTROL_H_SM = 28
CARD_PAD = 20
GAP = 14

# ---------- 字体 ----------
FONT_FAMILY = '"Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"'
FONT_MONO = '"Cascadia Mono", "Consolas", "Courier New", monospace'

TONE_COLORS = {
    'idle': TEXT_3,
    'run': PRIMARY,
    'ok': SUCCESS,
    'err': ERROR,
    'warn': WARNING,
    'info': INFO,
}
