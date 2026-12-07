# -*- coding: utf-8 -*-
"""
国自然结题报告下载器 —— 主入口

直接双击本文件（启动.pyw）即可打开图形界面，无需 bat、也无黑色控制台窗口。
如需在命令行查看运行日志，请改用： python nsfc_downloader.py <链接>
"""
import os
import sys

# 让脚本所在目录优先，确保能 import 到同目录的 nsfc_core、gui、crypto_aes 等
APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

# 期望的 Python 解释器：优先用环境变量指定，否则用当前解释器同目录的 pythonw.exe。
# 若需要固定某个解释器（多版本 Python 环境），可设置环境变量 NSFC_PYTHON。
EXPECTED_PY = os.environ.get("NSFC_PYTHON", "")


def _has_console():
    """当前进程是否带有可见的控制台窗口（用于决定是否切到无窗口的 pythonw 启动）"""
    try:
        import ctypes
        return ctypes.windll.kernel32.GetConsoleWindow() != 0
    except Exception:  # noqa: BLE001
        return True  # 保守：当作有控制台


def _relaunch():
    """用无窗口的 pythonw 重新启动本脚本，去掉黑色控制台窗口"""
    import subprocess
    if EXPECTED_PY and os.path.exists(EXPECTED_PY):
        pw = EXPECTED_PY
    else:
        pw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pw):
        return False
    try:
        subprocess.Popen([pw, __file__])
        return True
    except Exception:  # noqa: BLE001
        return False


def main():
    # 1) 若当前是从控制台（python.exe）启动的，则改用 pythonw 重启自身，避免黑窗口
    if not getattr(sys, "frozen", False) and os.name == "nt" and _has_console():
        if _relaunch():
            sys.exit(0)

    # 2) 导入并启动 GUI；任何错误都用弹窗呈现，避免“闪退无提示”
    try:
        import tkinter as tk  # noqa: F401
        from tkinter import messagebox
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("缺少 tkinter 环境：%s\n" % e)
        return  # 连弹窗都做不到，只能退出

    # 优先 PySide6 版（NaiveUI 风格）；缺失或启动失败时回退 tkinter 版
    try:
        import PySide6  # noqa: F401
        has_pyside = True
    except Exception:  # noqa: BLE001
        has_pyside = False

    if has_pyside:
        try:
            import app_pyside
            app_pyside.main()
            return
        except Exception:  # noqa: BLE001
            import traceback
            messagebox.showerror("运行出错", traceback.format_exc())
            return

    try:
        import gui
    except Exception as e:  # noqa: BLE001
        messagebox.showerror(
            "启动失败",
            "加载程序模块失败：\n%s\n\n请确认当前 Python 已安装依赖（Pillow、numpy）。" % e)
        return

    try:
        gui.main()
    except Exception:  # noqa: BLE001
        import traceback
        messagebox.showerror("运行出错", traceback.format_exc())


if __name__ == "__main__":
    main()
