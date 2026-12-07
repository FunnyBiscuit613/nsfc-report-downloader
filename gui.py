# -*- coding: utf-8 -*-
"""
国自然结题报告下载器 —— 图形界面

用法：双击 启动.bat，或命令行 python gui.py
"""
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageTk

import nsfc_core as N

try:
    import ocr as _ocr
    OCR_OK, OCR_MSG = _ocr.available()
except Exception as _e:                       # noqa: BLE001
    OCR_OK, OCR_MSG = False, str(_e)


def _default_dir():
    p = os.path.join(os.path.expanduser('~'), 'Downloads')
    return p if os.path.isdir(p) else os.path.abspath('.')


class ManualCaptchaWindow:
    """人工完成滑块：在背景图上点击缺口位置即可（图形码验证兜底方案）"""

    def __init__(self, master, bg_img, jig_img):
        self.result = None
        self.bg = bg_img.convert('RGB')
        self.jig = jig_img.convert('RGBA')
        self.scale = 2

        # 拼图块尺寸与画布内偏移
        alpha = self.jig.split()[-1]
        self.px0, self.py0, self.px1, self.py1 = alpha.getbbox() or (0, 0, 47, 155)
        self.pw = self.px1 - self.px0
        self.ph = self.py1 - self.py0

        self.win = tk.Toplevel(master)
        self.win.title('请完成图形码验证')
        self.win.resizable(False, False)
        self.win.attributes('-topmost', True)

        tk.Label(self.win, text='请在下面的图片中点击拼图缺口的位置（点一下即提交）',
                 font=('Microsoft YaHei', 10)).pack(padx=10, pady=(10, 4))
        w, h = self.bg.size
        self.canvas = tk.Canvas(self.win, width=w * self.scale, height=h * self.scale,
                                highlightthickness=1, highlightbackground='#bbb', cursor='crosshair')
        self.canvas.pack(padx=10)
        self.photo = ImageTk.PhotoImage(self.bg.resize((w * self.scale, h * self.scale), Image.LANCZOS))
        self.canvas.create_image(0, 0, anchor='nw', image=self.photo)
        self.rect = None
        self.canvas.bind('<Motion>', self._move)
        self.canvas.bind('<Button-1>', self._click)
        tk.Label(self.win, text='（拖错位置可以再点一次；关掉窗口则放弃下载）',
                 fg='#888', font=('Microsoft YaHei', 9)).pack(pady=(4, 10))
        self.win.protocol('WM_DELETE_WINDOW', self._cancel)
        self.win.update_idletasks()
        x = (self.win.winfo_screenwidth() - self.win.winfo_width()) // 2
        y = (self.win.winfo_screenheight() - self.win.winfo_height()) // 3
        self.win.geometry(f'+{x}+{y}')

    def _move(self, e):
        if self.rect:
            self.canvas.delete(self.rect)
        w, h = self.pw * self.scale, self.ph * self.scale
        x0, y0 = e.x - w // 2, e.y - h // 2
        self.rect = self.canvas.create_rectangle(x0, y0, x0 + w, y0 + h,
                                                 outline='#22D695', width=2)

    def _click(self, e):
        w = self.pw * self.scale
        x = e.x / self.scale - self.pw / 2
        self.result = (max(0, int(round(x))), 5)
        self.win.destroy()

    def _cancel(self):
        self.result = None
        self.win.destroy()

    def show(self):
        self.win.grab_set()
        self.win.wait_window()
        return self.result


class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = False
        root.title('国自然结题报告下载器')
        root.geometry('880x620')
        root.minsize(760, 520)

        style = ttk.Style()
        try:
            style.theme_use('vista')
        except tk.TclError:
            pass
        style.configure('Title.TLabel', font=('Microsoft YaHei', 15, 'bold'))
        style.configure('TLabel', font=('Microsoft YaHei', 9))
        style.configure('TButton', font=('Microsoft YaHei', 9))

        wrap = ttk.Frame(root, padding=14)
        wrap.pack(fill='both', expand=True)

        ttk.Label(wrap, text='国自然结题报告下载器', style='Title.TLabel').pack(anchor='w')
        ttk.Label(wrap, text='粘贴项目详情页链接（kd.nsfc.cn/finalDetails?id=...）或 32 位项目 ID，'
                             '自动完成图形码验证并抓取整份报告，最终合成 PDF。',
                  foreground='#666').pack(anchor='w', pady=(2, 12))

        row1 = ttk.Frame(wrap)
        row1.pack(fill='x')
        ttk.Label(row1, text='报告链接 / ID：').pack(side='left')
        self.ent_url = ttk.Entry(row1, font=('Consolas', 10))
        self.ent_url.pack(side='left', fill='x', expand=True, padx=(0, 6))

        row2 = ttk.Frame(wrap)
        row2.pack(fill='x', pady=(8, 0))
        ttk.Label(row2, text='保存目录：').pack(side='left')
        self.ent_dir = ttk.Entry(row2, font=('Consolas', 10))
        self.ent_dir.insert(0, _default_dir())
        self.ent_dir.pack(side='left', fill='x', expand=True, padx=(0, 6))
        ttk.Button(row2, text='浏览…', command=self.choose_dir).pack(side='left')

        row3 = ttk.Frame(wrap)
        row3.pack(fill='x', pady=10)
        self.btn_start = ttk.Button(row3, text='开始下载', command=self.start)
        self.btn_start.pack(side='left')
        self.btn_open = ttk.Button(row3, text='打开保存目录', command=self.open_dir, state='disabled')
        self.btn_open.pack(side='left', padx=8)
        self.var_manual = tk.BooleanVar(value=True)
        ttk.Checkbutton(row3, text='自动识别失败时弹出人工验证', variable=self.var_manual).pack(side='left', padx=10)
        self.var_open = tk.BooleanVar(value=True)
        ttk.Checkbutton(row3, text='完成后打开 PDF', variable=self.var_open).pack(side='left')

        row4 = ttk.Frame(wrap)
        row4.pack(fill='x', pady=(0, 4))
        self.var_ocr = tk.BooleanVar(value=OCR_OK)
        self.chk_ocr = ttk.Checkbutton(
            row4, text='生成可搜索 PDF（OCR 文字层，画面版式与原图一致）',
            variable=self.var_ocr)
        self.chk_ocr.pack(side='left')
        if OCR_OK:
            ttk.Label(row4, text=f'引擎：{OCR_MSG}（可关闭）',
                      foreground='#0a7d4f').pack(side='left', padx=8)
        else:
            self.var_ocr.set(False)
            self.chk_ocr.config(state='disabled')
            ttk.Label(row4, text='未安装引擎：pip install rapidocr-onnxruntime pymupdf',
                      foreground='#999').pack(side='left', padx=8)

        self.pbar = ttk.Progressbar(wrap, mode='determinate', maximum=100)
        self.pbar.pack(fill='x', pady=(4, 8))

        box = ttk.Frame(wrap)
        box.pack(fill='both', expand=True)
        self.txt = tk.Text(box, height=18, bg='#fbfbfb', fg='#222', relief='flat',
                           font=('Consolas', 9), wrap='word', padx=10, pady=8)
        sb = ttk.Scrollbar(box, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')

        self.status = ttk.Label(wrap, text='就绪', foreground='#0a7d4f')
        self.status.pack(anchor='w', pady=(6, 0))

        self.root.after(100, self.drain)

    # ---------------- 工具 ----------------
    def log(self, msg):
        self.q.put(('log', msg))

    def choose_dir(self):
        d = filedialog.askdirectory(initialdir=self.ent_dir.get() or '.')
        if d:
            self.ent_dir.delete(0, 'end')
            self.ent_dir.insert(0, d)

    def open_dir(self):
        p = self.ent_dir.get()
        if os.path.isdir(p):
            os.startfile(p)          # noqa: S606

    def ask_manual(self, bg_img, jig_img):
        """在工作线程里被调用，转到主线程弹窗并等待结果"""
        done = threading.Event()
        holder = {}

        def run():
            holder['r'] = ManualCaptchaWindow(self.root, bg_img, jig_img).show()
            done.set()

        self.root.after(0, run)
        done.wait()
        return holder.get('r')

    # ---------------- 主流程 ----------------
    def start(self):
        if self.busy:
            return
        url = self.ent_url.get().strip()
        if not url:
            messagebox.showwarning('提示', '请先粘贴结题报告链接或项目 ID')
            return
        out = self.ent_dir.get().strip() or os.path.abspath('.')
        self.busy = True
        self.btn_start.config(state='disabled')
        self.txt.delete('1.0', 'end')
        self.pbar['value'] = 0
        self.status.config(text='正在下载…', foreground='#0a7d4f')
        threading.Thread(target=self.worker, args=(url, out), daemon=True).start()

    def worker(self, url, out):
        try:
            rep = N.NsfcReport(url, out_dir=out, log=self.log,
                               manual_cb=self.ask_manual if self.var_manual.get() else None)
            info = rep.fetch_info()
            self.q.put(('title', info.get('projectName') or ''))
            result = rep.download_all(
                progress_cb=lambda i, t: self.q.put(('progress', (i, t))))

            if result['pages']:
                pdf_path, dpi = rep.to_pdf(
                    result, ocr=bool(self.var_ocr.get()),
                    ocr_cb=lambda i, t: self.q.put(('ocr', (i, t))))
                n_pdf, ok = rep.verify_pdf(pdf_path, len(result['pages']))
                # 合成完成且校验通过后，清理中间页面图片
                if ok:
                    rep.cleanup_images(result['pages'], pdf_path, log=self.log)
            else:
                pdf_path = n_pdf = -1
                ok = False

            self.q.put(('done', {
                'name': result['name'],
                'total': result['total'],
                'ok': len(result['pages']),
                'failed': result['failed'],
                'pdf': pdf_path,
                'pdf_pages': n_pdf,
                'pdf_ok': ok,
            }))
        except Exception as e:                       # noqa: BLE001
            self.q.put(('error', str(e)))

    # ---------------- 消息泵 ----------------
    def drain(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == 'log':
                    self.txt.insert('end', payload + '\n')
                    self.txt.see('end')
                elif kind == 'progress':
                    i, t = payload
                    self.pbar['value'] = 100 * i / max(1, t)
                    self.status.config(text=f'正在下载 {i}/{t} 页…')
                elif kind == 'ocr':
                    i, t = payload
                    self.pbar['value'] = 100 * i / max(1, t)
                    self.status.config(text=f'正在 OCR {i}/{t} 页…')
                elif kind == 'title':
                    self.status.config(text=f'正在下载：{payload}')
                elif kind == 'done':
                    self.finish(payload)
                elif kind == 'error':
                    self.busy = False
                    self.btn_start.config(state='normal')
                    self.status.config(text='下载失败', foreground='#c0392b')
                    self.log(f'[错误] {payload}')
                    messagebox.showerror('下载失败', payload)
        except queue.Empty:
            pass
        self.root.after(100, self.drain)

    def finish(self, r):
        self.busy = False
        self.btn_start.config(state='normal')
        self.pbar['value'] = 100
        if r['ok'] == 0:
            self.status.config(text='没有下载到任何页面', foreground='#c0392b')
            return
        self.btn_open.config(state='normal')
        miss = '、'.join(map(str, r['failed'])) if r['failed'] else '无'
        ocr_note = '含 OCR 文字层，可搜索/复制' if (self.var_ocr.get() and OCR_OK) else '纯图片，不可搜索'
        summary = (f"完成：全文共 {r['total']} 页，成功 {r['ok']} 页，缺失页码：{miss}\n"
                   f"PDF：{r['pdf']}（{r['pdf_pages']} 页，{ocr_note}）")
        self.log('-' * 60)
        self.log(summary)
        self.status.config(
            text=f"完成 | 总页数 {r['total']} | 成功 {r['ok']} | PDF {r['pdf_pages']} 页", foreground='#0a7d4f')
        messagebox.showinfo('下载完成', summary)
        if self.var_open.get() and os.path.isfile(r['pdf']):
            try:
                os.startfile(r['pdf'])        # noqa: S606
            except Exception:                 # noqa: BLE001
                pass


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()
