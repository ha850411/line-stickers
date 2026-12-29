#!/usr/bin/env python3
"""
Build 16 animated LINE stickers (APNG) + main.png (APNG) + tab.png (static PNG)
from 2x3 chroma-key green (#00FF00) expression sprite sheets.
"""
import os
import sys
import json
import math
import shutil
import struct
import zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = Path(__file__).resolve().parent
SHEETS_DIR = BASE / "source" / "sheets"
FRAMES_DIR = BASE / "source" / "frames"
EXPORT_DIR = BASE / "export"
REVIEW_DIR = BASE / "review"
FONT_PATH = BASE / "source" / "font.ttf"

# Sticker specifications: (id, text, fill_color, outline_color, text_style, durations_ms, loop_count)
# Each sticker uses 6 distinct keyframes; sum(durations_ms) == 1000 (exact 1s per loop), loop_count == 3 (total 3s <= 4s).
STICKERS = [
    (1,  "冷住", ["#8CE8FF"], "#0A3A66", "frost",   [190, 150, 160, 190, 160, 150], 3),
    (2,  "欸 漂亮", ["#FFE03B"], "#4A2100", "sparkle", [180, 150, 180, 170, 170, 150], 3),
    (3,  "冷靜", ["#8AF5DF"], "#0A423C", "calm",    [200, 160, 180, 170, 150, 140], 3),
    (4,  "7777777777777777777777", ["#FFE93B"], "#3B1566", "seven", [180, 150, 180, 170, 170, 150], 3),
    (5,  "完全法克", ["#FF5C5C"], "#3D0505", "anger",   [180, 150, 180, 170, 170, 150], 3),
    (6,  "扯", ["#FF9B3D"], "#471900", "shock",   [170, 150, 200, 170, 160, 150], 3),
    (7,  "已斷線", ["#B5CCFF"], "#1C2452", "sleep",   [200, 160, 180, 180, 140, 140], 3),
    (8,  "笑死", ["#FFE44D"], "#4F2200", "laugh",   [170, 150, 190, 180, 160, 150], 3),
    (9,  "烙幹", ["#FFB347"], "#4A1E00", "run",     [180, 140, 170, 170, 180, 160], 3),
    (10, "帥帥帥", ["#FFD86B"], "#2C1800", "cool",    [180, 140, 180, 200, 160, 140], 3),
    (11, "蛤？", ["#8CE6FF"], "#0E3459", "huh",     [190, 160, 180, 170, 150, 150], 3),
    (12, "先不要", ["#FF7A8A"], "#4D0B18", "nope",    [180, 150, 180, 170, 170, 150], 3),
    (13, "你要不要吃哈密瓜", ["#A8FF60"], "#154000", "praise",  [180, 150, 180, 170, 170, 150], 3),
    (14, "拜託啦", ["#FF9EC4"], "#521030", "plead",   [190, 160, 170, 180, 150, 150], 3),
    (15, "好喔", ["#D0B8FF"], "#2B1854", "meh",     [200, 160, 180, 160, 150, 150], 3),
    (16, "skrrrr", ["#66F5D4"], "#0A3D36", "go",      [180, 150, 180, 170, 170, 150], 3),
]


def chromakey_remove(img: Image.Image) -> Image.Image:
    """High-precision green-screen (#00FF00) removal with despill and clean anti-aliased edges."""
    rgba = np.array(img.convert("RGBA"), dtype=np.float32)
    r, g, b = rgba[..., 0], rgba[..., 1], rgba[..., 2]

    # Greenness score: how much green exceeds the max of red and blue
    rb_max = np.maximum(r, b)
    green_excess = g - rb_max

    # Soft alpha ramp tuned for pure #00FF00 background without eating skin/grey/white
    # Background pixels have g ~ 240-255, r < 60, b < 60 => green_excess > 150
    # Edge pixels have green_excess in [25, 110]
    lo, hi = 24.0, 95.0
    alpha = np.clip((hi - green_excess) / (hi - lo), 0.0, 1.0)

    # Also protect very dark pixels (black cap/hair) from false keying
    brightness = (r + g + b) / 3.0
    alpha = np.where((g < 90.0) & (green_excess < 45.0), 1.0, alpha)

    # Despill: clamp green channel on foreground/edge pixels so no green halo remains
    # Where green_excess > 0, reduce green toward rb_max
    despill_g = np.minimum(g, rb_max + np.maximum(0.0, 8.0 * alpha))
    # Blend despill smoothly based on how green-contaminated the pixel is
    spill_mask = np.clip((green_excess - 8.0) / 40.0, 0.0, 1.0)
    g_clean = g * (1.0 - spill_mask) + despill_g * spill_mask

    # Clean tiny isolated noise at edges using alpha threshold
    out = np.empty_like(rgba, dtype=np.uint8)
    out[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    out[..., 1] = np.clip(g_clean, 0, 255).astype(np.uint8)
    out[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)

    pil_out = Image.fromarray(out, "RGBA")

    # Slight morphological cleanup on alpha to remove 1px green fringe artifacts
    a_ch = pil_out.getchannel("A")
    # Erode 1px lightly via MinFilter(3) blended with original to kill halo while keeping smoothness
    a_min = a_ch.filter(ImageFilter.MinFilter(3))
    a_arr = np.array(a_ch, dtype=np.float32)
    a_min_arr = np.array(a_min, dtype=np.float32)
    # Apply slight shrink only on semi-transparent boundary pixels
    a_final = np.where(a_arr < 245, np.minimum(a_arr, a_min_arr * 0.7 + a_arr * 0.3), a_arr)
    a_final = np.where(a_final < 20, 0, a_final)
    pil_out.putalpha(Image.fromarray(a_final.astype(np.uint8), "L"))
    return pil_out


def split_2x3(sheet: Image.Image) -> list[Image.Image]:
    """Split a 2-row x 3-column sprite sheet cleanly into 6 cells."""
    w, h = sheet.size
    cw = w / 3.0
    ch = h / 2.0
    cells = []
    # Trim a tiny 2px safety inset on internal edges to avoid bleeding from neighbor cells
    inset = 2
    for row in range(2):
        for col in range(3):
            x0 = int(round(col * cw)) + (inset if col > 0 else 0)
            y0 = int(round(row * ch)) + (inset if row > 0 else 0)
            x1 = int(round((col + 1) * cw)) - (inset if col < 2 else 0)
            y1 = int(round((row + 1) * ch)) - (inset if row < 1 else 0)
            cells.append(sheet.crop((x0, y0, x1, y1)))
    return cells


def add_white_sticker_border(im: Image.Image, radius: int = 5) -> Image.Image:
    """Add a smooth solid white sticker outline around the non-transparent character."""
    a = im.getchannel("A")
    # Smooth expanded mask
    mask = a.point(lambda p: 255 if p > 80 else 0)
    expanded = mask.filter(ImageFilter.MaxFilter(radius * 2 + 1))
    expanded = expanded.filter(ImageFilter.GaussianBlur(1.0))
    expanded = expanded.point(lambda p: 255 if p > 110 else int(p * 2.2))

    # Subtle dark hairline outside white border for crispness on pure white backgrounds
    outer = expanded.filter(ImageFilter.MaxFilter(3))
    bg = Image.new("RGBA", im.size, (32, 32, 40, 0))
    bg.putalpha(outer.point(lambda p: int(p * 0.35)))

    white = Image.new("RGBA", im.size, (255, 255, 255, 255))
    white.putalpha(expanded)

    out = Image.alpha_composite(bg, white)
    out = Image.alpha_composite(out, im)
    return out


def draw_star4(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill, outline=(40, 20, 0, 255), ow: int = 3):
    """Draw a crisp 4-point comic sparkle star."""
    ir = r * 0.30
    pts = [
        (cx, cy - r), (cx + ir, cy - ir),
        (cx + r, cy), (cx + ir, cy + ir),
        (cx, cy + r), (cx - ir, cy + ir),
        (cx - r, cy), (cx - ir, cy - ir),
    ]
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=outline, width=ow, joint="curve")


def draw_anger_vein(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color=(255, 55, 65, 255)):
    """Draw a crisp anime-style comic anger mark."""
    o = r * 0.28
    for sx in (-1, 1):
        for sy in (-1, 1):
            pts = [
                (cx + sx * (r * 0.95), cy + sy * o),
                (cx + sx * o, cy + sy * o),
                (cx + sx * o, cy + sy * (r * 0.95)),
            ]
            d.line(pts, fill=(255, 255, 255, 255), width=11, joint="curve")
            d.line(pts, fill=(70, 5, 10, 255), width=8, joint="curve")
            d.line(pts, fill=color, width=5, joint="curve")


def draw_heart(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill=(255, 120, 170, 255)):
    """Draw a cute comic heart."""
    pts = [
        (cx, cy + r),
        (cx - r, cy),
        (cx - r * 0.92, cy - r * 0.55),
        (cx - r * 0.45, cy - r * 0.82),
        (cx, cy - r * 0.38),
        (cx + r * 0.45, cy - r * 0.82),
        (cx + r * 0.92, cy - r * 0.55),
        (cx + r, cy),
    ]
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=5, joint="curve")
    d.line(pts + [pts[0]], fill=(120, 20, 60, 255), width=3, joint="curve")


def draw_sunburst(d: ImageDraw.ImageDraw, cx: float, cy: float, rx: float, ry: float, n_rays: int,
                  phase: float, fill_col, outline_col, inner_r: float = 0.42, wobble: float = 0.08):
    """Draw animated comic sunburst / impact rays inside an elliptical mask area."""
    step = math.pi * 2 / n_rays
    for k in range(n_rays):
        ang = k * step + phase
        scale = 1.0 + wobble * math.sin(phase * 3 + k * 1.7)
        a0 = ang - step * 0.24
        a1 = ang + step * 0.24
        p0 = (cx + math.cos(a0) * rx * inner_r, cy + math.sin(a0) * ry * inner_r)
        p1 = (cx + math.cos(ang) * rx * scale, cy + math.sin(ang) * ry * scale)
        p2 = (cx + math.cos(a1) * rx * inner_r, cy + math.sin(a1) * ry * inner_r)
        d.polygon([p0, p1, p2], fill=fill_col)
        d.line([p0, p1, p2], fill=outline_col, width=3, joint="curve")


def draw_bg_effects(w: int, h: int, style: str, frame_idx: int) -> Image.Image:
    """Create lively animated thematic background graphics placed BEHIND the character."""
    bg = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(bg, "RGBA")
    phase = frame_idx * (math.pi * 2 / 6.0)
    cx, cy = w / 2.0, h * 0.47
    pulse = 1.0 + 0.045 * math.sin(phase)

    if style == "frost":
        # Iconic icy octagonal frost badge behind character (inspired by original 10_冷住.png!)
        rx, ry = 252 * pulse, 212 * pulse
        ch = 58
        pts = [
            (cx - rx + ch, cy - ry), (cx + rx - ch, cy - ry),
            (cx + rx, cy - ry + ch), (cx + rx, cy + ry - ch),
            (cx + rx - ch, cy + ry), (cx - rx + ch, cy + ry),
            (cx - rx, cy + ry - ch), (cx - rx, cy - ry + ch),
        ]
        # White outer sticker border -> deep ice blue rim -> bright frost fill
        d.polygon(pts, fill=(165, 232, 255, 220))
        # Animated diagonal icy glint sweeping across the badge
        gx = cx - 220 + ((frame_idx * 85) % 440)
        glint = [(gx, cy - ry + 18), (gx + 55, cy - ry + 18), (gx - 35, cy + ry - 18), (gx - 90, cy + ry - 18)]
        glint_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glint_layer, "RGBA")
        gd.polygon(glint, fill=(255, 255, 255, 135))
        # Mask glint to the octagon
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        glint_layer.putalpha(Image.fromarray(np.minimum(np.array(glint_layer.getchannel("A")), np.array(mask))))
        bg = Image.alpha_composite(bg, glint_layer)
        d = ImageDraw.Draw(bg, "RGBA")
        d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=14, joint="curve")
        d.line(pts + [pts[0]], fill=(30, 125, 200, 255), width=7, joint="curve")

    elif style == "sparkle":
        # Warm golden sunburst rays + soft sunny glow
        d.ellipse([cx - 210 * pulse, cy - 175 * pulse, cx + 210 * pulse, cy + 175 * pulse], fill=(255, 238, 140, 150))
        draw_sunburst(d, cx, cy, 285, 225, 14, phase * 0.25, (255, 208, 48, 225), (255, 255, 255, 235), inner_r=0.45)

    elif style == "calm":
        # Expanding/contracting serene mint zen breathing rings
        for ring_i in range(3):
            prog = ((frame_idx / 6.0) + ring_i / 3.0) % 1.0
            rx = 120 + prog * 165
            ry = 100 + prog * 135
            alpha = int((1.0 - prog) * 175)
            d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
                      fill=(130, 245, 220, max(0, alpha // 3)),
                      outline=(110, 238, 215, alpha), width=8)
        d.ellipse([cx - 195 * pulse, cy - 165 * pulse, cx + 195 * pulse, cy + 165 * pulse],
                  fill=(170, 250, 235, 130), outline=(255, 255, 255, 210), width=5)

    elif style == "seven":
        # Arcade purple-gold hype badge + dynamic rotating gold rays (homage to original 777!)
        rx, ry = 258, 212
        d.rounded_rectangle([cx - rx, cy - ry, cx + rx, cy + ry], radius=48,
                            fill=(88, 32, 165, 215), outline=(255, 255, 255, 255), width=10)
        d.rounded_rectangle([cx - rx + 6, cy - ry + 6, cx + rx - 6, cy + ry - 6], radius=42,
                            outline=(255, 225, 60, 255), width=5)
        draw_sunburst(d, cx, cy, 248, 198, 12, phase * 0.35, (255, 215, 45, 165), (255, 245, 170, 200), inner_r=0.35)

    elif style == "anger":
        # Jagged fiery red-orange rage aura vibrating with fury
        jx = math.sin(phase * 3) * 6
        jy = math.cos(phase * 2) * 4
        pts = []
        n_spikes = 22
        for k in range(n_spikes * 2):
            ang = k * math.pi / n_spikes + phase * 0.15
            rad = 1.0 if k % 2 == 0 else 0.72
            jit = 1.0 + 0.07 * math.sin(k * 2.3 + phase * 2)
            pts.append((cx + jx + math.cos(ang) * 278 * rad * jit, cy + jy + math.sin(ang) * 226 * rad * jit))
        d.polygon(pts, fill=(255, 62, 52, 225))
        d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=10, joint="curve")
        d.line(pts + [pts[0]], fill=(120, 10, 10, 255), width=5, joint="curve")
        # Inner hot orange core
        pts_in = []
        for k in range(n_spikes * 2):
            ang = k * math.pi / n_spikes - phase * 0.15
            rad = 0.82 if k % 2 == 0 else 0.58
            pts_in.append((cx + jx + math.cos(ang) * 250 * rad, cy + jy + math.sin(ang) * 200 * rad))
        d.polygon(pts_in, fill=(255, 155, 45, 200))

    elif style == "shock":
        # Electric orange-yellow comic shockwave spikes
        pts = []
        n_spikes = 18
        for k in range(n_spikes * 2):
            ang = k * math.pi / n_spikes + (0.08 if frame_idx % 2 else 0.0)
            rad = 1.0 if k % 2 == 0 else 0.62
            pts.append((cx + math.cos(ang) * 285 * rad, cy + math.sin(ang) * 230 * rad))
        d.polygon(pts, fill=(255, 195, 50, 225))
        d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=10, joint="curve")
        d.line(pts + [pts[0]], fill=(160, 55, 0, 255), width=5, joint="curve")

    elif style == "sleep":
        # Dreamy twilight indigo cloud aura
        d.ellipse([cx - 240 * pulse, cy - 190 * pulse, cx + 240 * pulse, cy + 190 * pulse],
                  fill=(48, 62, 128, 190), outline=(255, 255, 255, 220), width=7)

    elif style == "laugh":
        draw_sunburst(d, cx, cy, 290, 232, 16, phase * 0.35, (255, 222, 65, 225), (255, 255, 255, 235), inner_r=0.40)

    elif style == "run":
        # Dynamic horizontal orange/yellow comic speed lines behind runner
        for i in range(7):
            y = 58 + i * 62 + int(math.sin(phase + i) * 6)
            x0 = 20 + ((frame_idx * 38 + i * 29) % 75)
            x1 = x0 + 180 + (i % 3) * 45
            d.line([(x0, y), (x1, y)], fill=(255, 255, 255, 230), width=14)
            d.line([(x0 + 4, y), (x1 - 4, y)], fill=(255, 185, 55, 240), width=7)

    elif style == "cool":
        # Sleek golden-black luxury flare
        draw_sunburst(d, cx, cy, 280, 224, 12, phase * 0.25, (255, 210, 80, 210), (45, 25, 0, 220), inner_r=0.42)

    elif style == "huh":
        d.ellipse([cx - 220 * pulse, cy - 180 * pulse, cx + 220 * pulse, cy + 180 * pulse],
                  fill=(145, 225, 255, 165), outline=(255, 255, 255, 220), width=6)

    elif style == "nope":
        # Big bold comic X burst behind character
        s = 175 * pulse
        for p0, p1 in [((cx - s, cy - s * 0.8), (cx + s, cy + s * 0.8)),
                       ((cx + s, cy - s * 0.8), (cx - s, cy + s * 0.8))]:
            d.line([p0, p1], fill=(255, 255, 255, 245), width=42)
            d.line([p0, p1], fill=(255, 85, 105, 230), width=28)

    elif style == "praise":
        draw_sunburst(d, cx, cy, 288, 228, 14, phase * 0.3, (165, 255, 95, 215), (255, 255, 255, 235), inner_r=0.42)

    elif style == "plead":
        d.ellipse([cx - 225 * pulse, cy - 185 * pulse, cx + 225 * pulse, cy + 185 * pulse],
                  fill=(255, 190, 220, 170), outline=(255, 255, 255, 230), width=7)

    elif style == "meh":
        d.ellipse([cx - 215 * pulse, cy - 175 * pulse, cx + 215 * pulse, cy + 175 * pulse],
                  fill=(195, 180, 240, 155), outline=(255, 255, 255, 210), width=6)

    elif style == "go":
        draw_sunburst(d, cx, cy, 290, 230, 14, phase * 0.35, (95, 245, 210, 220), (255, 255, 255, 235), inner_r=0.40)

    return bg


def draw_fg_effects(w: int, h: int, style: str, frame_idx: int) -> Image.Image:
    """Add crisp animated foreground accents strictly in outer corners (NEVER covering face!)."""
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    phase = frame_idx * (math.pi * 2 / 6.0)

    if style == "frost":
        # Subtle twinkling frost diamonds in upper corners
        for idx, (sx, sy, sr) in enumerate([(62, 62, 18), (w - 64, 58, 20), (54, 245, 14), (w - 56, 240, 15)]):
            sc = 0.75 + 0.35 * math.sin(phase + idx * 1.4)
            draw_star4(d, sx, sy, sr * sc, (215, 248, 255, 255), (20, 100, 180, 255), 3)

    elif style == "sparkle":
        # Golden 4-point sparkles popping around upper corners
        spots = [(68, 72, 26), (w - 68, 68, 28), (52, 195, 18), (w - 56, 190, 20)]
        for idx, (sx, sy, sr) in enumerate(spots):
            sc = 0.65 + 0.45 * abs(math.sin(phase + idx * 1.1))
            dy = math.sin(phase + idx) * 6
            draw_star4(d, sx, sy + dy, sr * sc, (255, 242, 110, 255), (120, 55, 0, 255), 4)

    elif style == "calm":
        # Gentle floating sparkle dots
        for idx, (sx, sy, r) in enumerate([(75, 95, 9), (w - 78, 88, 11), (62, 210, 7), (w - 64, 205, 8)]):
            dy = math.sin(phase + idx * 1.5) * 10
            d.ellipse([sx - r, sy + dy - r, sx + r, sy + dy + r], fill=(200, 255, 245, 235), outline=(255, 255, 255, 255), width=3)

    elif style == "seven":
        # Floating mini glowing gold "7" badges in top corners!
        f7 = ImageFont.truetype(str(FONT_PATH), 56)
        try:
            f7.set_variation_by_axes([900])
        except Exception:
            pass
        for idx, (sx, sy) in enumerate([(52, 42), (w - 102, 42)]):
            dy = math.sin(phase + idx * math.pi) * 8
            d.text((sx, sy + dy), "7", font=f7, fill="#FFE93B", stroke_width=8, stroke_fill="#FFFFFF")
            d.text((sx, sy + dy), "7", font=f7, fill="#FFE93B", stroke_width=4, stroke_fill="#3B1566")
        for idx, (sx, sy, sr) in enumerate([(w - 62, 165, 20), (62, 168, 18)]):
            sc = 0.7 + 0.4 * abs(math.sin(phase + idx))
            draw_star4(d, sx, sy, sr * sc, (255, 240, 90, 255), (60, 20, 100, 255), 3)

    elif style == "anger":
        # Pulsing anime anger vein mark in top-right + fiery sparks
        sc = 1.0 + 0.16 * math.sin(phase * 2)
        draw_anger_vein(d, w - 82, 82, 34 * sc)
        # Rising rage sparks on left
        for idx, (sx, sy) in enumerate([(64, 150), (88, 92), (56, 220)]):
            dy = -((frame_idx * 10 + idx * 14) % 28)
            draw_star4(d, sx, sy + dy, 14, (255, 230, 80, 255), (140, 20, 10, 255), 3)

    elif style == "shock":
        # Bold comic "!" and "?" popping in upper corners
        fq = ImageFont.truetype(str(FONT_PATH), 72)
        try:
            fq.set_variation_by_axes([900])
        except Exception:
            pass
        dy1 = -6 if frame_idx % 2 == 0 else 4
        dy2 = 4 if frame_idx % 2 == 0 else -6
        d.text((46, 36 + dy1), "!", font=fq, fill="#FF4B3E", stroke_width=10, stroke_fill="#FFFFFF")
        d.text((46, 36 + dy1), "!", font=fq, fill="#FF4B3E", stroke_width=5, stroke_fill="#471900")
        d.text((w - 102, 34 + dy2), "?", font=fq, fill="#FFE03B", stroke_width=10, stroke_fill="#FFFFFF")
        d.text((w - 102, 34 + dy2), "?", font=fq, fill="#FFE03B", stroke_width=5, stroke_fill="#471900")

    elif style == "sleep":
        for idx, (zx, zy, sz) in enumerate([(w - 100, 108, 30), (w - 72, 70, 38), (w - 44, 32, 46)]):
            dy = -((frame_idx * 6 + idx * 9) % 22)
            f_cur = ImageFont.truetype(str(FONT_PATH), sz)
            try:
                f_cur.set_variation_by_axes([900])
            except Exception:
                pass
            d.text((zx, zy + dy), "Z", font=f_cur, fill=(185, 215, 255, 255), stroke_width=6, stroke_fill=(28, 36, 82, 255))

    elif style == "plead":
        for idx, (hx, hy, hr) in enumerate([(72, 84, 20), (w - 74, 80, 22), (62, 195, 14), (w - 64, 195, 15)]):
            dy = math.sin(phase + idx * 1.2) * 8
            draw_heart(d, hx, hy + dy, hr)

    return ov


def render_text_layer(text: str, fill_hex: str, outline_hex: str, canvas_w: int, canvas_h: int, frame_idx: int) -> Image.Image:
    """Render crisp, high-contrast Traditional Chinese sticker typography at bottom of 2x canvas."""
    layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Special formatting for 22 sevens so every single '7' is huge, crisp, and legible
    if text == "7" * 22:
        lines = ["7" * 11, "7" * 11]
        font_size = 56
        line_gap = 2
    else:
        lines = [text]
        n = len(text)
        if n <= 1:
            font_size = 112
        elif n <= 2:
            font_size = 96
        elif n <= 3:
            font_size = 82
        elif n <= 4:
            font_size = 72
        else:
            font_size = 64
        line_gap = 0

    font = ImageFont.truetype(str(FONT_PATH), font_size)
    try:
        font.set_variation_by_axes([900])
    except Exception:
        pass

    # Compute total text block height and shrink font if width exceeds 90% of canvas
    while True:
        bboxes = [d.textbbox((0, 0), ln, font=font, stroke_width=10) for ln in lines]
        max_w = max(b[2] - b[0] for b in bboxes)
        if max_w <= canvas_w * 0.90 or font_size <= 28:
            break
        font_size -= 4
        font = ImageFont.truetype(str(FONT_PATH), font_size)
        try:
            font.set_variation_by_axes([900])
        except Exception:
            pass

    heights = [b[3] - b[1] for b in bboxes]
    total_h = sum(heights) + line_gap * (len(lines) - 1)
    # Position cleanly near bottom with ~16px (8px at 1x) margin
    y_cursor = canvas_h - total_h - 18

    # Gentle lively vertical pop (only 2px at 2x = 1px at 1x) so text stays rock-steady and readable
    y_cursor += 0 if frame_idx % 2 == 0 else -2

    for ln, bbox, lh in zip(lines, bboxes, heights):
        lw = bbox[2] - bbox[0]
        x = (canvas_w - lw) / 2.0 - bbox[0]
        y = y_cursor - bbox[1]
        # Outer white sticker halo -> dark drop shadow -> dark outline -> vibrant fill
        d.text((x, y + 4), ln, font=font, fill=outline_hex, stroke_width=16, stroke_fill="#FFFFFF")
        d.text((x, y), ln, font=font, fill=outline_hex, stroke_width=16, stroke_fill="#FFFFFF")
        d.text((x, y + 3), ln, font=font, fill=outline_hex, stroke_width=9, stroke_fill=outline_hex)
        d.text((x, y), ln, font=font, fill=fill_hex, stroke_width=8, stroke_fill=outline_hex)
        y_cursor += lh + line_gap

    return layer


if __name__=='__main__':
    import runpy
    runpy.run_path(str(BASE/'make.py'),run_name='__main__')
