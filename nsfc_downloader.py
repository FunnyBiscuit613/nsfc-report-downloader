# -*- coding: utf-8 -*-
"""
国自然结题报告下载器 —— 命令行入口

示例：
    python nsfc_downloader.py https://kd.nsfc.cn/finalDetails?id=11478e9b3f996fe19acc53eca1696d4d
    python nsfc_downloader.py 11478e9b3f996fe19acc53eca1696d4d -o D:\\报告
    python nsfc_downloader.py --gui
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import nsfc_core as N


def cli_manual(bg_img, jig_img):
    """命令行下的人工验证：把图存盘，让用户自己看图并输入坐标"""
    tmp = os.path.join(os.getcwd(), '_captcha')
    os.makedirs(tmp, exist_ok=True)
    bg_path = os.path.join(tmp, 'background.png')
    jig_path = os.path.join(tmp, 'piece.png')
    both = os.path.join(tmp, 'puzzle.png')
    bg_img.convert('RGB').save(bg_path)
    jig_img.save(jig_path)

    canvas = bg_img.convert('RGB').copy()
    canvas.paste(jig_img, (0, 0), jig_img)      # 左上角参考位置
    canvas.save(both)

    print(f'\n  已保存验证码图片：{both}')
    print('  请打开该图片，量出拼图块左边缘应放置的 x 坐标（0~310 的像素值）')
    try:
        os.startfile(both)                        # noqa: S606
    except Exception:                             # noqa: BLE001
        pass
    try:
        s = input('  请输入 x（直接回车表示跳过）：').strip()
    except EOFError:
        return None
    if not s:
        return None
    try:
        return (max(0, int(float(s))), 5)
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description='下载国家自然科学基金结题报告全文并合成 PDF')
    ap.add_argument('target', nargs='?', help='详情页链接或 32 位项目 ID')
    ap.add_argument('-o', '--out', default='.', help='保存目录（默认当前目录）')
    ap.add_argument('--gui', action='store_true', help='打开图形界面')
    ap.add_argument('--no-manual', action='store_true', help='不做人工验证兜底')
    ap.add_argument('--ocr', action='store_true',
                    help='生成可搜索 PDF（OCR 不可见文字层，画面版式不变；需 rapidocr-onnxruntime + pymupdf）')
    ap.add_argument('--keep-images', action='store_true',
                    help='保留中间页面图片（默认在合成 PDF 且校验通过后删除）')
    args = ap.parse_args()

    if args.gui or not args.target:
        try:
            import PySide6  # noqa: F401
            import app_pyside
            app_pyside.main()
            return
        except Exception:                             # noqa: BLE001
            from gui import main as gui_main
            gui_main()
            return

    summary = N.run(args.target, out_dir=args.out, ocr=args.ocr,
                    manual_cb=None if args.no_manual else cli_manual,
                    keep_images=args.keep_images)
    print('\n' + '=' * 60)
    print(f"项目：{summary['project']}")
    print(f"全文页数：{summary['total_pages']}    成功下载：{summary['downloaded']}    失败页码：{summary['failed'] or '无'}")
    print(f"PDF：{summary['pdf']}（{summary['pdf_pages']} 页，页数校验{'通过' if summary['pdf_ok'] else '未通过'}"
          f"{'，含 OCR 文字层' if summary.get('ocr') else ''}）")
    if summary.get('images_removed'):
        print(f"已删除中间图片 {summary['images_removed']} 个，"
              f"释放 {summary['bytes_freed'] / 1024 / 1024:.1f} MB")
    elif not args.keep_images:
        print('中间图片已保留（PDF 校验未通过或未生成）')


if __name__ == '__main__':
    main()
