# -*- coding: utf-8 -*-
"""生成应用图标：assets/nsfc.ico + assets/nsfc.png

设计：NaiveUI 主色绿色圆角方块 + 白色字母 N，与界面左上角 Logo 一致。
运行：python assets/make_icon.py
"""
import os

from PIL import Image, ImageDraw, ImageFont

GREEN = (24, 160, 88, 255)
SIZES = [16, 24, 32, 48, 64, 128, 256]
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_CANDIDATES = [
    r'C:/Windows/Fonts/msyhbd.ttc',     # 微软雅黑 Bold
    r'C:/Windows/Fonts/segoeuib.ttf',   # Segoe UI Bold
    r'C:/Windows/Fonts/arialbd.ttf',
]


def _font(size):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:              # noqa: BLE001
                continue
    return ImageFont.load_default()


def render(size, supersample=4):
    s = size * supersample
    img = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    pad = max(1, int(s * 0.035))
    radius = int(s * 0.22)
    d.rounded_rectangle([pad, pad, s - pad - 1, s - pad - 1],
                        radius=radius, fill=GREEN)

    # 白色 N：字体磅值略小于画布，视觉居中
    font = _font(int(s * 0.60))
    d.text((s / 2, s / 2 + s * 0.012), 'N', font=font,
           fill=(255, 255, 255, 255), anchor='mm')
    return img.resize((size, size), Image.LANCZOS)


def main():
    big = render(256)
    png = os.path.join(HERE, 'nsfc.png')
    big.save(png)
    ico = os.path.join(HERE, 'nsfc.ico')
    big.save(ico, format='ICO', sizes=[(x, x) for x in SIZES])
    print('已生成:', png, ico)


if __name__ == '__main__':
    main()
