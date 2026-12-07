# -*- coding: utf-8 -*-
"""资源定位：兼容源码运行与 Nuitka 打包后的目录结构。

- 源码运行：<项目>/assets/...
- Nuitka standalone：<dist>/assets/...
- Nuitka onefile：解压临时目录/assets/...
"""
import os
import sys


def asset(name: str) -> str:
    """返回 assets 下文件的绝对路径；找不到返回空串。"""
    roots = [os.path.dirname(os.path.abspath(__file__))]

    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    if exe_dir not in roots:
        roots.append(exe_dir)

    meipass = getattr(sys, '_MEIPASS', '')       # 兼容 PyInstaller
    if meipass:
        roots.append(meipass)

    for base in roots:
        p = os.path.join(base, 'assets', name)
        if os.path.isfile(p):
            return p
    return ''
