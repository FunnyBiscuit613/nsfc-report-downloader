# -*- coding: utf-8 -*-
"""可选 OCR：给「图片型 PDF」加一层不可见文字（可搜索 / 可复制）。

设计取舍
--------
不重排、不重建版式——页面画面仍然是原始扫描图（像素级一致），
只在每个识别框的位置写入 render_mode=3 的不可见文字。
因此：看到的版式 = 原图，复制/搜索得到 = OCR 文本。

引擎
----
RapidOCR（Apache-2.0 开源，ONNX Runtime，CPU 即可，无需装 Tesseract）
安装：pip install rapidocr-onnxruntime pymupdf

关于「按需导入」
----------------
本模块**不在顶层 import 任何重依赖**，而是把每个第三方库的导入收敛到
真正使用它的那一个函数里。这样带来两个直接收益：
  1. Nuitka 只把「被真正 import 到」的模块编译/拷贝进产物，不再顺带
     拉入整条 import 链（例如 RapidOCR 顶层 `import cv2` 带来的
     opencv，本程序全流程用不到它）。
  2. 引擎初始化推迟到第一次识别时，界面秒开。

用法
----
    import ocr
    if ocr.available()[0]:
        ocr.add_text_layer('报告.pdf', ['p001.png', 'p002.png'], log=print)
"""
import os
import time

_engine = None


# --------------------------------------------------------------------------- #
# 依赖探测（只 import 顶层包，不做重量级初始化）
# --------------------------------------------------------------------------- #
def _pdf_lib():
    """返回 PyMuPDF 模块（新包名 pymupdf，旧版叫 fitz）"""
    try:
        import pymupdf
        return pymupdf
    except Exception:                                     # noqa: BLE001
        import fitz
        return fitz


def available():
    """返回 (是否可用, 说明)"""
    try:
        from rapidocr_onnxruntime import RapidOCR   # noqa: F401
    except Exception as e:                                # noqa: BLE001
        return False, f'未安装 rapidocr-onnxruntime（{e}）'
    try:
        _pdf_lib()
    except Exception as e:                                # noqa: BLE001
        return False, f'未安装 pymupdf（{e}）'
    return True, 'RapidOCR（ONNX，开源）'


def _get_engine(log=None):
    """惰性创建 OCR 引擎（首次识别时才初始化，约 1~2 秒）"""
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        t = time.time()
        _engine = RapidOCR()
        if log:
            log(f'  OCR 引擎已加载（{time.time() - t:.1f}s）')
    return _engine


# --------------------------------------------------------------------------- #
# 单页识别
# --------------------------------------------------------------------------- #
def ocr_page(img_path, log=None):
    """识别单页，返回 [(text, (x0, y0, x1, y1), score), ...]，已按阅读顺序排序。

    img_path 可以是文件路径，也可以是 PIL.Image。传 PIL 对象可以避开
    引擎内部的 cv2 解码路径（我们只需要 numpy 数组）。
    """
    from PIL import Image

    engine = _get_engine(log)
    if isinstance(img_path, Image.Image):
        img = img_path if img_path.mode == 'RGB' else img_path.convert('RGB')
    else:
        with Image.open(img_path) as im:
            img = im.convert('RGB')

    result, _elapse = engine(img)
    items = []
    for box, text, score in (result or []):
        text = (text or '').strip()
        if not text:
            continue
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        items.append((text, (min(xs), min(ys), max(xs), max(ys)), float(score)))
    return _reading_order(items)


def _reading_order(items):
    """按行聚类后再按 x 排序，让复制出来的文字顺序接近自然阅读顺序"""
    if not items:
        return items
    heights = sorted(b[3] - b[1] for _, b, _ in items)
    h = heights[len(heights) // 2] or 10.0

    def key(it):
        _, (x0, y0, _x1, y1), _ = it
        return (round(((y0 + y1) / 2) / max(h * 0.6, 1.0)), x0)

    return sorted(items, key=key)


def _insert_page_text(page, items, img_w, img_h):
    """把识别结果以不可见文字写到页面对应位置（坐标按页面尺寸等比缩放）"""
    sx = page.rect.width / float(img_w)
    sy = page.rect.height / float(img_h)
    n = 0
    for text, (x0, y0, x1, y1), _score in items:
        size = max(1.0, (y1 - y0) * sy * 0.86)
        # 基线略微上移，落在框内；invisible = render_mode 3
        point = (x0 * sx, y1 * sy - size * 0.18)
        try:
            page.insert_text(point, text, fontname='china-s', fontsize=size,
                             render_mode=3, color=(0, 0, 0))
            n += 1
        except Exception:                                 # noqa: BLE001
            # 个别生僻字符无法用内置字体表示时跳过，不影响画面
            continue
    return n


# --------------------------------------------------------------------------- #
# 整份 PDF
# --------------------------------------------------------------------------- #
def add_text_layer(pdf_path, page_images, log=None, progress_cb=None):
    """给已有 PDF 逐页叠加 OCR 文字层（原地保存）。

    page_images 必须与 PDF 页序一致。返回写入的文字行数。
    """
    from PIL import Image

    pymupdf = _pdf_lib()

    doc = pymupdf.open(pdf_path)
    total = min(len(doc), len(page_images))
    lines = 0
    for i in range(total):
        if progress_cb:
            progress_cb(i + 1, total)
        img_path = page_images[i]
        try:
            with Image.open(img_path) as im:
                w, h = im.size
                rgb = im.convert('RGB')
                items = ocr_page(rgb, log)
            lines += _insert_page_text(doc[i], items, w, h)
            if log:
                log(f'  OCR 第{i + 1}/{total}页：{len(items)} 行')
        except Exception as e:                            # noqa: BLE001
            if log:
                log(f'  OCR 第{i + 1}/{total}页失败：{e}')

    tmp = pdf_path + '.tmp'
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    os.replace(tmp, pdf_path)
    return lines


def extract_text(pdf_path, max_pages=None):
    """读回 PDF 文字层（用于自检）"""
    pymupdf = _pdf_lib()
    doc = pymupdf.open(pdf_path)
    out = []
    for i, page in enumerate(doc):
        if max_pages and i >= max_pages:
            break
        out.append(page.get_text())
    doc.close()
    return out
