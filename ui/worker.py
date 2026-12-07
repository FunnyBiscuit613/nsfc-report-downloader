# -*- coding: utf-8 -*-
"""业务桥接：把 nsfc_core 的阻塞式流程放进 QThread，用信号驱动 UI。

UI 层不直接调用网络/OCR，只与 DownloadWorker 的 signal/slot 交互。
"""

import io
import threading

from PySide6.QtCore import QThread, Signal

import nsfc_core as N


class DownloadWorker(QThread):
    log = Signal(str)
    progress = Signal(int, int)          # 下载页码
    ocr_progress = Signal(int, int)      # OCR 页码
    phase = Signal(str)                  # download / ocr / pdf
    finished_ok = Signal(dict)
    failed = Signal(str)
    captcha_requested = Signal(bytes, bytes)   # 背景图 PNG, 拼图 PNG

    def __init__(self, url, out_dir, manual=True, use_ocr=True,
                 keep_images=False, parent=None):
        super().__init__(parent)
        self.url = url
        self.out_dir = out_dir
        self.manual = manual
        self.use_ocr = use_ocr
        self.keep_images = keep_images
        self._cap_event = threading.Event()
        self._cap_pos = None

    # ---------- 给主线程回填人工验证结果 ----------
    def provide_captcha(self, pos):
        self._cap_pos = pos
        self._cap_event.set()

    def _manual_cb(self, bg_img, jig_img):
        if not self.manual:
            return None
        b1, b2 = io.BytesIO(), io.BytesIO()
        bg_img.convert('RGB').save(b1, 'PNG')
        jig_img.save(b2, 'PNG')

        self._cap_pos = None
        self._cap_event.clear()
        self.captcha_requested.emit(b1.getvalue(), b2.getvalue())
        if not self._cap_event.wait(timeout=300):
            self.log.emit('  人工验证超时，跳过')
            return None
        return self._cap_pos

    # ---------- 主流程 ----------
    def run(self):
        try:
            rep = N.NsfcReport(self.url, out_dir=self.out_dir, log=self.log.emit,
                               manual_cb=self._manual_cb if self.manual else None)
            info = rep.fetch_info()
            name = info.get('projectName') or ''
            self.log.emit(f'项目：{name}')

            self.phase.emit('download')
            res = rep.download_all(progress_cb=lambda i, t: self.progress.emit(i, t))
            if not res['pages']:
                raise RuntimeError('没有下载到任何页面')

            self.phase.emit('ocr' if self.use_ocr else 'pdf')
            pdf, _dpi = rep.to_pdf(
                res, ocr=self.use_ocr,
                ocr_cb=lambda i, t: self.ocr_progress.emit(i, t))
            n_pdf, ok = rep.verify_pdf(pdf, len(res['pages']))

            # 合成完成后清理中间图片：只有 PDF 校验通过才删，避免误删后无法重做
            removed, freed = 0, 0
            if not self.keep_images:
                if ok:
                    removed, freed = rep.cleanup_images(
                        res['pages'], pdf, log=self.log.emit)
                else:
                    self.log.emit('  跳过清理：PDF 页数校验未通过，保留原始图片以便排查')

            self.finished_ok.emit({
                'name': res['name'],
                'total': res['total'],
                'ok': len(res['pages']),
                'failed': res['failed'],
                'pdf': pdf,
                'pdf_pages': n_pdf,
                'pdf_ok': ok,
                'ocr': bool(self.use_ocr),
                'images_removed': removed,
                'bytes_freed': freed,
            })
        except Exception as e:                       # noqa: BLE001
            self.failed.emit(str(e))
