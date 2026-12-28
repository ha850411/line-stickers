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
    (10, "帥帥帥", ["#FFD86B"], "#2C1800", "cool",    [160, 130, 140, 150, 170, 130, 120], 3),
    (11, "蛤？", ["#8CE6FF"], "#0E3459", "huh",     [190, 160, 180, 170, 150, 150], 3),
    (12, "先不要", ["#FF7A8A"], "#4D0B18", "nope",    [180, 150, 180, 170, 170, 150], 3),
    (13, "太神啦", ["#A8FF60"], "#154000", "praise",  [180, 150, 180, 170, 170, 150], 3),
    (14, "拜託啦", ["#FF9EC4"], "#521030", "plead",   [190, 160, 170, 180, 150, 150], 3),
    (15, "好喔", ["#D0B8FF"], "#2B1854", "meh",     [200, 160, 180, 160, 150, 150], 3),
    (16, "出發！", ["#66F5D4"], "#0A3D36", "go",      [180, 150, 180, 170, 170, 150], 3),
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


def build_sticker(spec):
    sid, text, fill_colors, outline_hex, style, durations, loop_count = spec
    sheet_path = SHEETS_DIR / f"sheet_{sid:02d}.png"
    if not sheet_path.exists():
        # Check jpg fallback
        jpg_path = SHEETS_DIR / f"sheet_{sid:02d}.jpg"
        if jpg_path.exists():
            sheet_path = jpg_path
        else:
            print(f"[SKIP] Missing sheet for #{sid:02d}")
            return False

    sheet = Image.open(sheet_path).convert("RGBA")
    raw_cells = split_2x3(sheet)

    # Key out green background for all 6 frames
    cutouts = [chromakey_remove(c) for c in raw_cells]

    if sid==10:
        cutouts=cutouts[:3]
        for left,right in [(0,156),(156,301),(301,447),(447,600)]:
            cell=Image.new("RGB",(512,512),"lime")
            part=sheet.crop((round(left*2.56),512,round(right*2.56),1024))
            cell.paste(part,((512-part.width)//2,0))
            cutouts.append(chromakey_remove(cell))
    # Compute UNION bounding box across all 6 frames so framing is 100% stable (zero jitter/jumping!)
    union_bbox = None
    for c in cutouts:
        bb = c.getbbox()
        if bb is None:
            continue
        if union_bbox is None:
            union_bbox = bb
        else:
            union_bbox = (
                min(union_bbox[0], bb[0]),
                min(union_bbox[1], bb[1]),
                max(union_bbox[2], bb[2]),
                max(union_bbox[3], bb[3]),
            )

    if union_bbox is None:
        raise RuntimeError(f"Empty cutouts for sticker {sid:02d}")

    ux0, uy0, ux1, uy1 = union_bbox
    uw, uh = ux1 - ux0, uy1 - uy0

    # Work at 2x resolution (640 x 540) then downsample with LANCZOS to 320 x 270
    W2, H2 = 640, 540
    # Leave room for white border (~12px) and bottom text (~105px)
    avail_w = W2 - 44
    avail_h = H2 - 36
    scale = min(avail_w / uw, avail_h / uh)
    tw, th = int(round(uw * scale)), int(round(uh * scale))

    frame_dir = FRAMES_DIR / f"{sid:02d}"
    frame_dir.mkdir(parents=True, exist_ok=True)
    final_frames = []

    for idx, c in enumerate(cutouts):
        cropped = c.crop(union_bbox)
        resized = cropped.resize((tw, th), Image.Resampling.LANCZOS)

        # 1. Animated thematic background behind character
        bg_layer = draw_bg_effects(W2, H2, style, idx)

        # 2. Character cutout with crisp white sticker border
        char_layer = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        px = (W2 - tw) // 2
        # Anchor slightly higher so bottom text overlaps lower hoodie cleanly without blocking face/hands
        py = max(14, (H2 - th) // 2 - 14)
        char_layer.alpha_composite(resized, (px, py))
        char_layer = add_white_sticker_border(char_layer, radius=5)

        canvas = Image.alpha_composite(bg_layer, char_layer)

        # 3. Animated corner foreground accents (never covering face)
        fg_layer = draw_fg_effects(W2, H2, style, idx)
        canvas = Image.alpha_composite(canvas, fg_layer)

        # 4. Crisp Traditional Chinese text at bottom
        txt_layer = render_text_layer(text, fill_colors[0], outline_hex, W2, H2, idx)
        canvas = Image.alpha_composite(canvas, txt_layer)

        # Downsample cleanly to 320 x 270
        frame_1x = canvas.resize((320, 270), Image.Resampling.LANCZOS)
        frame_1x.save(frame_dir / f"{idx + 1:03d}.png", "PNG")
        final_frames.append(frame_1x)

    # Save APNG (export/01.png .. export/16.png)
    out_path = EXPORT_DIR / f"{sid:02d}.png"
    final_frames[0].save(
        out_path,
        save_all=True,
        append_images=final_frames[1:],
        duration=durations,
        loop=loop_count,
        default_image=False,  # First frame IS part of animation and acts as static preview
        disposal=1,           # Clear previous frame before drawing next (prevents ghosting)
        optimize=True,
    )

    # Verify size < 1MB; if > 950KB, quantize gently to 256-color RGBA palette per frame? No, keep RGB(A) < 1MB.
    size_kb = out_path.stat().st_size / 1024.0
    if size_kb > 980.0:
        # Quantize colors slightly while preserving full RGBA transparency
        q_frames = [f.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).convert("RGBA") for f in final_frames]
        q_frames[0].save(
            out_path,
            save_all=True,
            append_images=q_frames[1:],
            duration=durations,
            loop=loop_count,
            default_image=False,
            disposal=1,
            optimize=True,
        )
        size_kb = out_path.stat().st_size / 1024.0

    print(f"[OK] {sid:02d}.png ({text}) -> {size_kb:.1f} KB")
    return True


def build_main_and_tab():
    """Build main.png (240x240 APNG from #02 '欸 漂亮') and tab.png (96x74 static PNG head portrait)."""
    # main.png from sticker #02 frames (most recognizable expressive thumbs-up wink!)
    src_dir = FRAMES_DIR / "02"
    frames_240 = []
    main_dir = FRAMES_DIR / "main"
    main_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, 7):
        f = Image.open(src_dir / f"{i:03d}.png").convert("RGBA")
        # Fit 320x270 cleanly into 240x240 centered with transparent padding
        scale = min(232 / f.width, 232 / f.height)
        nw, nh = int(round(f.width * scale)), int(round(f.height * scale))
        rf = f.resize((nw, nh), Image.Resampling.LANCZOS)
        c240 = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        c240.alpha_composite(rf, ((240 - nw) // 2, (240 - nh) // 2))
        c240.save(main_dir / f"{i:03d}.png", "PNG")
        frames_240.append(c240)

    main_path = EXPORT_DIR / "main.png"
    frames_240[0].save(
        main_path,
        save_all=True,
        append_images=frames_240[1:],
        duration=[180, 150, 180, 170, 170, 150],
        loop=3,
        default_image=False,
        disposal=1,
        optimize=True,
    )
    print(f"[OK] main.png -> {main_path.stat().st_size / 1024.0:.1f} KB")

    # tab.png (96x74 static PNG): clean head portrait from sheet_02 frame 2 (bright smile, no text)
    sheet02 = Image.open(SHEETS_DIR / "sheet_02.png" if (SHEETS_DIR / "sheet_02.png").exists() else SHEETS_DIR / "sheet_02.jpg").convert("RGBA")
    cell = split_2x3(sheet02)[1]  # smiling frame
    cut = chromakey_remove(cell)
    bb = cut.getbbox()
    # Crop upper 62% (head & cap) for crisp recognizable tab icon
    x0, y0, x1, y1 = bb
    head_h = int((y1 - y0) * 0.62)
    head = cut.crop((x0, y0, x1, y0 + head_h))
    # Re-trim horizontal
    hbb = head.getbbox()
    head = head.crop(hbb)

    # Place slightly left-of-center so top-right corner stays clean for LINE's auto play badge
    tw2, th2 = 96 * 2, 74 * 2
    scale = min((tw2 - 28) / head.width, (th2 - 14) / head.height)
    nw, nh = int(round(head.width * scale)), int(round(head.height * scale))
    rhead = head.resize((nw, nh), Image.Resampling.LANCZOS)
    tab2 = Image.new("RGBA", (tw2, th2), (0, 0, 0, 0))
    tab2.alpha_composite(rhead, ((tw2 - nw) // 2 - 6, th2 - nh - 6))
    tab2 = add_white_sticker_border(tab2, radius=3)
    tab = tab2.resize((96, 74), Image.Resampling.LANCZOS)
    tab_path = EXPORT_DIR / "tab.png"
    tab.save(tab_path, "PNG", optimize=True)
    print(f"[OK] tab.png -> {tab_path.stat().st_size / 1024.0:.1f} KB")


def parse_apng_info(path: Path) -> dict:
    """Decode PNG/APNG binary chunks directly to verify frames, delays, loops, transparency, and motion."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "Not a valid PNG signature"
    pos = 8
    num_frames = 1
    num_plays = None
    delays = []
    has_actl = False
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        cdata = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"acTL":
            has_actl = True
            num_frames, num_plays = struct.unpack(">II", cdata)
        elif ctype == b"fcTL":
            _, fw, fh, _, _, d_num, d_den, _, _ = struct.unpack(">IIIIIHHBB", cdata)
            d_den = d_den or 100
            delays.append(round(d_num * 1000.0 / d_den))
        elif ctype == b"IEND":
            break

    im = Image.open(path)
    w, h = im.size
    mode = im.mode
    rgba = np.array(im.convert("RGBA"))
    alpha = rgba[..., 3]
    has_transparent = bool((alpha == 0).any())
    has_opaque = bool((alpha > 200).any())

    # Check actual visible motion between frames
    has_motion = False
    if has_actl and getattr(im, "n_frames", 1) > 1:
        im.seek(0)
        f0 = np.array(im.convert("RGBA"), dtype=np.int16)
        max_diff = 0.0
        for fi in range(1, im.n_frames):
            im.seek(fi)
            fi_arr = np.array(im.convert("RGBA"), dtype=np.int16)
            diff = float(np.abs(fi_arr - f0).mean())
            if diff > max_diff:
                max_diff = diff
        has_motion = max_diff > 1.0

    loop_ms = sum(delays) if delays else 0
    total_ms = loop_ms * (num_plays or 0) if has_actl else 0

    return {
        "file": path.name,
        "size_bytes": len(data),
        "size_kb": round(len(data) / 1024.0, 1),
        "width": w,
        "height": h,
        "mode": mode,
        "is_apng": has_actl,
        "frames": num_frames,
        "plays": num_plays,
        "delays_ms": delays,
        "loop_ms": loop_ms,
        "total_ms": total_ms,
        "has_transparent": has_transparent,
        "has_opaque": has_opaque,
        "has_motion": has_motion,
    }


def make_previews_and_validate():
    """Generate light/dark first-frame contact sheets, interactive HTML APNG preview, validation report, and stickers.zip."""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    names_map = {s[0]: s[1] for s in STICKERS}

    # 1. Light & Dark contact sheets (first frames)
    for theme, bg_col, txt_col in [
        ("light", (142, 179, 214, 255), (25, 35, 50, 255)),
        ("dark",  (28, 32, 42, 255),    (235, 240, 250, 255)),
    ]:
        cols, rows = 4, 5  # row 0: main + tab; rows 1-4: 01..16
        cell_w, cell_h = 340, 320
        sheet = Image.new("RGBA", (cols * cell_w + 40, rows * cell_h + 90), bg_col)
        d = ImageDraw.Draw(sheet, "RGBA")
        ft = ImageFont.truetype(str(FONT_PATH), 28)
        fs = ImageFont.truetype(str(FONT_PATH), 18)
        d.text((24, 24), f"LINE 動態貼圖首格總覽（{'淺色' if theme == 'light' else '深色'}背景）— 鴨舌帽阿弟 v2", font=ft, fill=txt_col)

        items = [("main.png", "main.png (240x240)"), ("tab.png", "tab.png (96x74)")]
        for i in range(1, 17):
            items.append((f"{i:02d}.png", f"{i:02d}.png {names_map[i][:12]}"))

        for idx, (fname, cap) in enumerate(items):
            if idx < 2:
                r, c = 0, idx
            else:
                r, c = 1 + (idx - 2) // 4, (idx - 2) % 4
            cx = 20 + c * cell_w
            cy = 76 + r * cell_h
            # Subtle tile box (pre-blended solid RGBA so convert("RGB") preserves dark theme)
            box_col = (160, 192, 222, 255) if theme == "light" else (42, 48, 62, 255)
            d.rounded_rectangle([cx + 6, cy + 6, cx + cell_w - 6, cy + cell_h - 6], radius=14, fill=box_col)
            p = EXPORT_DIR / fname
            if p.exists():
                im = Image.open(p).convert("RGBA")
                sheet.alpha_composite(im, (cx + (cell_w - im.width) // 2, cy + 12 + (270 - im.height) // 2))
            d.text((cx + 16, cy + cell_h - 32), cap, font=fs, fill=txt_col)

        sheet.convert("RGB").save(REVIEW_DIR / f"preview_{theme}.png", "PNG")

    # 2. Interactive HTML APNG playback preview
    cards_html = []
    for fname, label in [("main.png", "main.png (240×240 APNG)"), ("tab.png", "tab.png (96×74 PNG)")] + [
        (f"{s[0]:02d}.png", f"{s[0]:02d}.png — {s[1]}") for s in STICKERS
    ]:
        cards_html.append(
            f'<div class="card"><div class="stage"><img src="../export/{fname}" alt="{label}"></div>'
            f'<div class="cap">{label}</div></div>'
        )
    html = f"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<title>鴨舌帽阿弟動動貼圖 v2 預覽</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Noto Sans TC", sans-serif; margin: 24px; background: #8eb3d6; color: #1a2433; transition: background .2s; }}
  body.dark {{ background: #1c202a; color: #eef2fa; }}
  .bar {{ display: flex; gap: 12px; align-items: center; margin-bottom: 18px; }}
  button {{ padding: 8px 14px; border-radius: 8px; border: 0; font-weight: 700; cursor: pointer; background: #222; color: #fff; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 16px; }}
  .card {{ background: rgba(255,255,255,.16); border-radius: 14px; padding: 12px; text-align: center; }}
  .stage {{ height: 276px; display: flex; align-items: center; justify-content: center; }}
  .cap {{ margin-top: 8px; font-size: 14px; font-weight: 600; word-break: break-all; }}
</style>
</head>
<body>
<div class="bar">
  <h2>鴨舌帽阿弟動動貼圖 v2（實際 APNG 播放預覽）</h2>
  <button onclick="document.body.classList.toggle('dark')">切換淺色 / 深色背景</button>
  <button onclick="document.querySelectorAll('img').forEach(i => i.src = i.src.split('?')[0] + '?t=' + Date.now())">重新播放全部</button>
</div>
<div class="grid">{''.join(cards_html)}</div>
</body>
</html>"""
    (REVIEW_DIR / "preview.html").write_text(html, encoding="utf-8")

    # 3. Validate every file strictly against LINE official animated sticker rules
    all_files = ["main.png", "tab.png"] + [f"{i:02d}.png" for i in range(1, 17)]
    lines = ["LINE 動態貼圖驗收報告（cap-bro-humor-animated-v2-full）", "=" * 64]
    failures = []
    for fname in all_files:
        p = EXPORT_DIR / fname
        if not p.exists():
            failures.append(f"{fname}: MISSING")
            lines.append(f"[FAIL] {fname}: MISSING")
            continue
        info = parse_apng_info(p)
        errs = []
        if info["size_bytes"] >= 1024 * 1024:
            errs.append(f"size {info['size_kb']}KB >= 1MB")
        if not info["has_transparent"]:
            errs.append("no transparent pixels")
        if not info["has_opaque"]:
            errs.append("empty content")

        if fname == "main.png":
            if (info["width"], info["height"]) != (240, 240):
                errs.append(f"dim {info['width']}x{info['height']} != 240x240")
            if not info["is_apng"]:
                errs.append("not APNG")
        elif fname == "tab.png":
            if (info["width"], info["height"]) != (96, 74):
                errs.append(f"dim {info['width']}x{info['height']} != 96x74")
            if info["is_apng"] or info["frames"] != 1:
                errs.append("tab must be static 1-frame PNG")
        else:
            if info["width"] > 320 or info["height"] > 270 or max(info["width"], info["height"]) < 270:
                errs.append(f"dim {info['width']}x{info['height']} out of spec")
            if not info["is_apng"]:
                errs.append("not APNG")

        if fname != "tab.png":
            if not (5 <= info["frames"] <= 20):
                errs.append(f"frames {info['frames']} not in 5..20")
            if info["loop_ms"] not in (1000, 2000, 3000, 4000):
                errs.append(f"loop_ms {info['loop_ms']} not in 1/2/3/4s")
            if not (1 <= (info["plays"] or 0) <= 4):
                errs.append(f"plays {info['plays']} not in 1..4")
            if info["total_ms"] > 4000:
                errs.append(f"total_ms {info['total_ms']} > 4000")
            if not info["has_motion"]:
                errs.append("no visible motion between frames")

        status = "PASS" if not errs else "FAIL"
        if errs:
            failures.append(f"{fname}: {', '.join(errs)}")
        lines.append(
            f"[{status}] {fname:8s} | {info['width']}x{info['height']} | {info['size_kb']:6.1f}KB | "
            f"APNG={str(info['is_apng']):5s} | frames={info['frames']:2d} | plays={str(info['plays']):4s} | "
            f"loop={info['loop_ms']}ms | total={info['total_ms']}ms | motion={info['has_motion']}"
            + (f" | ERRORS: {'; '.join(errs)}" if errs else "")
        )

    # 4. Pack stickers.zip ONLY when all 18 files (main, tab, 01..16) are present and valid
    zip_path = BASE / "stickers.zip"
    if zip_path.exists():
        zip_path.unlink()
    lines.append("=" * 64)
    if not failures:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for fname in all_files:
                zf.write(EXPORT_DIR / fname, arcname=fname)
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            znames = zf.namelist()
        zip_mb = zip_path.stat().st_size / (1024 * 1024)
        lines.append(f"ZIP: {zip_path.name} | {zip_mb:.2f} MB (< 60 MB) | files={len(znames)} | bad_crc={bad}")
        lines.append(f"ZIP list: {', '.join(znames)}")
        if bad is not None or len(znames) != 18 or zip_mb >= 60.0:
            failures.append(f"ZIP check failed: bad={bad}, count={len(znames)}, mb={zip_mb:.2f}")
    else:
        lines.append("ZIP: 尚未打包（需補齊 07.png～16.png 後再自動打包完整 18 檔 stickers.zip）")
    lines.append(f"SUMMARY: {'ALL PASS (18/18)' if not failures else f'PARTIAL ({18 - len(failures)}/18 PASS, {len(failures)} PENDING/FAILED)'}")

    report_txt = "\n".join(lines) + "\n"
    (REVIEW_DIR / "validation_report.txt").write_text(report_txt, encoding="utf-8")
    print(report_txt)


if __name__ == "__main__":
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    only = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else None
    for spec in STICKERS:
        if only and spec[0] not in only:
            continue
        build_sticker(spec)
    if not only:
        build_main_and_tab()
        make_previews_and_validate()
