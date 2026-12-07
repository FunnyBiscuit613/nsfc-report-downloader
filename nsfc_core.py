# -*- coding: utf-8 -*-
"""
NSFC 结题报告下载器 —— 核心模块

流程：
  1. 解析链接/ID
  2. 破解 AJ-Captcha 滑块（图形码验证）拿到 tryCode
  3. 逐页调用 /api/baseQuery/completeProjectReport 拿图片地址
  4. 下载全部页面 → 合并成 PDF，并核对页数

只依赖标准库 + Pillow + numpy。
"""
import base64
import io
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
from PIL import Image

from crypto_aes import aes_encrypt_b64

# 说明：ocr / pymupdf / rapidocr 都是「可选 + 重量级」依赖，
# 这里一律不在顶层导入——只在真正启用 OCR 的 to_pdf() 里按需导入，
# 这样不勾选 OCR 时不触碰该链路，Nuitka 也只编译被实际引用到的模块。

BASE = 'https://kd.nsfc.cn'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
def _request(url, data=None, json_body=None, referer=None, raw=False, timeout=60, retries=3):
    headers = {
        'User-Agent': UA,
        'Accept': '*/*',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Referer': referer or (BASE + '/'),
        'Origin': BASE,
    }
    body = None
    if json_body is not None:
        body = json.dumps(json_body).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    elif data is not None:
        body = urllib.parse.urlencode(data).encode('utf-8')
        headers['Content-Type'] = 'application/x-www-form-urlencoded'

    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, data=body, headers=headers,
                                         method='POST' if body is not None else 'GET')
            with urllib.request.urlopen(req, timeout=timeout) as r:
                content = r.read()
            return content if raw else json.loads(content.decode('utf-8', 'replace'))
        except Exception as e:      # noqa: BLE001
            last = e
            time.sleep(1 + i)
    raise RuntimeError(f'请求失败 {url} -> {last}')


def _post_form(path, form, referer=None):
    return _request(BASE + path, data=form, referer=referer)


def _post_json(path, obj, referer=None):
    return _request(BASE + path, json_body=obj, referer=referer)


# --------------------------------------------------------------------------- #
# 滑块识别
# --------------------------------------------------------------------------- #
def solve_slider(bg_img, jig_img):
    """返回 (ncc, x, y)，(x, y) 为拼图块左上角在背景图中的坐标。
    背景里通常有 1~3 个干扰缺口，用对亮度缩放不敏感的归一化互相关挑出真缺口。
    """
    bg = np.asarray(bg_img.convert('RGB'), dtype=np.float32)
    jig = np.asarray(jig_img.convert('RGBA'), dtype=np.float32)
    alpha = jig[:, :, 3]

    ys, xs = np.where(alpha > 40)
    if len(xs) == 0:
        return -1.0, 0, 0
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    patch = jig[y0:y1 + 1, x0:x1 + 1]
    mask = alpha[y0:y1 + 1, x0:x1 + 1]

    # 只用实心内部像素，避开抗锯齿边缘
    solid = mask > 200
    if solid.sum() < 100:
        solid = mask > 40

    gray_p = 0.299 * patch[:, :, 0] + 0.587 * patch[:, :, 1] + 0.114 * patch[:, :, 2]
    gray_b = 0.299 * bg[:, :, 0] + 0.587 * bg[:, :, 1] + 0.114 * bg[:, :, 2]

    ph, pw = gray_p.shape
    H, W = gray_b.shape
    p_vals = gray_p[solid]
    p_zero = p_vals - p_vals.mean()
    p_norm = float(np.sqrt((p_zero ** 2).sum())) or 1.0

    best = (-2.0, 0, 0)
    # 背景为 310x155 左右，逐像素搜索足够快（~1.5s）
    for y in range(0, max(1, H - ph + 1)):
        for x in range(0, max(1, W - pw + 1)):
            v = gray_b[y:y + ph, x:x + pw][solid]
            v_zero = v - v.mean()
            den = p_norm * float(np.sqrt((v_zero ** 2).sum()))
            if den <= 0:
                continue
            score = float((p_zero * v_zero).sum()) / den
            if score > best[0]:
                best = (score, x, y)
    return best


class CaptchaError(Exception):
    pass


class CaptchaExpired(Exception):
    """tryCode 过期，需要重新过验证码"""
    pass


class CaptchaSolver:
    """拿到 tryCode（captchaVerification）。先自动识别，失败多次后转人工。"""

    def __init__(self, log=print, manual_cb=None, max_auto=5):
        self.log = log
        self.manual_cb = manual_cb      # 人工兜底：manual_cb(bg_img, jig_img) -> (x, y)
        self.max_auto = max_auto

    def get_try_code(self):
        last_msg = ''
        for attempt in range(1, self.max_auto + 1):
            data = _post_json('/api/captcha/get', {'captchaType': 'blockPuzzle'})['repData']
            bg = Image.open(io.BytesIO(base64.b64decode(data['originalImageBase64'])))
            jig = Image.open(io.BytesIO(base64.b64decode(data['jigsawImageBase64'])))

            score, x, y = solve_slider(bg, jig)
            self.log(f'  第{attempt}次自动识别：匹配度 {score:.3f}，x={x}，y={y}')
            ok = self._submit(data, x)
            if ok:
                return ok
            last_msg = '自动识别未通过'
            time.sleep(0.3)

        if self.manual_cb:
            self.log('  自动识别多次未通过，转人工拖动验证…')
            for _ in range(5):
                data = _post_json('/api/captcha/get', {'captchaType': 'blockPuzzle'})['repData']
                bg = Image.open(io.BytesIO(base64.b64decode(data['originalImageBase64'])))
                jig = Image.open(io.BytesIO(base64.b64decode(data['jigsawImageBase64'])))
                pos = self.manual_cb(bg, jig)
                if not pos:
                    continue
                ok = self._submit(data, pos[0])
                if ok:
                    return ok
        raise CaptchaError(f'图形码验证未通过：{last_msg}')

    def _submit(self, data, x):
        # 与前端完全一致：pointJson = {"x":拖动距离,"y":5}（紧凑 JSON，不能带空格），
        # token 传明文；captchaVerification 由客户端用 secretKey 加密 token + "---" + pointJson 得到
        point = json.dumps({'x': int(round(x)), 'y': 5}, separators=(',', ':'))
        body = {
            'captchaType': 'blockPuzzle',
            'pointJson': aes_encrypt_b64(point, data['secretKey']),
            'token': data['token'],
        }
        try:
            r = _post_json('/api/captcha/check', body)
        except Exception as e:              # noqa: BLE001
            self.log(f'  校验接口异常：{e}')
            return None
        if r.get('repCode') == '0000':
            cv = (r.get('repData') or {}).get('captchaVerification') \
                or aes_encrypt_b64(data['token'] + '---' + point, data['secretKey'])
            return cv
        return None


# --------------------------------------------------------------------------- #
# 报告下载
# --------------------------------------------------------------------------- #
def parse_project_id(text):
    """支持完整链接、带 id= 的链接、或裸 ID"""
    text = (text or '').strip()
    m = re.search(r'[?&]id=([0-9a-fA-F]{8,})', text)
    if m:
        return m.group(1)
    m = re.search(r'\b([0-9a-f]{32})\b', text)
    if m:
        return m.group(1)
    return text


class NsfcReport:
    def __init__(self, pid, out_dir='.', log=print, manual_cb=None):
        self.pid = parse_project_id(pid)
        self.out_dir = os.path.abspath(out_dir)
        self.log = log
        self.try_code = None
        self.solver = CaptchaSolver(log=log, manual_cb=manual_cb)
        self._cap_lock = threading.Lock()
        self.referer = f'{BASE}/finalDetails?id={self.pid}'
        self.info = {}

    # ---------- 基本信息 ----------
    def fetch_info(self):
        r = _post_form(f'/api/baseQuery/conclusionProjectInfo/{self.pid}', {}, referer=self.referer)
        self.info = r.get('data') or {}
        if not self.info:
            raise RuntimeError('未获取到项目信息，请检查链接或 ID 是否正确')
        return self.info

    # ---------- 单页 ----------
    def fetch_page_url(self, index):
        """取某页图片地址。

        注意：站点已把 tryCode 改为**一次性**（同一验证码只能取一页，
        第二次请求会返回 460「验证码错误或已过期」），因此每次取页都要
        重新通过一次图形码验证；验证码失败时换新码重试一次。
        """
        last_msg = ''
        for attempt in range(3):
            with self._cap_lock:
                self.try_code = self.solver.get_try_code()
            r = _post_form('/api/baseQuery/completeProjectReport',
                           {'id': self.pid, 'index': index, 'tryCode': self.try_code},
                           referer=self.referer)
            if r.get('code') == 200 and r.get('data') and r['data'].get('url'):
                url = r['data']['url']
                return url if url.startswith('http') else BASE + url
            msg = str(r.get('message') or '')
            if '验证' in msg or '滑块' in msg:
                last_msg = msg
                self.try_code = None
                time.sleep(0.3)
                continue
            return None
        raise CaptchaExpired(last_msg or '验证码未通过')

    def _exists(self, url, tries=2):
        """HEAD 探测该页文件是否真实存在（超出真实页码时接口仍会给地址，但文件 404）"""
        for i in range(tries):
            try:
                req = urllib.request.Request(url, method='HEAD', headers={
                    'User-Agent': UA, 'Referer': self.referer, 'Accept': '*/*'})
                with urllib.request.urlopen(req, timeout=20) as r:
                    if r.status == 200 and int(r.headers.get('Content-Length') or 0) > 2000:
                        return True
            except Exception:                                 # noqa: BLE001
                pass
            time.sleep(0.4)
        return False

    def _page_ok(self, index):
        """取地址 + 探测，返回 (url 或 None)。偶发失败会重试一轮，避免误判末页。"""
        for attempt in range(2):
            try:
                url = self.fetch_page_url(index)
            except CaptchaExpired as e:
                self.log(f'  验证码过期（{e}），重新验证…')
                self.try_code = None
                continue
            except Exception:                                 # noqa: BLE001
                self.try_code = None
                time.sleep(1)
                continue
            if url and self._exists(url):
                return url
        return None

    def probe_total(self, max_pages=300, log_every=10):
        """先探明全文有多少页，返回 (总页数, {页码: 图片地址})"""
        urls, missing, first_missing, index = {}, 0, None, 1
        while index <= max_pages:
            url = self._page_ok(index)
            if url:
                urls[index] = url
                missing, first_missing = 0, None
            else:
                if first_missing is None:
                    first_missing = index
                missing += 1
                if missing >= 2:          # 连续两页不存在 → 到末页
                    break
            index += 1
            if log_every and index % log_every == 0:
                self.log(f'  已探测 {index - 1} 页…')

        total = (first_missing - 1) if first_missing else index - 1
        return total, {k: v for k, v in urls.items() if k <= total}

    def _download(self, url, base_path):
        content = _request(url, referer=self.referer, raw=True, retries=3)
        if len(content) < 2000:
            raise RuntimeError(f'图片过小（{len(content)} 字节）')
        img = Image.open(io.BytesIO(content))
        img.load()
        ext = (img.format or 'PNG').lower().replace('jpeg', 'jpg')
        path = f'{base_path}.{ext}'
        with open(path, 'wb') as f:
            f.write(content)
        return path, img

    # ---------- 全量 ----------
    def download_all(self, max_pages=300, sleep=0.1, progress_cb=None, workers=3):
        os.makedirs(self.out_dir, exist_ok=True)
        info = self.fetch_info()
        name = self._safe_name(info.get('projectName') or self.pid)
        self.log(f'项目：{name}')
        if info.get('hasReport') is False:
            raise RuntimeError('该项目没有结题报告全文')

        self.log('正在统计全文页数…')
        total, urls = self.probe_total(max_pages=max_pages)
        self.log(f'全文共 {total} 页，开始下载（{workers} 线程）')

        pages, failed = [], []
        lock = threading.Lock()
        done = {'n': 0}

        def work(index):
            url = urls.get(index)
            path = os.path.join(self.out_dir, f'{name}_p{index:03d}')
            last = None
            for attempt in range(3):
                try:
                    if not url:
                        url = self.fetch_page_url(index)
                    path, img = self._download(url, path)
                    with lock:
                        pages.append((index, path, img.size))
                        done['n'] += 1
                        if progress_cb:
                            progress_cb(done['n'], total)
                    self.log(f'  第{index}/{total}页 ✔ {img.size[0]}x{img.size[1]}')
                    return True
                except CaptchaExpired:
                    with lock:
                        self.try_code = None
                    url = None
                except Exception as e:                        # noqa: BLE001
                    last = e
                    url = None
                    time.sleep(1 + attempt)
            self.log(f'  第{index}/{total}页 失败：{last}')
            return False

        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futures = {pool.submit(work, i): i for i in range(1, total + 1)}
            for fu in as_completed(futures):
                if not fu.result():
                    failed.append(futures[fu])

        pages.sort(key=lambda x: x[0])
        failed.sort()

        # 回头补抓失败的页
        if failed:
            self.log(f'补抓缺失页：{failed}')
            for idx in list(failed):
                try:
                    url = self.fetch_page_url(idx)
                    if not url:
                        continue
                    path, img = self._download(url, os.path.join(self.out_dir, f'{name}_p{idx:03d}'))
                    pages.append((idx, path, img.size))
                    pages.sort(key=lambda x: x[0])
                    failed.remove(idx)
                    self.log(f'  第{idx}页 补抓成功')
                except Exception as e:                        # noqa: BLE001
                    self.log(f'  第{idx}页 补抓失败：{e}')

        return {'name': name, 'pages': pages, 'failed': failed, 'total': total}

    @staticmethod
    def _safe_name(name):
        name = re.sub(r'[\\/:*?"<>|\r\n\t]', '_', name).strip()
        return name[:80] or 'nsfc_report'

    # ---------- 合成 PDF ----------
    def to_pdf(self, result, pdf_path=None, ocr=False, ocr_cb=None):
        pages = [p for p in result['pages']]
        if not pages:
            raise RuntimeError('没有成功下载的页面，无法生成 PDF')
        name = result['name']
        pdf_path = pdf_path or os.path.join(self.out_dir, f'{name}.pdf')

        imgs = []
        for idx, path, _size in pages:
            im = Image.open(path)
            if im.mode != 'RGB':
                im = im.convert('RGB')
            imgs.append(im)

        first_w = imgs[0].width
        # A4 宽度 210mm，按像素宽推算 DPI，让 PDF 页面尺寸接近真实纸张
        dpi = max(72, int(round(first_w / (210.0 / 25.4))))
        imgs[0].save(pdf_path, 'PDF', resolution=float(dpi), save_all=True,
                     append_images=imgs[1:])

        # 可选：叠加 OCR 不可见文字层（画面仍是原图，不改变版式）
        if ocr:
            try:
                import ocr as _ocr
                ok, msg = _ocr.available()
                if not ok:
                    self.log(f'  已跳过 OCR：{msg}')
                else:
                    self.log('正在识别文字（OCR，作为不可见文字层，版式保持不变）…')
                    n = _ocr.add_text_layer(pdf_path, [p[1] for p in pages],
                                            log=self.log, progress_cb=ocr_cb)
                    self.log(f'  OCR 完成：写入 {n} 行文字，PDF 可搜索/复制')
            except Exception as e:                            # noqa: BLE001
                self.log(f'  OCR 失败（已保留纯图片 PDF）：{e}')

        return pdf_path, dpi

    # ---------- 校验 ----------
    @staticmethod
    def verify_pdf(pdf_path, expect_pages):
        try:
            with open(pdf_path, 'rb') as f:
                raw = f.read()
            # 统计 PDF 页对象数量
            n = len(re.findall(rb'/Type\s*/Page[^s]', raw))
            return n, n == expect_pages
        except Exception:                                     # noqa: BLE001
            return -1, False

    # ---------- 清理中间图片 ----------
    def cleanup_images(self, pages, pdf_path='', log=None):
        """删除合成 PDF 后的中间页面图片。

        安全约束（任何一条不满足都跳过、不删）：
          - PDF 必须已存在且非空——PDF 没生成成功就绝不删图，否则数据全丢
          - 只删 pages 清单里明确记录的文件，且必须与 PDF 同目录
          - 只删本程序生成的图片后缀，避免误删同目录的其它文件

        返回 (删除数量, 释放字节数)。
        """
        log = log or self.log
        if not pdf_path or not os.path.isfile(pdf_path) \
                or os.path.getsize(pdf_path) <= 0:
            log('  跳过清理：PDF 不存在或为空，保留原始图片')
            return 0, 0

        pdf_dir = os.path.dirname(os.path.abspath(pdf_path))
        keep = os.path.abspath(pdf_path)
        removed, freed = 0, 0
        for item in pages:
            path = item[1] if isinstance(item, (tuple, list)) else item
            if not path:
                continue
            ap = os.path.abspath(path)
            if ap == keep:
                continue
            # 只处理同目录、已知图片后缀的文件
            if os.path.dirname(ap) != pdf_dir:
                continue
            if os.path.splitext(ap)[1].lower() not in ('.png', '.jpg', '.jpeg'):
                continue
            try:
                size = os.path.getsize(ap)
                os.remove(ap)
                removed += 1
                freed += size
            except OSError:
                pass

        if removed:
            log(f'  已清理中间图片 {removed} 个，释放 {freed / 1024 / 1024:.1f} MB')
        return removed, freed


def run(url_or_id, out_dir='.', log=print, manual_cb=None, max_pages=300,
        ocr=False, ocr_cb=None, keep_images=False):
    """一站式：下载 + 合成 PDF（可选 OCR 文字层），返回摘要 dict

    keep_images=False（默认）时，PDF 生成并校验通过后会删除中间页面图片。
    """
    rep = NsfcReport(url_or_id, out_dir=out_dir, log=log, manual_cb=manual_cb)
    result = rep.download_all(max_pages=max_pages)
    pdf_path, dpi = rep.to_pdf(result, ocr=ocr, ocr_cb=ocr_cb)
    n_pdf, ok = rep.verify_pdf(pdf_path, len(result['pages']))

    removed, freed = 0, 0
    if not keep_images and ok:
        removed, freed = rep.cleanup_images(result['pages'], pdf_path, log=log)
    elif not keep_images and not ok:
        log('  跳过清理：PDF 页数校验未通过，保留原始图片以便排查')

    summary = {
        'project': result['name'],
        'total_pages': result['total'],
        'downloaded': len(result['pages']),
        'failed': result['failed'],
        'pdf': pdf_path,
        'pdf_pages': n_pdf,
        'pdf_ok': ok,
        'dpi': dpi,
        'ocr': bool(ocr),
        'images_removed': removed,
        'bytes_freed': freed,
    }
    log(f'PDF 已生成：{pdf_path}（{n_pdf} 页，{dpi} dpi）')
    return summary
