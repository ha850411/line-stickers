import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps
import numpy as np

PROJECT_DIR = "/Volumes/workspace/line-stickers/projects/cap-bro-humor"
CUTOUT_DIR = os.path.join(PROJECT_DIR, "raw", "cutouts")
EXPORT_DIR = os.path.join(PROJECT_DIR, "export")
REVIEW_DIR = os.path.join(PROJECT_DIR, "review")
os.makedirs(EXPORT_DIR, exist_ok=True)
os.makedirs(REVIEW_DIR, exist_ok=True)

FONT_BOLD = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/c4f5f063cf47a2009786f645b423c09ea75666b8.asset/AssetData/WeibeiTC-Bold.otf"
FONT_CUTE = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/9f4afe404b767c06554b8b78551e10e92f695147.asset/AssetData/WawaTC-Regular.otf"
FONT_CHALK = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/bde53ad6e1bb82eb008445d7ed26d067e4c89497.asset/AssetData/LingWaiTC-Medium.otf"
FONT_SANS = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/86ba2c91f017a3749571a82f2c6d890ac7ffb2fb.asset/AssetData/PingFang.ttc"


def load_cutout(name):
    return Image.open(os.path.join(CUTOUT_DIR, name)).convert("RGBA")


def patch_region(img, box, sample_box, feather=6):
    """Smoothly cover a small logo region using the median color + subtle texture from sample_box."""
    arr = np.array(img).copy()
    sx0, sy0, sx1, sy1 = sample_box
    sample = arr[sy0:sy1, sx0:sx1, :3]
    med = np.median(sample.reshape(-1, 3), axis=0).astype(np.uint8)
    x0, y0, x1, y1 = box
    # Create an elliptical soft mask
    h, w = y1 - y0, x1 - x0
    yy, xx = np.ogrid[:h, :w]
    cy, cx = h / 2.0, w / 2.0
    ry, rx = max(h / 2.0 - feather, 1), max(w / 2.0 - feather, 1)
    dist = np.sqrt(((yy - cy) / (h / 2.0)) ** 2 + ((xx - cx) / (w / 2.0)) ** 2)
    mask = np.clip((1.0 - dist) * (max(h, w) / max(feather * 2, 1)), 0.0, 1.0)
    mask = mask[..., None]
    # Add tiny noise so it blends naturally with fabric
    rng = np.random.default_rng(42)
    noise = rng.integers(-5, 6, size=(h, w, 3))
    fill = np.clip(med[None, None, :].astype(np.int16) + noise, 0, 255).astype(np.uint8)
    region = arr[y0:y1, x0:x1, :3].astype(np.float32)
    blended = region * (1.0 - mask) + fill.astype(np.float32) * mask
    arr[y0:y1, x0:x1, :3] = np.clip(blended, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def add_white_sticker_border(img, border_px=12, color=(255, 255, 255, 255)):
    """Add a smooth, crisp die-cut sticker border around an RGBA image."""
    w, h = img.size
    pad = border_px + 6
    canvas = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    canvas.paste(img, (pad, pad), img)
    alpha = canvas.split()[3]
    # Expand alpha using circular dilation via MaxFilter + slight smoothing
    dilated = alpha
    steps = max(1, border_px // 2)
    for _ in range(steps):
        dilated = dilated.filter(ImageFilter.MaxFilter(5))
    # Smooth anti-aliased edge
    dilated = dilated.filter(ImageFilter.GaussianBlur(1.2))
    # Threshold softly so border is solid opaque white
    d_arr = np.array(dilated).astype(np.float32)
    d_arr = np.clip((d_arr - 40) * (255.0 / 120.0), 0, 255).astype(np.uint8)
    dilated = Image.fromarray(d_arr, "L")

    border_layer = Image.new("RGBA", canvas.size, color)
    border_layer.putalpha(dilated)
    result = Image.alpha_composite(border_layer, canvas)
    return result


def add_dark_outline_text(canvas, text, pos, font_path, font_size, fill, stroke_color=(35, 24, 20, 255), stroke_width=10, outer_white=14, angle=0, anchor="mm"):
    """Draw bold humorous sticker text with dark stroke + outer white sticker border, optionally rotated."""
    font = ImageFont.truetype(font_path, font_size)
    tmp_size = (canvas.width * 2, canvas.height * 2)
    txt_layer = Image.new("RGBA", tmp_size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(txt_layer)
    cx, cy = tmp_size[0] // 2, tmp_size[1] // 2
    # Outer white glow/border
    if outer_white > 0:
        draw.text((cx, cy), text, font=font, fill=(255, 255, 255, 255),
                  stroke_width=stroke_width + outer_white, stroke_fill=(255, 255, 255, 255), anchor="mm")
    # Dark inner stroke + colored fill
    draw.text((cx, cy), text, font=font, fill=fill,
              stroke_width=stroke_width, stroke_fill=stroke_color, anchor="mm")
    bbox = txt_layer.getbbox()
    if not bbox:
        return canvas
    cropped = txt_layer.crop(bbox)
    if angle != 0:
        cropped = cropped.rotate(angle, resample=Image.BICUBIC, expand=True)
    x, y = pos
    if anchor == "mm":
        px = int(x - cropped.width / 2)
        py = int(y - cropped.height / 2)
    elif anchor == "mb":
        px = int(x - cropped.width / 2)
        py = int(y - cropped.height)
    else:
        px, py = int(x), int(y)
    canvas.alpha_composite(cropped, (px, py))
    return canvas


def draw_heart(draw, cx, cy, size, fill=(255, 95, 130, 255), outline=(45, 25, 25, 255), width=4):
    pts = []
    for i in range(60):
        t = (i / 60.0) * 2 * math.pi
        x = 16 * (math.sin(t) ** 3)
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * size / 18.0, cy + y * size / 18.0))
    draw.polygon(pts, fill=fill, outline=outline)
    # Thicker outline
    draw.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def draw_sparkle(draw, cx, cy, r, fill=(255, 230, 60, 255), outline=(45, 30, 20, 255), width=3):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4.0
        rad = r if i % 2 == 0 else r * 0.28
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    draw.polygon(pts, fill=fill, outline=outline)
    draw.line(pts + [pts[0]], fill=outline, width=width)


def draw_blush(img, cx, cy, rx, ry, color=(255, 110, 135), opacity=110):
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(*color, opacity))
    overlay = overlay.filter(ImageFilter.GaussianBlur(max(rx, ry) * 0.35))
    return Image.alpha_composite(img, overlay)


def draw_ghost_soul(size=(240, 260)):
    """Draw a cute cartoon ghost soul floating upward."""
    g = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    # Main ghost body polygon
    pts = [
        (120, 25), (165, 35), (195, 75), (200, 140), (190, 205),
        (165, 185), (145, 225), (120, 195), (95, 230), (75, 190),
        (50, 210), (45, 140), (50, 75), (80, 35)
    ]
    # White outer sticker halo
    d.polygon(pts, fill=(230, 245, 255, 240))
    d.line(pts + [pts[0]], fill=(60, 95, 130, 255), width=8, joint="curve")
    # Cute sleepy eyes & 'o' mouth
    d.ellipse((86, 86, 104, 108), fill=(50, 70, 95, 255))
    d.ellipse((136, 86, 154, 108), fill=(50, 70, 95, 255))
    d.ellipse((110, 120, 130, 145), fill=(90, 130, 170, 255))
    return g


def draw_pixel_sunglasses(width=340):
    """Draw classic 8-bit Deal With It sunglasses."""
    # Grid: 26 cols x 6 rows
    grid = [
        "11111111111111111111111111",
        "11221111111100112211111111",
        "01122111111000011221111110",
        "00112211110000001122111100",
        "00011111100000000111111000",
    ]
    rows = len(grid)
    cols = len(grid[0])
    cell = max(4, width // cols)
    img = Image.new("RGBA", (cols * cell + 8, rows * cell + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch == "0":
                continue
            color = (18, 18, 22, 255) if ch == "1" else (245, 248, 255, 255)
            x0, y0 = 4 + c * cell, 4 + r * cell
            d.rectangle((x0, y0, x0 + cell, y0 + cell), fill=color)
    return img


def draw_cartoon_thumbs_up(size=(260, 260)):
    """Draw a bold humorous cartoon thumbs-up icon."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outline = (35, 25, 20, 255)
    skin = (255, 212, 70, 255)
    cuff = (45, 135, 235, 255)
    # Cuff
    d.rounded_rectangle((28, 128, 86, 228), radius=14, fill=cuff, outline=outline, width=8)
    # Palm + curled fingers
    d.rounded_rectangle((80, 118, 215, 224), radius=28, fill=skin, outline=outline, width=8)
    # Finger divider lines
    for fy in (152, 182, 206):
        d.line((158, fy, 212, fy), fill=outline, width=6)
    # Thumb sticking straight up
    thumb_pts = [(84, 128), (112, 42), (144, 34), (156, 56), (144, 124)]
    d.polygon(thumb_pts, fill=skin)
    d.line(thumb_pts, fill=outline, width=8, joint="curve")
    # Re-cover seam cleanly
    d.rectangle((88, 122, 148, 140), fill=skin)
    return img


def fit_to_line_canvas(img, max_w=370, max_h=320, margin=12, fixed_size=None):
    """Crop transparent bounds, scale proportionally, center with margin, and ensure even dimensions."""
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    if fixed_size is not None:
        tw, th = fixed_size
        inner_w = tw - margin * 2
        inner_h = th - margin * 2
        scale = min(inner_w / img.width, inner_h / img.height)
        nw = max(1, int(round(img.width * scale)))
        nh = max(1, int(round(img.height * scale)))
        resized = img.resize((nw, nh), Image.LANCZOS)
        out = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        out.paste(resized, ((tw - nw) // 2, (th - nh) // 2), resized)
        return out

    inner_w = max_w - margin * 2
    inner_h = max_h - margin * 2
    scale = min(inner_w / img.width, inner_h / img.height)
    nw = max(1, int(round(img.width * scale)))
    nh = max(1, int(round(img.height * scale)))
    resized = img.resize((nw, nh), Image.LANCZOS)
    cw = min(max_w, nw + margin * 2)
    ch = min(max_h, nh + margin * 2)
    # Ensure even width and height
    if cw % 2 != 0:
        cw = min(max_w, cw + 1)
    if ch % 2 != 0:
        ch = min(max_h, ch + 1)
    out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    out.paste(resized, ((cw - nw) // 2, (ch - nh) // 2), resized)
    return out


def save_png(img, path):
    img.save(path, format="PNG", dpi=(72, 72), optimize=True)


# ==============================================================================
# Clean & Retouch Source Cutouts (remove brand logos / artifacts)
# ==============================================================================
c1 = load_cutout("ref_01_bearded_pout.png")  # 868x826
c1 = patch_region(c1, (365, 38, 540, 92), (320, 70, 360, 105), feather=8)

c2 = load_cutout("ref_02_ribbon_hoodie.png")  # 1050x1334
c2 = patch_region(c2, (545, 28, 725, 80), (490, 65, 540, 105), feather=8)
# Clean Champion print on left & right of ribbon
c2 = patch_region(c2, (275, 785, 425, 975), (275, 680, 360, 760), feather=14)
c2 = patch_region(c2, (645, 865, 805, 1005), (760, 740, 840, 820), feather=14)
# Remove tiny purple artifact between V fingers
c2_arr = np.array(c2)
# Check purple tint near (125..165, 600..660)
sub = c2_arr[590:670, 110:175]
purple_mask = (sub[:, :, 0] > 140) & (sub[:, :, 2] > 150) & (sub[:, :, 1] < 130)
sub[purple_mask, 3] = 0
c2_arr[590:670, 110:175] = sub
c2 = Image.fromarray(c2_arr, "RGBA")

c3 = load_cutout("ref_03_holding_board.png")  # 427x740
c4 = load_cutout("ref_04_sleeping_drool.png")  # 1108x1221
c4 = patch_region(c4, (350, 48, 560, 105), (280, 85, 340, 130), feather=8)

c5 = load_cutout("ref_05_pout_peace.png")  # 871x1012
c5 = patch_region(c5, (615, 25, 805, 88), (570, 80, 615, 125), feather=8)

# ==============================================================================
# STICKER 01: 拜託嘛～ (Puffed cheeks + peace sign + blush + hearts + sparkles)
# Use c2's uncropped upper half (head + peace hand, cropped cleanly above the ribbon!)
# ==============================================================================
s1 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))
# Crop c2 above the ribbon (y: 0..840) and soften bottom slightly with curve
p1 = c2.crop((0, 0, 1050, 770)).copy()
# Add cute anime blush on both cheeks
p1 = draw_blush(p1, 520, 365, 58, 36, color=(255, 95, 130), opacity=115)
p1 = draw_blush(p1, 710, 355, 58, 36, color=(255, 95, 130), opacity=115)
p1 = p1.resize((920, int(920 * p1.height / p1.width)), Image.LANCZOS)
p1 = add_white_sticker_border(p1, border_px=14)
s1.alpha_composite(p1, (90, 40))

# Hearts & sparkles
fx1 = Image.new("RGBA", s1.size, (0, 0, 0, 0))
d1 = ImageDraw.Draw(fx1)
draw_heart(d1, 210, 210, 56, fill=(255, 90, 140, 255))
draw_heart(d1, 930, 220, 46, fill=(255, 130, 175, 255))
draw_heart(d1, 880, 530, 36, fill=(255, 90, 140, 255))
draw_sparkle(d1, 370, 130, 40, fill=(255, 230, 70, 255))
draw_sparkle(d1, 950, 390, 34, fill=(255, 230, 70, 255))
fx1 = add_white_sticker_border(fx1, border_px=8)
s1.alpha_composite(fx1, (-14, -14))

s1 = add_dark_outline_text(
    s1, "拜託嘛～", (550, 815), FONT_CUTE, 155,
    fill=(255, 105, 155, 255), stroke_color=(75, 20, 45, 255),
    stroke_width=14, outer_white=16, angle=-3
)
save_png(fit_to_line_canvas(s1), os.path.join(EXPORT_DIR, "01.png"))

# ==============================================================================
# STICKER 02: 我準備好了！ (Giant orange-white "準備" ribbon bow + action bursts)
# ==============================================================================
s2 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))
# Orange-yellow radial anime burst behind character
bg2 = Image.new("RGBA", s2.size, (0, 0, 0, 0))
d2 = ImageDraw.Draw(bg2)
cx2, cy2 = 550, 480
for i in range(18):
    ang1 = math.radians(i * 20)
    ang2 = math.radians(i * 20 + 9)
    r_in, r_out = 180, 460 if i % 2 == 0 else 390
    pts = [
        (cx2 + math.cos(ang1) * r_in, cy2 + math.sin(ang1) * r_in),
        (cx2 + math.cos(ang1) * r_out, cy2 + math.sin(ang1) * r_out),
        (cx2 + math.cos(ang2) * r_out, cy2 + math.sin(ang2) * r_out),
        (cx2 + math.cos(ang2) * r_in, cy2 + math.sin(ang2) * r_in),
    ]
    col = (255, 165, 30, 235) if i % 2 == 0 else (255, 225, 60, 235)
    d2.polygon(pts, fill=col)
bg2 = add_white_sticker_border(bg2, border_px=10)
s2.alpha_composite(bg2, (-16, -16))

p2 = c2.crop((0, 0, 1050, 1260)).copy()
p2 = p2.resize((700, int(700 * p2.height / p2.width)), Image.LANCZOS)
p2 = add_white_sticker_border(p2, border_px=14)
s2.alpha_composite(p2, (195, 20))

s2 = add_dark_outline_text(
    s2, "我準備好了！", (550, 825), FONT_BOLD, 142,
    fill=(255, 120, 20, 255), stroke_color=(45, 20, 10, 255),
    stroke_width=14, outer_white=16, angle=-4
)
save_png(fit_to_line_canvas(s2), os.path.join(EXPORT_DIR, "02.png"))

# ==============================================================================
# STICKER 03: 已斷線… (Sleeping with drool foam + floating ghost soul + Zzz)
# ==============================================================================
s3 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))
p3 = c4.crop((0, 0, 1108, 1040)).copy()
# Cool sleepy blue tint slightly
p3_rgb = ImageEnhance.Color(p3.convert("RGB")).enhance(0.88)
p3 = Image.merge("RGBA", (*p3_rgb.split(), p3.split()[3]))
p3 = p3.resize((780, int(780 * p3.height / p3.width)), Image.LANCZOS)
p3 = add_white_sticker_border(p3, border_px=14)
s3.alpha_composite(p3, (60, 140))

# Floating cartoon ghost soul rising from top-right
ghost = draw_ghost_soul((240, 260)).rotate(-12, resample=Image.BICUBIC, expand=True)
ghost = add_white_sticker_border(ghost, border_px=10)
s3.alpha_composite(ghost, (730, 45))

# Zzz text
s3 = add_dark_outline_text(
    s3, "Zzz", (855, 420), FONT_CUTE, 110,
    fill=(120, 200, 255, 255), stroke_color=(25, 50, 95, 255),
    stroke_width=10, outer_white=12, angle=14
)
s3 = add_dark_outline_text(
    s3, "已斷線…", (560, 820), FONT_BOLD, 155,
    fill=(130, 185, 255, 255), stroke_color=(25, 35, 75, 255),
    stroke_width=14, outer_white=16, angle=2
)
save_png(fit_to_line_canvas(s3), os.path.join(EXPORT_DIR, "03.png"))

# ==============================================================================
# STICKER 04: 我就爛 (Holding chalkboard — PII "張智瑋" removed, chalk "我就爛" written!)
# ==============================================================================
s4 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))
p4 = c3.crop((0, 0, 427, 565)).copy()
# Upscale cleanly first so chalkboard chalk text is super crisp
p4 = p4.resize((720, int(720 * p4.height / p4.width)), Image.LANCZOS)
# Locate board on resized p4 (scale = 720 / 427 = 1.686)
# Original board inner area (between hands): x=165..380, y=292..376 -> scaled: x=278..640, y=492..634
d4 = ImageDraw.Draw(p4)
# Slightly rotated board polygon matching original tilt (~ -1.8 deg)
board_poly = [(276, 496), (644, 486), (646, 626), (280, 636)]
d4.polygon(board_poly, fill=(24, 26, 28, 255))
# Subtle chalk dust border
d4.line(board_poly + [board_poly[0]], fill=(65, 70, 72, 255), width=3)

# Draw chalk "我就爛" right on the black board!
chalk_layer = Image.new("RGBA", p4.size, (0, 0, 0, 0))
cd = ImageDraw.Draw(chalk_layer)
f_chalk = ImageFont.truetype(FONT_CHALK, 96)
cd.text((460, 560), "我就爛", font=f_chalk, fill=(255, 248, 175, 255),
        stroke_width=2, stroke_fill=(255, 248, 175, 255), anchor="mm")
# Cute chalk sparkles on board corners (matching the original playful vibe without PII)
draw_sparkle(cd, 308, 524, 14, fill=(255, 240, 150, 230), outline=(255, 240, 150, 230), width=1)
draw_sparkle(cd, 614, 594, 14, fill=(255, 240, 150, 230), outline=(255, 240, 150, 230), width=1)
chalk_layer = chalk_layer.rotate(1.6, center=(460, 560), resample=Image.BICUBIC)
p4 = Image.alpha_composite(p4, chalk_layer)

p4 = add_white_sticker_border(p4, border_px=14)
s4.alpha_composite(p4, (175, 20))

# Also add bold readable sticker subtitle at bottom so it pops at small thumbnail size
s4 = add_dark_outline_text(
    s4, "我就爛", (550, 840), FONT_BOLD, 150,
    fill=(255, 235, 90, 255), stroke_color=(35, 30, 20, 255),
    stroke_width=14, outer_white=16, angle=-2
)
save_png(fit_to_line_canvas(s4), os.path.join(EXPORT_DIR, "04.png"))

# ==============================================================================
# STICKER 05: 穩的啦 (Bearded pout + rainbow wristband peace sign, chest fully covered by banner!)
# ==============================================================================
s5 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))
# Crop c1 to y=0..690, then mask out chest below y=540 EXCEPT the left hand/wrist (x < 330)
p5 = c1.crop((0, 0, 868, 720)).copy()
p5_arr = np.array(p5)
# Mask out the bare chest cleanly below collarbone on right/center, keeping peace hand cleanly visible
yy, xx = np.ogrid[:p5_arr.shape[0], :p5_arr.shape[1]]
# Curved cut so right shoulder tapers softly behind the banner
chest_cut = (yy > 515) & (xx > 315)
p5_arr[chest_cut, 3] = 0
p5_arr[(yy > 470) & (xx > 710), 3] = 0
p5 = Image.fromarray(p5_arr, "RGBA")
p5 = p5.resize((880, int(880 * p5.height / p5.width)), Image.LANCZOS)
p5 = add_white_sticker_border(p5, border_px=14)
s5.alpha_composite(p5, (110, 45))

# Add a stylish dark-green & gold ribbon banner across the bottom covering neck/chest line completely!
banner = Image.new("RGBA", s5.size, (0, 0, 0, 0))
bd = ImageDraw.Draw(banner)
bd.rounded_rectangle((170, 595, 960, 860), radius=48, fill=(28, 155, 95, 255), outline=(255, 255, 255, 255), width=16)
bd.rounded_rectangle((184, 609, 946, 846), radius=38, outline=(255, 225, 75, 255), width=8)
s5.alpha_composite(banner)

# Gold sparkles around peace sign & head
fx5 = Image.new("RGBA", s5.size, (0, 0, 0, 0))
d5 = ImageDraw.Draw(fx5)
draw_sparkle(d5, 165, 250, 44, fill=(255, 225, 60, 255))
draw_sparkle(d5, 935, 230, 48, fill=(255, 225, 60, 255))
draw_sparkle(d5, 890, 440, 32, fill=(255, 245, 140, 255))
fx5 = add_white_sticker_border(fx5, border_px=8)
s5.alpha_composite(fx5, (-14, -14))

s5 = add_dark_outline_text(
    s5, "穩的啦", (565, 728), FONT_BOLD, 162,
    fill=(255, 238, 85, 255), stroke_color=(20, 55, 35, 255),
    stroke_width=14, outer_white=0, angle=-2
)
save_png(fit_to_line_canvas(s5), os.path.join(EXPORT_DIR, "05.png"))

# ==============================================================================
# STICKER 06: 你認真的？ (Extreme big-head deadpan zoom + manga doom lines + sweat drop + ？)
# ==============================================================================
s6 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))
# Crop just the head/neck from c3 (y: 0..225, x: 95..295)
head6 = c3.crop((92, 0, 292, 225)).copy()
head6 = head6.resize((580, int(580 * head6.height / head6.width)), Image.LANCZOS)
# Cool dramatic contrast + slight blue shadow at top of forehead
h6_rgb = ImageEnhance.Contrast(head6.convert("RGB")).enhance(1.18)
head6 = Image.merge("RGBA", (*h6_rgb.split(), head6.split()[3]))
# Add brighter cyan-blue manga doom lines across forehead
doom = Image.new("RGBA", head6.size, (0, 0, 0, 0))
dd = ImageDraw.Draw(doom)
for lx in range(130, 440, 26):
    dd.line((lx, 190, lx, 315), fill=(70, 145, 255, 215), width=8)
# Mask doom lines to head alpha
doom_a = Image.fromarray(np.minimum(np.array(doom.split()[3]), np.array(head6.split()[3])), "L")
doom.putalpha(doom_a)
head6 = Image.alpha_composite(head6, doom)

head6 = head6.rotate(7, resample=Image.BICUBIC, expand=True)
head6 = add_white_sticker_border(head6, border_px=14)
s6.alpha_composite(head6, (105, 25))

# Giant comic sweat drop on temple
sweat = Image.new("RGBA", (140, 190), (0, 0, 0, 0))
sd = ImageDraw.Draw(sweat)
sweat_pts = [(70, 12), (112, 105), (110, 145), (70, 172), (30, 145), (28, 105)]
sd.polygon(sweat_pts, fill=(95, 205, 255, 255))
sd.line(sweat_pts + [sweat_pts[0]], fill=(25, 65, 120, 255), width=8, joint="curve")
sd.ellipse((48, 110, 68, 138), fill=(255, 255, 255, 220))
sweat = add_white_sticker_border(sweat, border_px=8)
s6.alpha_composite(sweat, (595, 170))

# Giant bold question marks on the right
s6 = add_dark_outline_text(
    s6, "？！", (875, 310), FONT_BOLD, 220,
    fill=(255, 70, 70, 255), stroke_color=(45, 15, 15, 255),
    stroke_width=16, outer_white=16, angle=12
)
s6 = add_dark_outline_text(
    s6, "你認真的？", (550, 815), FONT_BOLD, 146,
    fill=(255, 230, 60, 255), stroke_color=(30, 25, 20, 255),
    stroke_width=14, outer_white=16, angle=-3
)
save_png(fit_to_line_canvas(s6), os.path.join(EXPORT_DIR, "06.png"))

# ==============================================================================
# STICKER 07: 我就帥 (Flipped big-head + 8-bit pixel sunglasses + gold sparkles!)
# ==============================================================================
s7 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))
# Crop uncropped head + shoulders of c2, flip horizontally for fresh silhouette!
head7 = c2.crop((340, 0, 930, 660)).copy()
head7 = ImageOps.mirror(head7)
head7 = head7.resize((720, int(720 * head7.height / head7.width)), Image.LANCZOS)

# Put 8-bit pixel sunglasses right over his eyes!
shades = draw_pixel_sunglasses(400).rotate(4, resample=Image.BICUBIC, expand=True)
head7.alpha_composite(shades, (140, 290))

head7 = add_white_sticker_border(head7, border_px=14)
s7.alpha_composite(head7, (175, 15))

# Gold gleam & sparkles
fx7 = Image.new("RGBA", s7.size, (0, 0, 0, 0))
d7 = ImageDraw.Draw(fx7)
draw_sparkle(d7, 420, 370, 50, fill=(255, 250, 150, 255))
draw_sparkle(d7, 890, 180, 46, fill=(255, 215, 40, 255))
draw_sparkle(d7, 175, 420, 38, fill=(255, 215, 40, 255))
fx7 = add_white_sticker_border(fx7, border_px=8)
s7.alpha_composite(fx7, (-14, -14))

s7 = add_dark_outline_text(
    s7, "我就帥", (550, 815), FONT_BOLD, 165,
    fill=(255, 215, 40, 255), stroke_color=(40, 25, 10, 255),
    stroke_width=14, outer_white=16, angle=-4
)
save_png(fit_to_line_canvas(s7), os.path.join(EXPORT_DIR, "07.png"))

# ==============================================================================
# STICKER 08: 好喔 (Dramatic monochrome deadpan face + bright cartoon thumbs-up!)
# ==============================================================================
s8 = Image.new("RGBA", (1100, 960), (0, 0, 0, 0))
# Crop bearded deadpan face-only from c1 (no hand, no chest!), convert to dramatic high-contrast monochrome
head8 = c1.crop((245, 0, 695, 520)).copy()
# Erase stray peace-sign fingertip on the bottom-left corner of the crop
h8_arr = np.array(head8)
h8_arr[330:, :85, 3] = 0
head8 = Image.fromarray(h8_arr, "RGBA")
g8 = ImageOps.grayscale(head8.convert("RGB"))
g8 = ImageEnhance.Contrast(g8).enhance(1.25)
head8 = Image.merge("RGBA", (g8, g8, g8, head8.split()[3]))
head8 = head8.resize((610, int(610 * head8.height / head8.width)), Image.LANCZOS)
head8 = add_white_sticker_border(head8, border_px=14)
s8.alpha_composite(head8, (75, 45))

# Bright colorful cartoon thumbs-up next to his deadpan monochrome face!
thumb = draw_cartoon_thumbs_up((310, 310)).rotate(-10, resample=Image.BICUBIC, expand=True)
thumb = add_white_sticker_border(thumb, border_px=12)
s8.alpha_composite(thumb, (665, 255))

s8 = add_dark_outline_text(
    s8, "好喔", (550, 815), FONT_BOLD, 175,
    fill=(80, 225, 235, 255), stroke_color=(20, 45, 55, 255),
    stroke_width=14, outer_white=16, angle=3
)
save_png(fit_to_line_canvas(s8), os.path.join(EXPORT_DIR, "08.png"))

# ==============================================================================
# MAIN.PNG (240 x 240): Most iconic & colorful sticker (02 "我準備好了！")
# ==============================================================================
main_img = fit_to_line_canvas(s2, fixed_size=(240, 240), margin=8)
save_png(main_img, os.path.join(EXPORT_DIR, "main.png"))

# ==============================================================================
# TAB.PNG (96 x 74): Crisp clean big-head icon in dark charcoal cap (NO text!)
# ==============================================================================
tab_head = c2.crop((390, 0, 865, 555)).copy()
tab_head = add_white_sticker_border(tab_head, border_px=18)
tab_img = fit_to_line_canvas(tab_head, fixed_size=(96, 74), margin=4)
save_png(tab_img, os.path.join(EXPORT_DIR, "tab.png"))

# ==============================================================================
# REVIEW SHEETS (Light & Dark LINE chat backgrounds)
# ==============================================================================
def make_preview(bg_color, text_color, out_path, title):
    cols = 4
    cell_w, cell_h = 400, 380
    header_h = 80
    # Row 1: main + tab; Rows 2-3: 01..08
    W = cols * cell_w + 40
    H = header_h + 3 * cell_h + 40
    sheet = Image.new("RGBA", (W, H), bg_color)
    d = ImageDraw.Draw(sheet)
    f_title = ImageFont.truetype(FONT_SANS, 34)
    f_lbl = ImageFont.truetype(FONT_SANS, 22)
    d.text((30, 22), title, font=f_title, fill=text_color)

    items = [
        ("main.png", 0, 0), ("tab.png", 1, 0),
        ("01.png", 0, 1), ("02.png", 1, 1), ("03.png", 2, 1), ("04.png", 3, 1),
        ("05.png", 0, 2), ("06.png", 1, 2), ("07.png", 2, 2), ("08.png", 3, 2),
    ]
    for fname, col, row in items:
        im = Image.open(os.path.join(EXPORT_DIR, fname)).convert("RGBA")
        x0 = 20 + col * cell_w
        y0 = header_h + row * cell_h
        # Subtle cell frame
        d.rectangle((x0 + 6, y0 + 6, x0 + cell_w - 6, y0 + cell_h - 6), outline=(140, 140, 140, 100), width=1)
        px = x0 + (cell_w - im.width) // 2
        py = y0 + (cell_h - 40 - im.height) // 2 + 10
        sheet.alpha_composite(im, (px, py))
        lbl = f"{fname} ({im.width}x{im.height})"
        d.text((x0 + cell_w // 2, y0 + cell_h - 24), lbl, font=f_lbl, fill=text_color, anchor="mm")
    sheet.convert("RGB").save(out_path, format="PNG")


make_preview((140, 178, 214, 255), (25, 35, 45, 255), os.path.join(REVIEW_DIR, "preview_light.png"),
             "LINE 淺色聊天背景預覽 — 鴨舌帽阿弟的幽默日常（8張 + main/tab）")
make_preview((26, 28, 34, 255), (235, 238, 245, 255), os.path.join(REVIEW_DIR, "preview_dark.png"),
             "LINE 深色聊天背景預覽 — 鴨舌帽阿弟的幽默日常（8張 + main/tab）")

print("ALL STICKERS AND PREVIEWS GENERATED SUCCESSFULLY!")
