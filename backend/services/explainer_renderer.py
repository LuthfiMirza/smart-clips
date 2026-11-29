"""Dark-Studio @hasyaapp-Style Motion-Graphics + Indonesian TTS Explainer Renderer.
Produces broadcast-ready 1080x1920 9:16 vertical MP4 videos locally using:
  - Pillow (High-craft dark studio infographics, Figma blue-box kinetic typography,
    callout lines, 400-unit matrix, charging curve, & affiliate product showcase cards)
  - edge-tts (Natural Indonesian Neural Voiceover: id-ID-ArdiNeural / id-ID-GadisNeural)
  - FFmpeg (Smooth Ken Burns micro-motion + scene concat + clean 44.1kHz AAC audio)
"""
import asyncio
import json
import math
import subprocess
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from backend.config import STORIES_DIR
from backend.database import (
    get_affiliate_product,
    get_all_settings,
    get_brand_profile,
    get_explainer_story,
    update_explainer_story,
)

W, H = 1080, 1920


def _hex_to_rgb(hex_color: str, fallback: Tuple[int, int, int] = (56, 189, 248)) -> Tuple[int, int, int]:
    try:
        h = hex_color.strip().lstrip("#")
        if len(h) == 6:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except Exception:
        pass
    return fallback


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial Bold.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _create_studio_backdrop(bg_hex: str, accent_rgb: Tuple[int, int, int]) -> Image.Image:
    """Create a deep matte dark-studio 1080x1920 canvas with subtle radial glow & micro dot-grid."""
    bg_rgb = _hex_to_rgb(bg_hex, (11, 14, 20))
    # Darken very slightly so white typography always pops with Apple Keynote contrast
    base_rgb = (max(8, min(20, bg_rgb[0])), max(10, min(24, bg_rgb[1])), max(15, min(32, bg_rgb[2])))
    img = Image.new("RGBA", (W, H), (*base_rgb, 255))

    # Subtle radial studio spotlight behind center stage
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    cx, cy = W // 2, 980
    for r, a in [(520, 18), (380, 26), (240, 32)]:
        gdraw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*accent_rgb, a))
    glow = glow.filter(ImageFilter.GaussianBlur(95))
    img = Image.alpha_composite(img, glow)

    # Subtle technical dot grid
    dot_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dot_layer)
    for x in range(48, W, 54):
        for y in range(140, H - 160, 54):
            ddraw.ellipse((x - 1, y - 1, x + 1, y + 1), fill=(255, 255, 255, 16))
    img = Image.alpha_composite(img, dot_layer)
    return img


def _draw_rounded_card(
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    radius: int = 28,
    fill: Tuple[int, int, int, int] = (20, 25, 36, 235),
    outline: Tuple[int, int, int, int] = (255, 255, 255, 28),
    width: int = 2,
):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _draw_hasya_kinetic_headline(
    img: Image.Image,
    narration: str,
    highlight_word: str,
    y_start: int = 240,
) -> int:
    """
    Draw crisp centered typography with the signature @hasyaapp Figma/Canva
    BLUE SELECTION BOX (with 4 white corner handles) around the highlight_word!
    """
    draw = ImageDraw.Draw(img)
    font_bold = _load_font(54, bold=True)
    font_reg = _load_font(52, bold=False)

    # Keep headline punchy (max ~15 words cleanly wrapped across 3-4 lines)
    words = narration.strip().split()
    if len(words) > 16:
        words = words[:16]
        if not words[-1].endswith((".", "!", "?")):
            words[-1] += "..."

    hl_tokens = [t.lower().strip(".,!?;:\"'()") for t in (highlight_word or "").split() if t.strip()]

    # Greedy line wrapping up to max_w = 880px
    max_w = 880
    lines: List[List[str]] = []
    curr: List[str] = []
    curr_w = 0
    space_w = int(draw.textlength(" ", font=font_bold))

    for w in words:
        w_w = int(draw.textlength(w, font=font_bold))
        if curr and curr_w + space_w + w_w > max_w:
            lines.append(curr)
            curr = [w]
            curr_w = w_w
        else:
            curr_w = (curr_w + space_w + w_w) if curr else w_w
            curr.append(w)
    if curr:
        lines.append(curr)

    lines = lines[:4]
    line_h = 74
    y = y_start

    for line in lines:
        widths = [int(draw.textlength(w, font=font_bold)) for w in line]
        total_w = sum(widths) + space_w * max(0, len(line) - 1)
        x = (W - total_w) // 2

        for idx, w in enumerate(line):
            w_clean = w.lower().strip(".,!?;:\"'()")
            is_hl = bool(hl_tokens) and any(ht and (ht in w_clean or w_clean in ht) and len(w_clean) >= 3 for ht in hl_tokens)
            ww = widths[idx]

            if is_hl:
                # Iconic @hasyaapp Figma Blue Selection Box + 4 White Corner Handles!
                x += 8
                pad_x, pad_y = 12, 8
                bx0, by0, bx1, by1 = x - pad_x, y - pad_y, x + ww + pad_x, y + 60 + pad_y
                draw.rectangle((bx0, by0, bx1, by1), fill=(37, 99, 235, 78), outline=(59, 130, 246, 255), width=4)
                hs = 7  # Handle half-size
                for hx, hy in [(bx0, by0), (bx1, by0), (bx0, by1), (bx1, by1)]:
                    draw.rectangle((hx - hs, hy - hs, hx + hs, hy + hs), fill=(255, 255, 255, 255), outline=(37, 99, 235, 255), width=3)
                draw.text((x, y), w, font=font_bold, fill=(255, 255, 255, 255))
                x += 8
            else:
                draw.text((x, y), w, font=font_reg, fill=(215, 224, 238, 255))

            x += ww + space_w
        y += line_h

    return y


def _draw_callout_badge(draw: ImageDraw.ImageDraw, text: str, sub: str, accent_rgb: Tuple[int, int, int], y: int = 128):
    font_b = _load_font(26, bold=True)
    font_s = _load_font(22, bold=False)
    tw = int(draw.textlength(text.upper(), font=font_b))
    pw = tw + 56
    px0 = (W - pw) // 2
    _draw_rounded_card(
        draw,
        (px0, y, px0 + pw, y + 52),
        radius=26,
        fill=(*accent_rgb, 36),
        outline=(*accent_rgb, 170),
        width=2,
    )
    draw.text((px0 + 28, y + 11), text.upper(), font=font_b, fill=(255, 255, 255, 255))
    if sub:
        sw = int(draw.textlength(sub, font=font_s))
        draw.text(((W - sw) // 2, y + 62), sub, font=font_s, fill=(148, 163, 184, 255))


def _draw_visual_stage(
    img: Image.Image,
    scene: Dict[str, Any],
    accent_rgb: Tuple[int, int, int],
    brand: Dict[str, Any],
    product: Optional[Dict[str, Any]],
):
    """Draw custom high-craft dark-studio vector/3D-shaded infographics for each visual_motif."""
    draw = ImageDraw.Draw(img)
    motif = (scene.get("visual_motif") or "circuit_danger").lower()
    stat_val = str(scene.get("stat_value") or "").strip()
    stat_lbl = str(scene.get("stat_label") or "").strip()
    bullets = scene.get("bullet_points") or []
    cx = W // 2

    # --- 1. CIRCUIT DANGER (Translucent Charger PCB + 1mm Gap Callout) ---
    if motif == "circuit_danger":
        # Outer translucent charger shell
        _draw_rounded_card(draw, (170, 620, 910, 1280), radius=42, fill=(24, 30, 44, 225), outline=(148, 163, 184, 70), width=3)
        # Green PCB inside
        _draw_rounded_card(draw, (240, 700, 840, 1180), radius=24, fill=(18, 82, 46, 255), outline=(74, 222, 128, 130), width=3)
        # High-voltage side (left, glowing amber/red) vs Low-voltage side (right, cool cyan)
        _draw_rounded_card(draw, (275, 745, 520, 1135), radius=16, fill=(120, 34, 24, 150), outline=(249, 115, 22, 220), width=3)
        _draw_rounded_card(draw, (555, 745, 805, 1135), radius=16, fill=(14, 65, 92, 140), outline=(56, 189, 248, 200), width=3)
        # Electronic components (capacitors / IC / gold pads)
        draw.ellipse((310, 790, 410, 890), fill=(30, 41, 59, 255), outline=(251, 191, 36, 220), width=4)
        draw.rectangle((320, 930, 470, 1070), fill=(15, 23, 42, 255), outline=(249, 115, 22, 210), width=3)
        draw.rectangle((610, 810, 750, 950), fill=(15, 23, 42, 255), outline=(56, 189, 248, 220), width=3)
        for py in range(830, 940, 24):
            draw.rectangle((592, py, 610, py + 10), fill=(250, 204, 21, 255))
            draw.rectangle((750, py, 768, py + 10), fill=(250, 204, 21, 255))
        # Glowing danger gap indicator line between 520 and 555
        draw.line((537, 730, 537, 1150), fill=(239, 68, 68, 255), width=6)
        draw.line((520, 940, 555, 940), fill=(255, 255, 255, 255), width=4)
        # Callout line & label
        f_sm = _load_font(28, bold=True)
        draw.text((305, 1085), "300V+ AC", font=f_sm, fill=(253, 186, 116, 255))
        draw.text((615, 1085), "5V HP", font=f_sm, fill=(125, 211, 252, 255))
        f_pill = _load_font(26, bold=True)
        ptxt = "CELAH 1 mm"
        pw_red = int(draw.textlength(ptxt, font=f_pill)) + 48
        _draw_rounded_card(draw, (cx - pw_red // 2, 635, cx + pw_red // 2, 692), radius=16, fill=(220, 38, 38, 240), outline=(254, 202, 202, 255), width=2)
        draw.text((cx - (pw_red - 48) // 2, 648), ptxt, font=f_pill, fill=(255, 255, 255, 255))

    # --- 2. VOLTAGE FLOW (220V -> 311V -> 5V Studio Diagram) ---
    elif motif == "voltage_flow":
        nodes = [
            ("220 V", "Listrik Rumah AC", (148, 163, 184)),
            ("311 V", "Di Dalam Charger!", (249, 115, 22)),
            ("5 V", "Aman Buat HP", (52, 211, 153)),
        ]
        y_top = 640
        for idx, (val, lbl, col) in enumerate(nodes):
            ny = y_top + idx * 215
            _draw_rounded_card(draw, (170, ny, 910, ny + 160), radius=30, fill=(22, 28, 42, 235), outline=(*col, 210), width=3)
            draw.ellipse((215, ny + 48, 275, ny + 108), fill=(*col, 55), outline=(*col, 255), width=3)
            draw.text((235, ny + 62), str(idx + 1), font=_load_font(30, bold=True), fill=(255, 255, 255, 255))
            draw.text((315, ny + 32), val, font=_load_font(56, bold=True), fill=(*col, 255))
            draw.text((315, ny + 102), lbl, font=_load_font(28, bold=False), fill=(203, 213, 225, 255))
            if idx < 2:
                draw.line((cx, ny + 162, cx, ny + 210), fill=(*accent_rgb, 200), width=5)
                draw.polygon([(cx - 12, ny + 196), (cx + 12, ny + 196), (cx, ny + 214)], fill=(*accent_rgb, 240))

    # --- 3. GAP COMPARE (Side-by-Side Macro Comparison Cards) ---
    elif motif == "gap_compare":
        left_txt = (scene.get("compare_left") or "Produk Palsu\nCelah ± 1 mm\nRawan Setrum").split("\n")
        right_txt = (scene.get("compare_right") or "Standar Resmi\nCelah 4 - 6 mm\nIsolasi Aman").split("\n")
        # Left RED card
        _draw_rounded_card(draw, (90, 650, 520, 1240), radius=32, fill=(42, 16, 22, 235), outline=(239, 68, 68, 220), width=3)
        draw.rectangle((140, 650, 470, 660), fill=(239, 68, 68, 255))
        draw.text((135, 705), left_txt[0][:18], font=_load_font(36, bold=True), fill=(254, 202, 202, 255))
        draw.text((135, 815), "1 mm", font=_load_font(86, bold=True), fill=(239, 68, 68, 255))
        # Narrow gap visual bar
        draw.rectangle((135, 950, 210, 990), fill=(239, 68, 68, 255))
        draw.rectangle((222, 950, 465, 990), fill=(51, 65, 85, 255))
        for i, ln in enumerate(left_txt[1:3]):
            sy = 1040 + i * 48
            draw.ellipse((135, sy + 9, 151, sy + 25), fill=(239, 68, 68, 255))
            draw.text((164, sy), ln[:22], font=_load_font(27, bold=False), fill=(248, 180, 180, 255))

        # Right EMERALD card
        _draw_rounded_card(draw, (560, 650, 990, 1240), radius=32, fill=(13, 38, 34, 235), outline=(52, 211, 153, 220), width=3)
        draw.rectangle((610, 650, 940, 660), fill=(52, 211, 153, 255))
        draw.text((605, 705), right_txt[0][:18], font=_load_font(36, bold=True), fill=(167, 243, 208, 255))
        draw.text((605, 815), "6 mm", font=_load_font(86, bold=True), fill=(52, 211, 153, 255))
        # Wide safe gap visual bar
        draw.rectangle((605, 950, 880, 990), fill=(52, 211, 153, 255))
        draw.rectangle((892, 950, 945, 990), fill=(51, 65, 85, 255))
        for i, ln in enumerate(right_txt[1:3]):
            sy = 1040 + i * 48
            draw.ellipse((605, sy + 9, 621, sy + 25), fill=(52, 211, 153, 255))
            draw.text((634, sy), ln[:22], font=_load_font(27, bold=False), fill=(167, 243, 208, 255))

    # --- 4. GRID 400 (Iconic @hasyaapp 400-Charger Matrix: Only 3 Passed!) ---
    elif motif == "grid_400":
        _draw_rounded_card(draw, (110, 620, 970, 1300), radius=36, fill=(16, 20, 30, 235), outline=(255, 255, 255, 35), width=2)
        cols, rows = 20, 20
        cell = 24
        gap = 4
        grid_w = cols * cell + (cols - 1) * gap
        gx0 = (W - grid_w) // 2
        gy0 = 656
        # 3 green passed, 12 crimson fatal shock, 385 failed dark gray
        passed_set = {64, 152, 287}
        fatal_set = {22, 48, 88, 115, 141, 189, 212, 245, 271, 310, 344, 378}
        for r in range(rows):
            for c in range(cols):
                idx = r * cols + c
                x0 = gx0 + c * (cell + gap)
                y0 = gy0 + r * (cell + gap)
                if idx in passed_set:
                    fill = (52, 211, 153, 255)
                    out = (209, 250, 229, 255)
                elif idx in fatal_set:
                    fill = (220, 38, 38, 255)
                    out = (254, 202, 202, 255)
                else:
                    fill = (38, 46, 64, 220)
                    out = (60, 72, 96, 120)
                draw.rounded_rectangle((x0, y0, x0 + cell - 2, y0 + cell - 2), radius=5, fill=fill, outline=out, width=1)
        # Legend strip cleanly underneath grid (grid ends at y=1212, legend at y=1242!)
        f_leg = _load_font(24, bold=True)
        draw.ellipse((180, 1244, 202, 1266), fill=(52, 211, 153, 255))
        draw.text((214, 1240), "3 Lolos", font=f_leg, fill=(167, 243, 208, 255))
        draw.ellipse((420, 1244, 442, 1266), fill=(220, 38, 38, 255))
        draw.text((454, 1240), "12 Setrum Fatal", font=f_leg, fill=(254, 202, 202, 255))
        draw.ellipse((715, 1244, 737, 1266), fill=(71, 85, 105, 255))
        draw.text((749, 1240), "385 Gagal", font=f_leg, fill=(148, 163, 184, 255))

    # --- 5. CHARGING CURVE (Apple Power Delivery Smooth Graph) ---
    elif motif == "charging_curve":
        _draw_rounded_card(draw, (110, 640, 970, 1280), radius=36, fill=(18, 24, 36, 235), outline=(*accent_rgb, 90), width=2)
        ax0, ay0, ax1, ay1 = 210, 740, 900, 1150
        # Gridlines
        for pct, py in [("100%", 760), ("80%", 840), ("50%", 960), ("0%", 1150)]:
            draw.line((ax0, py, ax1, py), fill=(255, 255, 255, 25), width=2)
            draw.text((130, py - 14), pct, font=_load_font(24, bold=True), fill=(148, 163, 184, 255))
        # Fast charge segment (0% -> 50% -> 80%) in bright electric cyan
        fast_pts = [(210, 1150), (310, 1050), (430, 960), (570, 840)]
        slow_pts = [(570, 840), (720, 792), (880, 762)]
        draw.line(fast_pts, fill=(56, 189, 248, 255), width=10)
        draw.line(slow_pts, fill=(251, 191, 36, 255), width=10)
        # Milestone dots
        for px, py, col, tag in [
            (430, 960, (56, 189, 248), "50% · 30 Menit"),
            (570, 840, (251, 191, 36), "80% · Melambat Aman"),
        ]:
            draw.ellipse((px - 14, py - 14, px + 14, py + 14), fill=(*col, 255), outline=(255, 255, 255, 255), width=4)
            draw.text((px + 22, py - 16), tag, font=_load_font(26, bold=True), fill=(255, 255, 255, 255))
        draw.text((220, 1185), "0 mnt", font=_load_font(24, bold=False), fill=(148, 163, 184, 255))
        draw.text((405, 1185), "30 mnt", font=_load_font(24, bold=True), fill=(56, 189, 248, 255))
        draw.text((795, 1185), "Penuh", font=_load_font(24, bold=False), fill=(251, 191, 36, 255))

    # --- 6. CHIP SHIELD (Protection IC + 3 Spec Pills) ---
    elif motif == "chip_shield":
        _draw_rounded_card(draw, (140, 640, 940, 1290), radius=36, fill=(18, 25, 38, 235), outline=(*accent_rgb, 110), width=2)
        # Central glowing chip
        _draw_rounded_card(draw, (420, 700, 660, 910), radius=26, fill=(15, 23, 42, 255), outline=(*accent_rgb, 240), width=4)
        draw.text((472, 775), "IC PRO", font=_load_font(42, bold=True), fill=(255, 255, 255, 255))
        for pin_x in range(445, 645, 36):
            draw.rectangle((pin_x, 678, pin_x + 14, 700), fill=(250, 204, 21, 255))
            draw.rectangle((pin_x, 910, pin_x + 14, 932), fill=(250, 204, 21, 255))
        spec_list = bullets[:3] or ["Proteksi Korsleting", "Proteksi Tegangan Lebih", "Sensor Anti Panas"]
        for i, sp in enumerate(spec_list):
            py = 965 + i * 95
            _draw_rounded_card(draw, (190, py, 890, py + 74), radius=20, fill=(30, 41, 59, 235), outline=(52, 211, 153, 140), width=2)
            draw.ellipse((218, py + 28, 236, py + 46), fill=(52, 211, 153, 255))
            draw.text((254, py + 21), sp[:46], font=_load_font(26, bold=True), fill=(226, 232, 240, 255))

    # --- 7. PRODUCT SHOWCASE CARD (Soft Affiliate Pedestal + Real Photo or Studio Mockup!) ---
    elif motif == "product_card":
        _draw_rounded_card(draw, (110, 610, 970, 1420), radius=40, fill=(18, 24, 36, 245), outline=(*accent_rgb, 180), width=3)
        p_img_path = Path((product or {}).get("image_path") or "")
        # Product visual pedestal area (y: 650..1010)
        _draw_rounded_card(draw, (170, 655, 910, 1005), radius=28, fill=(28, 36, 52, 240), outline=(255, 255, 255, 35), width=2)
        if p_img_path.exists() and p_img_path.is_file():
            try:
                p_im = Image.open(p_img_path).convert("RGBA")
                p_im.thumbnail((640, 310), Image.Resampling.LANCZOS)
                px = (W - p_im.width) // 2
                py = 655 + (350 - p_im.height) // 2
                img.alpha_composite(p_im, (px, py))
            except Exception:
                pass
        else:
            # Sleek studio 3D-shaded Charger + MFi Cable mockup
            _draw_rounded_card(draw, (280, 725, 490, 935), radius=34, fill=(241, 245, 249, 255), outline=(203, 213, 225, 255), width=3)
            draw.text((318, 808), ((product or {}).get("name") or "UGREEN").split()[0][:8].upper(), font=_load_font(30, bold=True), fill=(30, 41, 59, 255))
            # USB-C port slot
            draw.rounded_rectangle((365, 892, 405, 906), radius=6, fill=(51, 65, 85, 255))
            # Cable coil + MFi tag on right
            draw.ellipse((555, 735, 825, 930), outline=(241, 245, 249, 255), width=16)
            _draw_rounded_card(draw, (600, 795, 785, 865), radius=14, fill=(15, 23, 42, 240), outline=(*accent_rgb, 230), width=2)
            draw.text((628, 814), "MFi · 20W", font=_load_font(26, bold=True), fill=(255, 255, 255, 255))

        # Price + Name + 3 Bullet Specs
        p_name = (product or {}).get("name") or stat_lbl or "Produk Rekomendasi Aman"
        p_price = (product or {}).get("price_text") or stat_val or ""
        draw.text((170, 1030), p_name[:38], font=_load_font(38, bold=True), fill=(255, 255, 255, 255))
        if p_price:
            draw.text((170, 1084), p_price, font=_load_font(56, bold=True), fill=(*accent_rgb, 255))
        spec_list = bullets[:3] or ["Chip proteksi korsleting & panas", "Sertifikasi resmi & aman harian", "Tersedia di Keranjang Kuning"]
        for i, sp in enumerate(spec_list):
            sy = 1166 + i * 54
            draw.ellipse((175, sy + 8, 191, sy + 24), fill=(52, 211, 153, 255))
            draw.text((206, sy + 1), sp[:56], font=_load_font(24, bold=False), fill=(203, 213, 225, 255))

        # Subtle Yellow Basket / Link Bio pill
        _draw_rounded_card(draw, (240, 1345, 840, 1402), radius=28, fill=(250, 204, 21, 245), outline=(254, 240, 138, 255), width=2)
        cta_txt = "CEK KERANJANG KUNING / LINK BIO"
        cw = int(draw.textlength(cta_txt, font=_load_font(26, bold=True)))
        draw.text(((W - cw) // 2, 1359), cta_txt, font=_load_font(26, bold=True), fill=(15, 23, 42, 255))
        return  # Skip duplicate big stat below product card

    # --- 8. SHARE CTA (Follow + Send to Friend Closing Card) ---
    elif motif == "share_cta":
        _draw_rounded_card(draw, (170, 670, 910, 1240), radius=42, fill=(20, 26, 40, 240), outline=(*accent_rgb, 150), width=3)
        handle = brand.get("handle") or "@kasustech.id"
        hw = int(draw.textlength(handle, font=_load_font(54, bold=True)))
        draw.text(((W - hw) // 2, 760), handle, font=_load_font(54, bold=True), fill=(255, 255, 255, 255))
        sub_cta = "Edukasi Fakta & Teknologi Harian"
        sw = int(draw.textlength(sub_cta, font=_load_font(30, bold=False)))
        draw.text(((W - sw) // 2, 838), sub_cta, font=_load_font(30, bold=False), fill=(148, 163, 184, 255))
        # Follow & Share Buttons
        _draw_rounded_card(draw, (250, 935, 830, 1020), radius=42, fill=(*accent_rgb, 245), outline=(255, 255, 255, 90), width=2)
        f1 = "FOLLOW UNTUK EDUKASI LAINNYA"
        w1 = int(draw.textlength(f1, font=_load_font(28, bold=True)))
        draw.text(((W - w1) // 2, 962), f1, font=_load_font(28, bold=True), fill=(15, 23, 42, 255))
        _draw_rounded_card(draw, (250, 1055, 830, 1140), radius=42, fill=(30, 41, 59, 255), outline=(255, 255, 255, 80), width=2)
        f2 = "KIRIM KE TEMAN YANG MASIH PAKAI ABAL-ABAL"
        w2 = int(draw.textlength(f2, font=_load_font(24, bold=True)))
        draw.text(((W - w2) // 2, 1084), f2, font=_load_font(24, bold=True), fill=(255, 255, 255, 255))
        return

    # Big Metric Stat Strip underneath non-product/non-cta stages (y = 1350..1530)
    if stat_val:
        f_big = _load_font(84, bold=True)
        vw = int(draw.textlength(stat_val, font=f_big))
        draw.text(((W - vw) // 2, 1345), stat_val, font=f_big, fill=(*accent_rgb, 255))
    if stat_lbl:
        f_lbl = _load_font(30, bold=False)
        lw = int(draw.textlength(stat_lbl[:52], font=f_lbl))
        draw.text(((W - lw) // 2, 1455), stat_lbl[:52], font=f_lbl, fill=(203, 213, 225, 255))


def render_scene_frame(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    brand: Dict[str, Any],
    product: Optional[Dict[str, Any]],
    out_png: Path,
) -> Path:
    """Render one crisp 1080x1920 Dark-Studio @hasyaapp PNG frame."""
    accent_rgb = _hex_to_rgb(brand.get("accent_color") or "#38BDF8")
    img = _create_studio_backdrop(brand.get("bg_color") or "#0B1120", accent_rgb)
    draw = ImageDraw.Draw(img)

    # 1. Top Callout Badge
    _draw_callout_badge(
        draw,
        scene.get("header_title") or f"ADEGAN {scene_idx}",
        scene.get("header_subtitle") or "",
        accent_rgb,
        y=110,
    )

    # 2. Signature @hasyaapp Blue Selection-Box Kinetic Headline
    _draw_hasya_kinetic_headline(
        img,
        narration=scene.get("narration") or "",
        highlight_word=scene.get("highlight_word") or "",
        y_start=255,
    )

    # 3. Center Dark-Studio Infographic / Product Showcase Stage
    _draw_visual_stage(img, scene, accent_rgb, brand, product)

    # 4. Bottom Segmented Story Progress Bar + Brand Handle
    bar_y = 1755
    seg_gap = 12
    total_bar_w = 820
    seg_w = (total_bar_w - seg_gap * max(0, total_scenes - 1)) // max(1, total_scenes)
    bx = (W - total_bar_w) // 2
    for i in range(1, total_scenes + 1):
        col = (*accent_rgb, 255) if i <= scene_idx else (255, 255, 255, 40)
        draw.rounded_rectangle((bx, bar_y, bx + seg_w, bar_y + 10), radius=5, fill=col)
        bx += seg_w + seg_gap

    handle = brand.get("handle") or "@kasustech.id"
    hw = int(draw.textlength(handle, font=_load_font(26, bold=True)))
    draw.text(((W - hw) // 2, bar_y + 26), handle, font=_load_font(26, bold=True), fill=(148, 163, 184, 210))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_png, format="PNG")
    return out_png


async def _synthesize_tts_async(text: str, voice: str, rate: str, out_mp3: Path):
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(out_mp3))


def synthesize_scene_voiceover(text: str, voice: str, rate: str, out_mp3: Path) -> float:
    """Synthesize Indonesian neural narration via edge-tts and return duration in seconds."""
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    try:
        asyncio.run(_synthesize_tts_async(text, voice or "id-ID-ArdiNeural", rate or "+6%", out_mp3))
    except Exception as exc:
        print(f"[Explainer TTS] edge-tts gagal ({exc}), fallback silence audio...")
        est = max(3.5, len(text.split()) * 0.42)
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                "-t", f"{est:.2f}", "-c:a", "libmp3lame", str(out_mp3),
            ],
            check=True,
            capture_output=True,
        )
        return est

    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(out_mp3),
            ],
            timeout=15,
        ).decode().strip()
        return max(2.2, float(out))
    except Exception:
        return max(3.5, len(text.split()) * 0.42)


def render_explainer_story_video(story_id: str) -> Dict[str, Any]:
    """
    Full end-to-end renderer for an AI Explainer & Affiliate story:
      1. Renders crisp 1080x1920 @hasyaapp frames per scene
      2. Synthesizes natural Indonesian neural voiceover per scene (edge-tts)
      3. Applies subtle smooth Ken Burns motion + clean fades + audio sync via FFmpeg
      4. Concatenates all scenes into final 1080x1920 30fps MP4 + thumbnail
    """
    story = get_explainer_story(story_id)
    if not story:
        raise ValueError("Explainer story tidak ditemukan")

    brand = get_brand_profile(story["brand_id"]) or {
        "id": "acc_tech",
        "name": "Tech & Gadget",
        "handle": "@kasustech.id",
        "bg_color": "#0B1120",
        "accent_color": "#38BDF8",
        "voice_name": "id-ID-ArdiNeural",
        "voice_rate": "+6%",
    }
    product = get_affiliate_product(story["product_id"]) if story.get("product_id") else None
    scenes = json.loads(story.get("scenes_json") or "[]")
    if not scenes:
        raise ValueError("Storyboard belum memiliki adegan")

    work_dir = STORIES_DIR / story_id
    work_dir.mkdir(parents=True, exist_ok=True)
    voice = brand.get("voice_name") or "id-ID-ArdiNeural"
    rate = brand.get("voice_rate") or "+6%"

    try:
        update_explainer_story(story_id, status="rendering", progress=10, status_message="🎙️ Membuat voiceover narator Indonesia & grafis Dark Studio...")
        segment_mp4s: List[Path] = []
        total_dur = 0.0
        total_n = len(scenes)

        for idx, sc in enumerate(scenes, start=1):
            pct = 12 + int((idx - 1) / max(1, total_n) * 72)
            update_explainer_story(
                story_id,
                progress=pct,
                status_message=f"🎨 Render Adegan {idx}/{total_n}: {sc.get('header_title', '')}...",
            )
            png_path = work_dir / f"scene_{idx:02d}.png"
            mp3_path = work_dir / f"scene_{idx:02d}.mp3"
            seg_mp4 = work_dir / f"scene_{idx:02d}.mp4"

            render_scene_frame(sc, idx, total_n, brand, product, png_path)
            narration = str(sc.get("narration") or sc.get("header_title") or "Edukasi penting hari ini.")
            vo_dur = synthesize_scene_voiceover(narration, voice, rate, mp3_path)
            scene_dur = round(vo_dur + 0.42, 2)
            total_dur += scene_dur
            frames = max(30, int(round(scene_dur * 30)))

            # Smooth Ken Burns subtle push-in (1.00 -> 1.045) + gentle fade-in/out + exact synced voiceover
            fade_out_st = max(0.2, scene_dur - 0.25)
            vf = (
                f"scale=1200:2134:flags=lanczos,"
                f"zoompan=z='min(1.045,1+0.00025*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps=30,"
                f"fade=t=in:st=0:d=0.22,fade=t=out:st={fade_out_st:.2f}:d=0.22,format=yuv420p,setsar=1"
            )
            af = f"apad=pad_dur=0.45,atrim=0:{scene_dur:.2f},aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo"
            cmd = [
                "ffmpeg", "-y",
                "-i", str(png_path),
                "-i", str(mp3_path),
                "-vf", vf,
                "-af", af,
                "-t", f"{scene_dur:.2f}",
                "-c:v", "libx264", "-preset", "fast", "-crf", "21",
                "-c:a", "aac", "-b:a", "128k",
                str(seg_mp4),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if proc.returncode != 0:
                raise RuntimeError(f"FFmpeg scene {idx} error: {proc.stderr[-350:]}")
            segment_mp4s.append(seg_mp4)

        update_explainer_story(story_id, progress=88, status_message="🎬 Menggabungkan seluruh adegan menjadi MP4 1080×1920...")
        concat_file = work_dir / "concat.txt"
        concat_file.write_text(
            "\n".join(f"file '{p.resolve()}'" for p in segment_mp4s) + "\n",
            encoding="utf-8",
        )
        out_mp4 = work_dir / f"{story_id}.mp4"
        out_thumb = work_dir / f"{story_id}_thumb.jpg"

        proc_cat = subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
                "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-movflags", "+faststart",
                str(out_mp4),
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if proc_cat.returncode != 0:
            raise RuntimeError(f"FFmpeg concat error: {proc_cat.stderr[-350:]}")

        # Thumbnail from Scene 1
        first_png = work_dir / "scene_01.png"
        if first_png.exists():
            Image.open(first_png).convert("RGB").save(out_thumb, format="JPEG", quality=88)

        updated = update_explainer_story(
            story_id,
            status="completed",
            progress=100,
            status_message=f"Selesai! Video AI Explainer ({round(total_dur, 1)} dtk) siap upload & pasang Keranjang Kuning.",
            video_path=str(out_mp4),
            thumbnail_path=str(out_thumb),
            duration=round(total_dur, 2),
        )
        return updated
    except Exception as exc:
        traceback.print_exc()
        update_explainer_story(
            story_id,
            status="failed",
            status_message=f"Render gagal: {str(exc)[:180]}",
            error_message=str(exc),
        )
        raise
