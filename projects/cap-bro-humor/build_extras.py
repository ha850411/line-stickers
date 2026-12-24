import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import numpy as np

PROJECT_DIR = "/Volumes/workspace/line-stickers/projects/cap-bro-humor"
CUTOUT_DIR = os.path.join(PROJECT_DIR, "raw", "cutouts")
EXTRAS_DIR = os.path.join(PROJECT_DIR, "extras")
REVIEW_DIR = os.path.join(PROJECT_DIR, "review")
os.makedirs(EXTRAS_DIR, exist_ok=True)
os.makedirs(REVIEW_DIR, exist_ok=True)

FONT_BOLD = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/c4f5f063cf47a2009786f645b423c09ea75666b8.asset/AssetData/WeibeiTC-Bold.otf"
FONT_SANS = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/86ba2c91f017a3749571a82f2c6d890ac7ffb2fb.asset/AssetData/PingFang.ttc"


def load_cutout(name):
    return Image.open(os.path.join(CUTOUT_DIR, name)).convert("RGBA")


def patch_region(img, box, sample_box, feather=6):
    arr = np.array(img).copy()
    sx0, sy0, sx1, sy1 = sample_box
    sample = arr[sy0:sy1, sx0:sx1, :3]
    med = np.median(sample.reshape(-1, 3), axis=0).astype(np.uint8)
    x0, y0, x1, y1 = box
    h, w = y1 - y0, x1 - x0
    yy, xx = np.ogrid[:h, :w]
    cy, cx = h / 2.0, w / 2.0
    dist = np.sqrt(((yy - cy) / (h / 2.0)) ** 2 + ((xx - cx) / (w / 2.0)) ** 2)
    mask = np.clip((1.0 - dist) * (max(h, w) / max(feather * 2, 1)), 0.0, 1.0)[..., None]
    rng = np.random.default_rng(42)
    noise = rng.integers(-5, 6, size=(h, w, 3))
    fill = np.clip(med[None, None, :].astype(np.int16) + noise, 0, 255).astype(np.uint8)
    region = arr[y0:y1, x0:x1, :3].astype(np.float32)
    arr[y0:y1, x0:x1, :3] = np.clip(region * (1.0 - mask) + fill.astype(np.float32) * mask, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def add_white_sticker_border(img, border_px=12, color=(255, 255, 255, 255)):
    w, h = img.size
    pad = border_px + 6
    canvas = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    canvas.paste(img, (pad, pad), img)
    alpha = canvas.split()[3]
    dilated = alpha
    for _ in range(max(1, border_px // 2)):
        dilated = dilated.filter(ImageFilter.MaxFilter(5))
    dilated = dilated.filter(ImageFilter.GaussianBlur(1.2))
    d_arr = np.clip((np.array(dilated).astype(np.float32) - 40) * (255.0 / 120.0), 0, 255).astype(np.uint8)
    dilated = Image.fromarray(d_arr, "L")
    border_layer = Image.new("RGBA", canvas.size, color)
    border_layer.putalpha(dilated)
    return Image.alpha_composite(border_layer, canvas)


def add_dark_outline_text(canvas, text, pos, font_path, font_size, fill, stroke_color=(35, 24, 20, 255), stroke_width=12, outer_white=14, angle=0):
    font = ImageFont.truetype(font_path, font_size)
    tmp_size = (canvas.width * 2, canvas.height * 2)
    txt_layer = Image.new("RGBA", tmp_size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(txt_layer)
    cx, cy = tmp_size[0] // 2, tmp_size[1] // 2
    if outer_white > 0:
        draw.text((cx, cy), text, font=font, fill=(255, 255, 255, 255),
                  stroke_width=stroke_width + outer_white, stroke_fill=(255, 255, 255, 255), anchor="mm")
    draw.text((cx, cy), text, font=font, fill=fill,
              stroke_width=stroke_width, stroke_fill=stroke_color, anchor="mm")
    bbox = txt_layer.getbbox()
    if not bbox:
        return canvas
    cropped = txt_layer.crop(bbox)
    if angle != 0:
        cropped = cropped.rotate(angle, resample=Image.BICUBIC, expand=True)
    x, y = pos
    canvas.alpha_composite(cropped, (int(x - cropped.width / 2), int(y - cropped.height / 2)))
    return canvas


def draw_sparkle(draw, cx, cy, r, fill=(255, 230, 60, 255), outline=(45, 30, 20, 255), width=4):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4.0
        rad = r if i % 2 == 0 else r * 0.28
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    draw.polygon(pts, fill=fill, outline=outline)
    draw.line(pts + [pts[0]], fill=outline, width=width)


def draw_big_thumbs_up(size=(400, 400)):
    """Draw a super crisp, expressive comic thumbs-up hand gesture."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outline = (35, 22, 18, 255)
    skin = (255, 212, 72, 255)
    skin_hi = (255, 235, 140, 255)
    cuff = (235, 65, 55, 255)

    # Wrist cuff
    d.rounded_rectangle((36, 196, 124, 344), radius=20, fill=cuff, outline=outline, width=11)
    d.ellipse((68, 290, 92, 314), fill=(255, 230, 120, 255), outline=outline, width=5)

    # Palm + curled fingers block
    d.rounded_rectangle((116, 178, 336, 344), radius=42, fill=skin, outline=outline, width=11)

    # Curled finger ridges on right
    for fy in (224, 266, 306):
        d.line((236, fy, 332, fy), fill=outline, width=9)
    # Highlight on upper curled finger
    d.rounded_rectangle((245, 192, 315, 210), radius=8, fill=skin_hi)

    # Big bold upright thumb
    thumb_pts = [
        (124, 194), (165, 76), (195, 48), (225, 52),
        (236, 84), (218, 184)
    ]
    d.polygon(thumb_pts, fill=skin)
    d.line(thumb_pts, fill=outline, width=11, joint="curve")
    # Thumb nail highlight
    d.rounded_rectangle((186, 66, 216, 102), radius=10, fill=skin_hi, outline=outline, width=5)
    # Cleanly blend base of thumb into palm
    d.rectangle((128, 184, 224, 212), fill=skin)
    return img


def fit_to_line_canvas(img, max_w=370, max_h=320, margin=12):
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    inner_w = max_w - margin * 2
    inner_h = max_h - margin * 2
    scale = min(inner_w / img.width, inner_h / img.height)
    nw = max(1, int(round(img.width * scale)))
    nh = max(1, int(round(img.height * scale)))
    resized = img.resize((nw, nh), Image.LANCZOS)
    cw = min(max_w, nw + margin * 2)
    ch = min(max_h, nh + margin * 2)
    if cw % 2 != 0:
        cw = min(max_w, cw + 1)
    if ch % 2 != 0:
        ch = min(max_h, ch + 1)
    out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    out.paste(resized, ((cw - nw) // 2, (ch - nh) // 2), resized)
    return out


# ==============================================================================
# EXTRA 09 (v2): 漂亮 — Energetic thumbs-up gesture ("讚"手勢) + confident smirk!
# ==============================================================================
c3 = load_cutout("ref_03_holding_board.png")

s9 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))

# Energetic golden-yellow comic burst behind him & the thumbs-up
bg9 = Image.new("RGBA", s9.size, (0, 0, 0, 0))
d9 = ImageDraw.Draw(bg9)
cx9, cy9 = 560, 440
for i in range(16):
    ang1 = math.radians(i * 22.5)
    ang2 = math.radians(i * 22.5 + 10)
    r_in, r_out = 160, 455 if i % 2 == 0 else 380
    pts = [
        (cx9 + math.cos(ang1) * r_in, cy9 + math.sin(ang1) * r_in),
        (cx9 + math.cos(ang1) * r_out, cy9 + math.sin(ang1) * r_out),
        (cx9 + math.cos(ang2) * r_out, cy9 + math.sin(ang2) * r_out),
        (cx9 + math.cos(ang2) * r_in, cy9 + math.sin(ang2) * r_in),
    ]
    col = (255, 195, 35, 255) if i % 2 == 0 else (255, 238, 100, 255)
    d9.polygon(pts, fill=col)
bg9 = add_white_sticker_border(bg9, border_px=10)
s9.alpha_composite(bg9, (-16, -16))

# Confident smirking head/collar from c3
head9 = c3.crop((88, 0, 300, 240)).copy()
head9 = ImageEnhance.Color(head9).enhance(1.12)
head9 = head9.resize((540, int(540 * head9.height / head9.width)), Image.LANCZOS)
head9 = head9.rotate(-4, resample=Image.BICUBIC, expand=True)
head9 = add_white_sticker_border(head9, border_px=14)
s9.alpha_composite(head9, (65, 65))

# BIG hero thumbs-up gesture on the right!
thumb = draw_big_thumbs_up((440, 440)).rotate(-10, resample=Image.BICUBIC, expand=True)
thumb = add_white_sticker_border(thumb, border_px=14)
s9.alpha_composite(thumb, (565, 185))

# Comic sparkles around the thumb!
fx9 = Image.new("RGBA", s9.size, (0, 0, 0, 0))
df9 = ImageDraw.Draw(fx9)
draw_sparkle(df9, 775, 145, 50, fill=(255, 248, 130, 255))
draw_sparkle(df9, 980, 285, 38, fill=(255, 225, 60, 255))
draw_sparkle(df9, 135, 200, 36, fill=(255, 248, 130, 255))
fx9 = add_white_sticker_border(fx9, border_px=8)
s9.alpha_composite(fx9, (-14, -14))

# Bold punchy "漂亮" text at the bottom
s9 = add_dark_outline_text(
    s9, "漂亮", (550, 800), FONT_BOLD, 205,
    fill=(255, 85, 45, 255), stroke_color=(45, 15, 10, 255),
    stroke_width=16, outer_white=16, angle=-4
)
out9 = fit_to_line_canvas(s9)
out9.save(os.path.join(EXTRAS_DIR, "09_漂亮.png"), format="PNG", dpi=(72, 72), optimize=True)

# Refresh preview_extras.png using existing 10_冷住.png
out10 = Image.open(os.path.join(EXTRAS_DIR, "10_冷住.png")).convert("RGBA")
W, H = 860, 820
prev = Image.new("RGBA", (W, H), (255, 255, 255, 255))
dp = ImageDraw.Draw(prev)
dp.rectangle((0, 0, W, H // 2), fill=(140, 178, 214, 255))
dp.rectangle((0, H // 2, W, H), fill=(26, 28, 34, 255))
f_lbl = ImageFont.truetype(FONT_SANS, 22)

for idx, (fname, im) in enumerate([("09_漂亮.png", out9), ("10_冷住.png", out10)]):
    cx = 220 + idx * 420
    prev.alpha_composite(im, (cx - im.width // 2, 20 + (340 - im.height) // 2))
    dp.text((cx, 382), f"{fname} ({im.width}x{im.height})", font=f_lbl, fill=(25, 35, 45, 255), anchor="mm")
    prev.alpha_composite(im, (cx - im.width // 2, 430 + (340 - im.height) // 2))
    dp.text((cx, 792), f"{fname} ({im.width}x{im.height})", font=f_lbl, fill=(235, 238, 245, 255), anchor="mm")

prev.convert("RGB").save(os.path.join(REVIEW_DIR, "preview_extras.png"), format="PNG")
print(f"09_漂亮.png | {out9.width}x{out9.height} | {os.path.getsize(os.path.join(EXTRAS_DIR, '09_漂亮.png'))/1024:.1f} KB")
