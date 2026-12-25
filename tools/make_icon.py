# -*- coding: utf-8 -*-
"""生成应用图标（透明底蓝色印章，与界面 Google / Material 风格统一）。

设计要点：
- 透明背景 + 蓝色圆角印章（Google Blue #1A73E8）+ 白色内圈与「印」；浅色/深色任务栏上都不会出现黑框或黑边。
- 32px 及以上带白色细圈与加粗雅黑「印」；24px 及以下自动放大字形并去掉细线，
  保证托盘里 16px 仍然一眼可辨。
- 提示态（需要处理打印问题）改为琥珀色印章 + 粗感叹号，靠颜色与形状双重区分。
"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets", "printkit.ico")
OUT_ALERT = os.path.join(ROOT, "assets", "printkit_alert.ico")
PREVIEW = os.path.join(ROOT, "assets", "icon_preview.png")

S = 1024  # 母版尺寸，边缘通过超采样保持干净
BLUE = (26, 115, 232, 255)      # Google Blue 600，与界面主色一致
BLUE_EDGE = (23, 101, 204, 255) # 仅作极细的内外沿过渡，不是黑色
AMBER = (227, 116, 0, 255)      # 提示态：琥珀，与界面警告色一致
AMBER_EDGE = (176, 96, 0, 255)
WHITE = (255, 255, 255, 255)
WHITE_DIM = (255, 255, 255, 140)
SIZES = [256, 128, 64, 48, 32, 24, 20, 16]
SMALL_MAX = 24


def _font(name, size):
    path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _draw_glyph(d, text, box, font, fill):
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = box[0] + (box[2] - box[0] - tw) / 2 - bbox[0]
    y = box[1] + (box[3] - box[1] - th) / 2 - bbox[1]
    d.text((x, y), text, font=font, fill=fill)


def render(alert=False, compact=False):
    """画 1024 母版。compact=True 用于 24px 及以下：去细线、字形更大更粗。"""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    fill = AMBER if alert else BLUE
    edge = AMBER_EDGE if alert else BLUE_EDGE
    margin = 40 if compact else 56
    box = (margin, margin, S - margin, S - margin)
    radius = 250 if compact else 232

    # 印章主体：直接落在透明背景上，没有暗色外框
    d.rounded_rectangle(box, radius=radius, fill=fill)
    d.rounded_rectangle(box, radius=radius, outline=edge, width=10)

    if not compact:
        # 内圈白色细线，只在 >=32px 时出现
        inset = 78
        d.rounded_rectangle((box[0] + inset, box[1] + inset, box[2] - inset, box[3] - inset),
                            radius=radius - 46, outline=WHITE_DIM, width=14)

    if alert:
        font = _font("msyhbd.ttc", 620 if compact else 560)
        _draw_glyph(d, "!", (box[0], box[1] + (0 if not compact else 6), box[2], box[3]), font, WHITE)
    elif compact:
        font = _font("msyhbd.ttc", 620)
        glyph_box = (box[0] + 40, box[1] + 34, box[2] - 40, box[3] - 26)
        _draw_glyph(d, "印", glyph_box, font, WHITE)
    else:
        font = _font("msyhbd.ttc", 560)
        glyph_box = (box[0] + 30, box[1] + 26, box[2] - 30, box[3] - 18)
        _draw_glyph(d, "印", glyph_box, font, WHITE)
    return img


def build_set(alert=False):
    """返回 {尺寸: 图像}；小尺寸用 compact 母版单独缩放，避免糊成一团。"""
    big = render(alert=alert, compact=False)
    small = render(alert=alert, compact=True)
    out = {}
    for s in SIZES:
        src = small if s <= SMALL_MAX else big
        out[s] = src.resize((s, s), Image.LANCZOS)
    return out


def write_ico(frames, out_path):
    """Pillow 支持 append_images：每个尺寸用各自生成的清晰图像，不再统一从 256 硬缩。"""
    base = frames[SIZES[0]]
    extra = [frames[s] for s in SIZES[1:]]
    base.save(out_path, format="ICO", sizes=[(s, s) for s in SIZES], append_images=extra)


def make_preview(normal, alert):
    """预览图：左浅底、右深底，上排普通、下排提示；末尾放大展示 16/24 像素。"""
    W, H = 900, 760
    prev = Image.new("RGBA", (W, H), (248, 249, 250, 255))
    d = ImageDraw.Draw(prev)
    d.rectangle((450, 0, W, H), fill=(32, 33, 36, 255))
    font = _font("msyh.ttc", 20)
    for row, frames in enumerate((normal, alert)):
        y0 = row * 300
        x = 28
        for s in (128, 64, 48, 32, 24, 16):
            im = frames[s]
            prev.alpha_composite(im, (x, y0 + (260 - s) // 2))
            prev.alpha_composite(im, (450 + x, y0 + (260 - s) // 2))
            x += s + 22
    # 底部：16px 与 24px 的放大示意（最近邻），检查小尺寸是否可辨
    y = 610
    for i, (frames, label) in enumerate(((normal, "16px 实际"), (normal, "24px 实际"), (alert, "提示 16px"), (alert, "提示 24px"))):
        s = 16 if "16" in label else 24
        big = frames[s].resize((s * 4, s * 4), Image.NEAREST)
        x = 28 + i * 108
        prev.alpha_composite(big, (x, y))
    prev.save(PREVIEW)


def main():
    normal = build_set(False)
    alert = build_set(True)
    write_ico(normal, OUT)
    write_ico(alert, OUT_ALERT)
    make_preview(normal, alert)
    print("written", OUT, os.path.getsize(OUT), "|", OUT_ALERT, os.path.getsize(OUT_ALERT), "bytes")


if __name__ == "__main__":
    main()
