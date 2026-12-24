import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps
import numpy as np

PROJECT_DIR = "/Volumes/workspace/line-stickers/projects/cap-bro-humor"
CUTOUT_DIR = os.path.join(PROJECT_DIR, "raw", "cutouts")
EXPORT_DIR = os.path.join(PROJECT_DIR, "export")
REVIEW_DIR = os.path.join(PROJECT_DIR, "review")

FONT_BOLD = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/c4f5f063cf47a2009786f645b423c09ea75666b8.asset/AssetData/WeibeiTC-Bold.otf"
FONT_CUTE = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/9f4afe404b767c06554b8b78551e10e92f695147.asset/AssetData/WawaTC-Regular.otf"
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


def draw_seven_gesture(size=(440, 400)):
    """Draw a bold comic Taiwanese '7' hand gesture (index pointing right + thumb pointing down/L-shape = '7'!)."""
    # Classic Taiwan '7' hand gesture: thumb pointing down-left/vertical + index finger pointing horizontally,
    # forming an unmistakable numeral '7' silhouette!
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outline = (35, 22, 18, 255)
    skin = (255, 212, 95, 255)
    skin_hi = (255, 238, 165, 255)
    cuff = (120, 55, 225, 255)

    # Cuff on left
    d.rounded_rectangle((18, 130, 96, 255), radius=18, fill=cuff, outline=outline, width=10)
    # Palm base
    d.rounded_rectangle((84, 118, 240, 260), radius=34, fill=skin, outline=outline, width=10)
    # Index finger pointing horizontally to the right (top bar of '7')
    d.rounded_rectangle((175, 118, 412, 174), radius=26, fill=skin, outline=outline, width=10)
    d.rounded_rectangle((360, 128, 398, 162), radius=10, fill=skin_hi, outline=outline, width=4)
    # Curled middle/ring/pinky fingers tucked under
    d.rounded_rectangle((185, 174, 272, 212), radius=18, fill=skin, outline=outline, width=9)
    d.rounded_rectangle((180, 210, 256, 246), radius=16, fill=skin, outline=outline, width=9)
    # Thumb pointing straight DOWN from front-bottom (vertical stem of '7'!)
    thumb_pts = [
        (210, 225), (275, 220), (262, 365), (232, 382), (204, 360), (195, 245)
    ]
    d.polygon(thumb_pts, fill=skin)
    d.line(thumb_pts + [thumb_pts[0]], fill=outline, width=10, joint="curve")
    # Blend palm seamlessly
    d.rectangle((140, 128, 210, 168), fill=skin)
    return img


def draw_siren(size=(240, 220)):
    """Draw a glowing comic emergency red-blue siren light."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outline = (35, 20, 20, 255)
    # Light rays
    for ang in (-150, -120, -90, -60, -30):
        rad = math.radians(ang)
        x1 = 120 + math.cos(rad) * 78
        y1 = 120 + math.sin(rad) * 78
        x2 = 120 + math.cos(rad) * 112
        y2 = 120 + math.sin(rad) * 112
        d.line((x1, y1, x2, y2), fill=(255, 230, 50, 255), width=10)
    # Dome
    d.pieslice((52, 56, 188, 192), 180, 360, fill=(255, 50, 55, 255), outline=outline, width=8)
    d.pieslice((72, 74, 140, 146), 195, 265, fill=(255, 195, 195, 255))
    # Base
    d.rounded_rectangle((36, 122, 204, 168), radius=14, fill=(65, 75, 90, 255), outline=outline, width=8)
    return img


def draw_boba_tea(size=(220, 280)):
    """Draw a cute comic Taiwanese bubble tea cup."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outline = (45, 28, 20, 255)
    # Fat straw
    d.polygon([(112, 16), (144, 22), (126, 110), (96, 105)], fill=(255, 110, 145, 255), outline=outline)
    d.line([(112, 16), (144, 22), (126, 110), (96, 105), (112, 16)], fill=outline, width=7)
    # Cup body
    cup = [(42, 86), (178, 86), (156, 252), (64, 252)]
    d.polygon(cup, fill=(235, 190, 130, 255), outline=outline)
    d.line(cup + [cup[0]], fill=outline, width=8, joint="curve")
    # Lid
    d.rounded_rectangle((32, 72, 188, 98), radius=12, fill=(255, 245, 230, 255), outline=outline, width=8)
    # Boba pearls at bottom
    for bx, by in [(82, 232), (105, 236), (128, 234), (142, 222), (92, 214), (116, 216), (76, 220)]:
        d.ellipse((bx - 11, by - 11, bx + 11, by + 11), fill=(48, 30, 25, 255))
    return img


def draw_drumstick(size=(240, 220)):
    """Draw a crispy comic fried chicken drumstick."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outline = (55, 28, 15, 255)
    # Bone
    d.line((55, 165, 120, 115), fill=(250, 244, 230, 255), width=26)
    d.ellipse((30, 150, 68, 186), fill=(250, 244, 230, 255), outline=outline, width=7)
    d.ellipse((46, 168, 84, 204), fill=(250, 244, 230, 255), outline=outline, width=7)
    # Meat
    d.ellipse((86, 36, 216, 154), fill=(225, 130, 45, 255), outline=outline, width=8)
    d.ellipse((116, 56, 162, 86), fill=(255, 195, 110, 255))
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


def save_png(img, path):
    img.save(path, format="PNG", dpi=(72, 72), optimize=True)


# Clean cutouts
c1 = load_cutout("ref_01_bearded_pout.png")
c1 = patch_region(c1, (365, 38, 540, 92), (320, 70, 360, 105), feather=8)

c2 = load_cutout("ref_02_ribbon_hoodie.png")
c2 = patch_region(c2, (545, 28, 725, 80), (490, 65, 540, 105), feather=8)

c3 = load_cutout("ref_03_holding_board.png")

c4 = load_cutout("ref_04_sleeping_drool.png")
c4 = patch_region(c4, (350, 48, 560, 105), (280, 85, 340, 130), feather=8)

# ==============================================================================
# STICKER 11: 777777777 (Neon casino/gaming 777 jackpot background + '7' hand gesture!)
# ==============================================================================
s11 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))

# Neon purple-gold jackpot badge + giant glowing background '777'
bg11 = Image.new("RGBA", s11.size, (0, 0, 0, 0))
d11 = ImageDraw.Draw(bg11)
d11.rounded_rectangle((95, 55, 1005, 760), radius=65, fill=(58, 22, 115, 255), outline=(255, 210, 45, 255), width=18)
# Neon rays inside card
cx11, cy11 = 550, 410
for i in range(14):
    a1 = math.radians(i * (360 / 14))
    a2 = math.radians(i * (360 / 14) + 11)
    pts = [(cx11, cy11), (cx11 + math.cos(a1) * 440, cy11 + math.sin(a1) * 340),
           (cx11 + math.cos(a2) * 440, cy11 + math.sin(a2) * 340)]
    d11.polygon(pts, fill=(95, 35, 175, 255))
# Clip rays cleanly to inner rounded box
mask11 = Image.new("L", s11.size, 0)
ImageDraw.Draw(mask11).rounded_rectangle((113, 73, 987, 742), radius=50, fill=255)
# Re-draw crisp gold border
d11.rounded_rectangle((95, 55, 1005, 760), radius=65, outline=(255, 215, 55, 255), width=18)
# Giant neon '7 7 7' pattern across top background
f_bg7 = ImageFont.truetype(FONT_BOLD, 220)
d11.text((550, 170), "7  7  7", font=f_bg7, fill=(255, 215, 55, 255),
         stroke_width=14, stroke_fill=(215, 40, 120, 255), anchor="mm")
bg11 = add_white_sticker_border(bg11, border_px=12)
s11.alpha_composite(bg11, (-18, -18))

# Subject: hyped cap face from c2 on left
head11 = c2.crop((360, 0, 880, 610)).copy()
head11 = head11.resize((520, int(520 * head11.height / head11.width)), Image.LANCZOS)
head11 = head11.rotate(-5, resample=Image.BICUBIC, expand=True)
head11 = add_white_sticker_border(head11, border_px=12)
s11.alpha_composite(head11, (75, 145))

# Classic Taiwanese '7' finger gesture hand on right!
hand7 = draw_seven_gesture((440, 400)).rotate(-12, resample=Image.BICUBIC, expand=True)
hand7 = add_white_sticker_border(hand7, border_px=12)
s11.alpha_composite(hand7, (545, 225))

# Gold sparkles
fx11 = Image.new("RGBA", s11.size, (0, 0, 0, 0))
df11 = ImageDraw.Draw(fx11)
draw_sparkle(df11, 155, 145, 44, fill=(255, 240, 90, 255))
draw_sparkle(df11, 935, 165, 48, fill=(255, 240, 90, 255))
draw_sparkle(df11, 950, 560, 36, fill=(100, 245, 255, 255))
fx11 = add_white_sticker_border(fx11, border_px=6)
s11.alpha_composite(fx11, (-12, -12))

# Bold exact text "777777777" across the bottom
s11 = add_dark_outline_text(
    s11, "777777777", (550, 815), FONT_BOLD, 145,
    fill=(255, 225, 45, 255), stroke_color=(165, 20, 65, 255),
    stroke_width=14, outer_white=16, angle=-3
)
save_png(fit_to_line_canvas(s11), os.path.join(EXPORT_DIR, "11.png"))

# ==============================================================================
# STICKER 12: 笑死 (Tilted face + double cartoon waterfall tears of joy!)
# ==============================================================================
s12 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))

# Dynamic yellow-orange laugh burst lines
bg12 = Image.new("RGBA", s12.size, (0, 0, 0, 0))
d12 = ImageDraw.Draw(bg12)
cx12, cy12 = 550, 430
for i in range(12):
    ang = math.radians(i * 30 + 15)
    x1, y1 = cx12 + math.cos(ang) * 260, cy12 + math.sin(ang) * 260
    x2, y2 = cx12 + math.cos(ang) * 440, cy12 + math.sin(ang) * 400
    d12.line((x1, y1, x2, y2), fill=(255, 105, 50, 255), width=18)
bg12 = add_white_sticker_border(bg12, border_px=10)
s12.alpha_composite(bg12, (-16, -16))

head12 = c3.crop((88, 0, 300, 240)).copy()
head12 = head12.resize((600, int(600 * head12.height / head12.width)), Image.LANCZOS)
head12 = head12.rotate(-14, resample=Image.BICUBIC, expand=True)
head12 = add_white_sticker_border(head12, border_px=14)
s12.alpha_composite(head12, (165, 35))

# Streaming blue cartoon tears bursting right from both outer eye corners!
tears = Image.new("RGBA", s12.size, (0, 0, 0, 0))
dt = ImageDraw.Draw(tears)
left_tear = [(415, 415), (275, 445), (140, 540), (170, 595), (305, 505), (425, 445)]
right_tear = [(635, 375), (775, 370), (925, 445), (900, 505), (755, 440), (630, 410)]
for poly in (left_tear, right_tear):
    dt.polygon(poly, fill=(85, 200, 255, 255))
    dt.line(poly + [poly[0]], fill=(20, 80, 155, 255), width=9, joint="curve")
# Extra flying tear droplets
dt.ellipse((110, 595, 160, 645), fill=(85, 200, 255, 255), outline=(20, 80, 155, 255), width=8)
dt.ellipse((930, 495, 980, 545), fill=(85, 200, 255, 255), outline=(20, 80, 155, 255), width=8)
tears = add_white_sticker_border(tears, border_px=8)
s12.alpha_composite(tears, (-14, -14))

s12 = add_dark_outline_text(
    s12, "笑死", (560, 805), FONT_BOLD, 210,
    fill=(255, 235, 55, 255), stroke_color=(45, 20, 15, 255),
    stroke_width=16, outer_white=16, angle=5
)
save_png(fit_to_line_canvas(s12), os.path.join(EXPORT_DIR, "12.png"))

# ==============================================================================
# STICKER 13: 我先走了 (High-speed dash + horizontal anime speed lines + dust puffs!)
# ==============================================================================
s13 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))

# Horizontal speed lines & comic white dust clouds on the left
bg13 = Image.new("RGBA", s13.size, (0, 0, 0, 0))
d13 = ImageDraw.Draw(bg13)
for sy, sx0, sx1 in [(180, 80, 460), (265, 45, 520), (360, 110, 490), (465, 65, 540), (555, 130, 480)]:
    d13.line((sx0, sy, sx1, sy), fill=(65, 175, 245, 255), width=16)
# Dust puffs on bottom-left
for px, py, pr in [(190, 560, 68), (265, 580, 58), (145, 600, 50), (315, 610, 46)]:
    d13.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(240, 245, 252, 255), outline=(90, 115, 145, 255), width=8)
bg13 = add_white_sticker_border(bg13, border_px=10)
s13.alpha_composite(bg13, (-16, -16))

# Tilted forward dashing character (c2 flipped to zoom right!)
p13 = c2.crop((300, 0, 950, 740)).copy()
p13 = ImageOps.mirror(p13)
p13 = p13.resize((600, int(600 * p13.height / p13.width)), Image.LANCZOS)
p13 = p13.rotate(-16, resample=Image.BICUBIC, expand=True)
p13 = add_white_sticker_border(p13, border_px=14)
s13.alpha_composite(p13, (305, 10))

s13 = add_dark_outline_text(
    s13, "我先走了", (550, 815), FONT_BOLD, 165,
    fill=(85, 220, 255, 255), stroke_color=(20, 45, 85, 255),
    stroke_width=14, outer_white=16, angle=-4
)
save_png(fit_to_line_canvas(s13), os.path.join(EXPORT_DIR, "13.png"))

# ==============================================================================
# STICKER 14: 謝啦！ (Warm golden gratitude halo + sparkling stars + cheerful face)
# ==============================================================================
s14 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))

# Warm sunny orange-cream circle badge behind him
bg14 = Image.new("RGBA", s14.size, (0, 0, 0, 0))
d14 = ImageDraw.Draw(bg14)
d14.ellipse((195, 55, 905, 765), fill=(255, 215, 105, 255), outline=(255, 145, 45, 255), width=18)
bg14 = add_white_sticker_border(bg14, border_px=12)
s14.alpha_composite(bg14, (-18, -18))

# Friendly face & white shirt from c3 (cropped cleanly well above chalkboard!)
p14 = c3.crop((35, 0, 390, 274)).copy()
p14 = ImageEnhance.Brightness(p14).enhance(1.06)
p14 = p14.resize((720, int(720 * p14.height / p14.width)), Image.LANCZOS)
p14 = add_white_sticker_border(p14, border_px=14)
s14.alpha_composite(p14, (175, 55))

# Sparkles + cute hearts
fx14 = Image.new("RGBA", s14.size, (0, 0, 0, 0))
df14 = ImageDraw.Draw(fx14)
draw_sparkle(df14, 195, 195, 52, fill=(255, 245, 110, 255))
draw_sparkle(df14, 905, 195, 48, fill=(255, 245, 110, 255))
draw_sparkle(df14, 885, 520, 38, fill=(255, 165, 65, 255))
draw_sparkle(df14, 185, 510, 36, fill=(255, 165, 65, 255))
fx14 = add_white_sticker_border(fx14, border_px=8)
s14.alpha_composite(fx14, (-14, -14))

s14 = add_dark_outline_text(
    s14, "謝啦！", (560, 800), FONT_CUTE, 195,
    fill=(255, 125, 40, 255), stroke_color=(75, 25, 10, 255),
    stroke_width=15, outer_white=16, angle=-3
)
save_png(fit_to_line_canvas(s14), os.path.join(EXPORT_DIR, "14.png"))

# ==============================================================================
# STICKER 15: 救命啊 (Sinking in raging cartoon waves + frantic raised hand + SOS!)
# ==============================================================================
s15 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))

# Back raging ocean wave crest behind him (smooth sine wave!)
wave_back = Image.new("RGBA", s15.size, (0, 0, 0, 0))
dwb = ImageDraw.Draw(wave_back)
wb_pts = []
for x in range(70, 1025, 18):
    y = 475 + int(42 * math.sin((x - 70) / 55.0))
    wb_pts.append((x, y))
wb_pts += [(1020, 760), (75, 760)]
dwb.polygon(wb_pts, fill=(35, 130, 225, 255), outline=(18, 55, 115, 255))
dwb.line(wb_pts + [wb_pts[0]], fill=(18, 55, 115, 255), width=10, joint="curve")
wave_back = add_white_sticker_border(wave_back, border_px=12)
s15.alpha_composite(wave_back, (-18, -18))

# Open-eyed desperate face from c2 tilted upward as if barely staying above water!
head15 = c2.crop((370, 0, 880, 560)).copy()
# Add worried slanted cartoon eyebrows (rounded ends!)
h15_d = ImageDraw.Draw(head15)
h15_d.line((132, 232, 222, 200), fill=(25, 20, 20, 255), width=16)
h15_d.line((288, 200, 378, 230), fill=(25, 20, 20, 255), width=16)
head15 = head15.resize((520, int(520 * head15.height / head15.width)), Image.LANCZOS)
head15 = head15.rotate(10, resample=Image.BICUBIC, expand=True)
head15 = add_white_sticker_border(head15, border_px=12)
s15.alpha_composite(head15, (145, 115))

# Frantic cartoon hand with smooth rounded fingers reaching up out of the water!
hand_help = Image.new("RGBA", (360, 460), (0, 0, 0, 0))
dh = ImageDraw.Draw(hand_help)
outline = (35, 22, 18, 255)
skin = (255, 212, 115, 255)
# Forearm rising from waves
dh.polygon([(148, 445), (222, 445), (214, 240), (154, 240)], fill=skin, outline=outline)
dh.line([(148, 445), (154, 240), (214, 240), (222, 445)], fill=outline, width=10)
# Rounded cartoon fingers (draw thick outline capsule then inner skin capsule)
finger_segs = [
    ((155, 235), (96, 175), 32),   # thumb
    ((162, 218), (126, 84), 30),   # index
    ((184, 210), (182, 56), 31),   # middle
    ((206, 216), (236, 82), 30),   # ring
    ((218, 234), (282, 134), 28),  # pinky
]
for (x1, y1), (x2, y2), w in finger_segs:
    r = w // 2 + 8
    dh.line((x1, y1, x2, y2), fill=outline, width=w + 16)
    dh.ellipse((x2 - r, y2 - r, x2 + r, y2 + r), fill=outline)
# Palm outline
dh.ellipse((132, 188, 240, 294), fill=outline)
# Inner skin fill for fingers & palm
for (x1, y1), (x2, y2), w in finger_segs:
    r = w // 2
    dh.line((x1, y1, x2, y2), fill=skin, width=w)
    dh.ellipse((x2 - r, y2 - r, x2 + r, y2 + r), fill=skin)
dh.ellipse((142, 198, 230, 284), fill=skin)
# Motion shake lines around waving hand!
dh.arc((36, 30, 140, 175), 140, 220, fill=(255, 70, 70, 255), width=10)
dh.arc((245, 40, 345, 185), -40, 40, fill=(255, 70, 70, 255), width=10)

hand_help = hand_help.rotate(-12, resample=Image.BICUBIC, expand=True)
hand_help = add_white_sticker_border(hand_help, border_px=12)
s15.alpha_composite(hand_help, (605, 125))

# Front crashing smooth cartoon wave + white foam covering his chin/shoulders!
wave_front = Image.new("RGBA", s15.size, (0, 0, 0, 0))
dwf = ImageDraw.Draw(wave_front)
wf_pts = []
for x in range(60, 1035, 16):
    y = 545 + int(32 * math.sin((x - 10) / 48.0))
    wf_pts.append((x, y))
wf_pts += [(1020, 775), (75, 775)]
dwf.polygon(wf_pts, fill=(65, 175, 250, 255), outline=(18, 65, 130, 255))
dwf.line(wf_pts + [wf_pts[0]], fill=(18, 65, 130, 255), width=10, joint="curve")
# White splashing foam droplets
for fx, fy, fr in [(160, 505, 20), (455, 500, 22), (760, 500, 20), (950, 515, 18)]:
    dwf.ellipse((fx - fr, fy - fr, fx + fr, fy + fr), fill=(240, 252, 255, 255), outline=(35, 110, 180, 255), width=6)
wave_front = add_white_sticker_border(wave_front, border_px=10)
s15.alpha_composite(wave_front, (-16, -16))

# Flying panicked sweat drops near his head
sweats = Image.new("RGBA", s15.size, (0, 0, 0, 0))
dsw = ImageDraw.Draw(sweats)
for sx, sy, ang in [(145, 240, -35), (175, 135, -18), (620, 150, 25)]:
    drop = Image.new("RGBA", (90, 120), (0, 0, 0, 0))
    dd = ImageDraw.Draw(drop)
    pts = [(45, 8), (74, 70), (70, 96), (45, 112), (20, 96), (16, 70)]
    dd.polygon(pts, fill=(105, 215, 255, 255))
    dd.line(pts + [pts[0]], fill=(20, 70, 135, 255), width=7, joint="curve")
    drop = drop.rotate(ang, resample=Image.BICUBIC, expand=True)
    sweats.alpha_composite(drop, (sx, sy))
sweats = add_white_sticker_border(sweats, border_px=6)
s15.alpha_composite(sweats, (-12, -12))

# Bold red SOS badge at top-right!
s15 = add_dark_outline_text(
    s15, "SOS!", (865, 115), FONT_BOLD, 125,
    fill=(255, 245, 80, 255), stroke_color=(200, 20, 20, 255),
    stroke_width=14, outer_white=14, angle=14
)

s15 = add_dark_outline_text(
    s15, "救命啊", (550, 815), FONT_BOLD, 190,
    fill=(255, 65, 65, 255), stroke_color=(45, 10, 10, 255),
    stroke_width=16, outer_white=16, angle=-3
)
save_png(fit_to_line_canvas(s15), os.path.join(EXPORT_DIR, "15.png"))

# ==============================================================================
# STICKER 16: 吃什麼？ (Puffed cheeks + comic bubble tea & fried chicken drumstick!)
# ==============================================================================
s16 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))

# Puffed-cheek head from c1 (face only, zero chest!)
head16 = c1.crop((245, 0, 695, 520)).copy()
h16_arr = np.array(head16)
h16_arr[330:, :85, 3] = 0
head16 = Image.fromarray(h16_arr, "RGBA")
head16 = head16.resize((570, int(570 * head16.height / head16.width)), Image.LANCZOS)
head16 = add_white_sticker_border(head16, border_px=14)
s16.alpha_composite(head16, (255, 45))

# Bubble tea on left, fried chicken drumstick on right!
boba = draw_boba_tea((220, 280)).rotate(12, resample=Image.BICUBIC, expand=True)
boba = add_white_sticker_border(boba, border_px=12)
s16.alpha_composite(boba, (30, 245))

chicken = draw_drumstick((250, 230)).rotate(-14, resample=Image.BICUBIC, expand=True)
chicken = add_white_sticker_border(chicken, border_px=12)
s16.alpha_composite(chicken, (780, 275))

s16 = add_dark_outline_text(
    s16, "吃什麼？", (550, 815), FONT_BOLD, 175,
    fill=(255, 165, 40, 255), stroke_color=(55, 25, 10, 255),
    stroke_width=15, outer_white=16, angle=-2
)
save_png(fit_to_line_canvas(s16), os.path.join(EXPORT_DIR, "16.png"))

# ==============================================================================
# REGENERATE FULL 16-STICKER LIGHT & DARK REVIEW SHEETS
# ==============================================================================
def make_preview_16(bg_color, text_color, out_path, title):
    cols = 4
    cell_w, cell_h = 400, 380
    header_h = 80
    # Row 0: main + tab; Rows 1-4: 01..16
    W = cols * cell_w + 40
    H = header_h + 5 * cell_h + 40
    sheet = Image.new("RGBA", (W, H), bg_color)
    d = ImageDraw.Draw(sheet)
    f_title = ImageFont.truetype(FONT_SANS, 34)
    f_lbl = ImageFont.truetype(FONT_SANS, 22)
    d.text((30, 22), title, font=f_title, fill=text_color)

    items = [("main.png", 0, 0), ("tab.png", 1, 0)]
    for i in range(1, 17):
        r = 1 + (i - 1) // 4
        c = (i - 1) % 4
        items.append((f"{i:02d}.png", c, r))

    for fname, col, row in items:
        im = Image.open(os.path.join(EXPORT_DIR, fname)).convert("RGBA")
        x0 = 20 + col * cell_w
        y0 = header_h + row * cell_h
        d.rectangle((x0 + 6, y0 + 6, x0 + cell_w - 6, y0 + cell_h - 6), outline=(140, 140, 140, 100), width=1)
        px = x0 + (cell_w - im.width) // 2
        py = y0 + (cell_h - 40 - im.height) // 2 + 10
        sheet.alpha_composite(im, (px, py))
        lbl = f"{fname} ({im.width}x{im.height})"
        d.text((x0 + cell_w // 2, y0 + cell_h - 24), lbl, font=f_lbl, fill=text_color, anchor="mm")
    sheet.convert("RGB").save(out_path, format="PNG")


make_preview_16((140, 178, 214, 255), (25, 35, 45, 255), os.path.join(REVIEW_DIR, "preview_light.png"),
                "LINE 淺色聊天背景預覽 — 鴨舌帽阿弟的幽默日常（16張 + main/tab）")
make_preview_16((26, 28, 34, 255), (235, 238, 245, 255), os.path.join(REVIEW_DIR, "preview_dark.png"),
                "LINE 深色聊天背景預覽 — 鴨舌帽阿弟的幽默日常（16張 + main/tab）")

print("ALL 16 STICKERS + PREVIEWS GENERATED!")
