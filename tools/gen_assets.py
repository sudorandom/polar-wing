#!/usr/bin/env python3
"""
Asset generator for POLAR WING (2D Dual-Polarity Vertical Shoot-'Em-Up).
Zero external dependencies: runs with stock /usr/bin/python3 (stdlib only).

Generates:
  - polar_gba/assets/bg_tiles.png       (256x128, 32x16 tiles, 4bpp GBA palette safe)
  - polar_gba/assets/title_bg.png       (240x160, 30x20 tiles, 4bpp GBA palette safe)
  - polar_gba/assets/spr_player.png     (128x16,  8 frames of 16x16: White/Black ship + bank + ring)
  - polar_gba/assets/spr_shots.png      (64x16,   4 frames of 16x16: Twin laser + muzzle aura)
  - polar_gba/assets/spr_bullets.png    (96x8,   12 frames of 8x8: Orbs, needles, homing, sparks)
  - polar_gba/assets/spr_enemies_16.png (192x16, 12 frames of 16x16: Scouts..Vanguards)
  - polar_gba/assets/spr_enemies_32.png (320x32, 10 frames of 32x32: Cruisers & 3 Chapter Bosses)
  - polar_gba/assets/spr_fx_16.png      (128x16,  8 frames of 16x16: White/Black explosions)
  - polar_gba/assets/spr_badges.png     (192x16,  6 frames of 32x16: Arcade popup badges)
  - polar_gba/assets/bgm_*.wav          (4 driving 16-bit shmup tracks, 18157 Hz mono PCM)
  - polar_gba/assets/sfx_*.wav          (10 crisp combat SFX, 18157 Hz mono PCM)
"""

from __future__ import annotations

import math
import os
import struct
import wave
import zlib
from typing import Dict, List, Optional, Sequence, Set, Tuple

RGBA = Tuple[int, int, int, int]

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
ASSETS_DIR = os.path.join(REPO_ROOT, "polar_gba", "assets")

SAMPLE_RATE = 18157


def hex_rgba(hex_str: str, a: int = 255) -> RGBA:
    s = hex_str.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


# =============================================================================
# Master "Steel Sky & Polarity Neon" Palette (strictly 4bpp GBA-safe)
# =============================================================================

TRANSPARENT: RGBA = (0, 0, 0, 0)
KEY_BG = hex_rgba("#090C18")  # Background transparency key

# HUD / UI / Polarity 15-color palette (fits in 1 GBA 4bpp palette!)
PANEL_DARK   = hex_rgba("#101524")  # 1. Recessed HUD display well
PANEL_MID    = hex_rgba("#1A2238")  # 2. Steel HUD plate
PANEL_HI     = hex_rgba("#2C3959")  # 3. Beveled panel trim
STEEL_LIGHT  = hex_rgba("#52648A")  # 4. Metallic edge highlight / rivets
INK_BLACK    = hex_rgba("#05070F")  # 5. Crisp outlines & drop shadow
WHITE_CORE   = hex_rgba("#FFFFFF")  # 6. Pure white core / primary text
CYAN_HI      = hex_rgba("#94F4FF")  # 7. White polarity bright halo
CYAN_MID     = hex_rgba("#2EB8F0")  # 8. White polarity mid blue-cyan
CYAN_DARK    = hex_rgba("#165A8A")  # 9. White polarity deep rim
CRIMSON_HI   = hex_rgba("#FF7A59")  # 10. Black polarity ember / amber-red
CRIMSON_MID  = hex_rgba("#E02844")  # 11. Black polarity blazing crimson
CRIMSON_DARK = hex_rgba("#781228")  # 12. Black polarity dark crimson
GOLD_HI      = hex_rgba("#FFD859")  # 13. Chain gold / S-rank / highlight
GOLD_DARK    = hex_rgba("#A87624")  # 14. Brass shadow / dark gold
MUTED_TXT    = hex_rgba("#8898B8")  # 15. Secondary label steel

# Sprite dark obsidian hull colors (kept within <= 15 per sprite frame)
OBS_DARK     = hex_rgba("#141020")
OBS_MID      = hex_rgba("#2B223C")
OBS_HI       = hex_rgba("#4E4266")
WHITE_STEEL  = hex_rgba("#CBDDF0")
WHITE_SHADE  = hex_rgba("#7EA3C9")

# Chapter 1: IDEAL (Cloudbound Skyway) low-contrast backdrop palette (<= 15 colors)
C1_SKY_DEEP  = hex_rgba("#0D1528")
C1_SKY_MID   = hex_rgba("#13203B")
C1_CLD_DARK  = hex_rgba("#1B2D4F")
C1_CLD_MID   = hex_rgba("#263D66")
C1_CLD_HI    = hex_rgba("#355282")
C1_CLD_RIM   = hex_rgba("#466799")
C1_GIRD_DARK = hex_rgba("#161D2E")
C1_GIRD_MID  = hex_rgba("#253047")
C1_GIRD_HI   = hex_rgba("#3D4E6E")
C1_BEACON_C  = hex_rgba("#2878A8")
C1_BEACON_R  = hex_rgba("#8F2B3C")

# Chapter 2: TRIAL (Iron Foundry) low-contrast backdrop palette
C2_ABYSS     = hex_rgba("#0D0B12")
C2_FLOOR     = hex_rgba("#161420")
C2_GRATE     = hex_rgba("#221E30")
C2_PIPE_DARK = hex_rgba("#2B263B")
C2_PIPE_HI   = hex_rgba("#3D3752")
C2_GLOW_DARK = hex_rgba("#3D1520")
C2_GLOW_MID  = hex_rgba("#632230")
C2_WALL_DARK = hex_rgba("#1A1B26")
C2_WALL_MID  = hex_rgba("#2B2D3E")
C2_WALL_HI   = hex_rgba("#43475E")
C2_BRASS     = hex_rgba("#6E522C")

# Chapter 3: FAITH (Orbital Sanctum) low-contrast backdrop palette
C3_SPACE     = hex_rgba("#070812")
C3_NEB_DARK  = hex_rgba("#111329")
C3_NEB_MID   = hex_rgba("#1B1E3D")
C3_STAR_DIM  = hex_rgba("#3A4570")
C3_STAR_HI   = hex_rgba("#6B7FB0")
C3_MON_DARK  = hex_rgba("#151421")
C3_MON_MID   = hex_rgba("#242238")
C3_MON_HI    = hex_rgba("#3A3857")
C3_RUNE_DIM  = hex_rgba("#5E4B28")
C3_RUNE_HI   = hex_rgba("#997B3D")


# =============================================================================
# Minimal Zero-Dependency RGBA PNG Canvas & Writer
# =============================================================================

class Canvas:
    def __init__(self, width: int, height: int, fill: RGBA = TRANSPARENT) -> None:
        self.w = width
        self.h = height
        self.px: List[RGBA] = [fill] * (width * height)

    def set(self, x: int, y: int, color: RGBA) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y * self.w + x] = color

    def get(self, x: int, y: int) -> RGBA:
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[y * self.w + x]
        return TRANSPARENT

    def fill_rect(self, x: int, y: int, w: int, h: int, color: RGBA) -> None:
        for yy in range(max(0, y), min(self.h, y + h)):
            row_off = yy * self.w
            for xx in range(max(0, x), min(self.w, x + w)):
                self.px[row_off + xx] = color

    def hline(self, x0: int, x1: int, y: int, color: RGBA) -> None:
        for x in range(min(x0, x1), max(x0, x1) + 1):
            self.set(x, y, color)

    def vline(self, x: int, y0: int, y1: int, color: RGBA) -> None:
        for y in range(min(y0, y1), max(y0, y1) + 1):
            self.set(x, y, color)

    def rect_outline(self, x: int, y: int, w: int, h: int, color: RGBA) -> None:
        self.hline(x, x + w - 1, y, color)
        self.hline(x, x + w - 1, y + h - 1, color)
        self.vline(x, y, y + h - 1, color)
        self.vline(x + w - 1, y, y + h - 1, color)

    def fill_circle(self, cx: float, cy: float, r: float, color: RGBA) -> None:
        r2 = r * r
        for y in range(int(math.floor(cy - r)), int(math.ceil(cy + r)) + 1):
            for x in range(int(math.floor(cx - r)), int(math.ceil(cx + r)) + 1):
                dx = (x + 0.5) - cx
                dy = (y + 0.5) - cy
                if dx * dx + dy * dy <= r2:
                    self.set(x, y, color)

    def draw_ring(self, cx: float, cy: float, r_outer: float, r_inner: float, color: RGBA) -> None:
        ro2 = r_outer * r_outer
        ri2 = r_inner * r_inner
        for y in range(int(math.floor(cy - r_outer)), int(math.ceil(cy + r_outer)) + 1):
            for x in range(int(math.floor(cx - r_outer)), int(math.ceil(cx + r_outer)) + 1):
                dx = (x + 0.5) - cx
                dy = (y + 0.5) - cy
                d2 = dx * dx + dy * dy
                if ri2 <= d2 <= ro2:
                    self.set(x, y, color)

    def fill_poly(self, pts: Sequence[Tuple[float, float]], color: RGBA) -> None:
        if not pts:
            return
        min_x = max(0, int(math.floor(min(p[0] for p in pts))))
        max_x = min(self.w - 1, int(math.ceil(max(p[0] for p in pts))))
        min_y = max(0, int(math.floor(min(p[1] for p in pts))))
        max_y = min(self.h - 1, int(math.ceil(max(p[1] for p in pts))))
        n = len(pts)
        for y in range(min_y, max_y + 1):
            py = y + 0.5
            for x in range(min_x, max_x + 1):
                px = x + 0.5
                inside = False
                j = n - 1
                for i in range(n):
                    xi, yi = pts[i]
                    xj, yj = pts[j]
                    if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi) + xi):
                        inside = not inside
                    j = i
                if inside:
                    self.set(x, y, color)

    def write_png(self, path: str) -> None:
        raw = bytearray()
        for y in range(self.h):
            raw.append(0)
            row = self.px[y * self.w : (y + 1) * self.w]
            for r, g, b, a in row:
                raw.extend((r, g, b, a))

        def chunk(tag: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0)
        idat = zlib.compress(bytes(raw), 9)
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(png)


def verify_4bpp_tiles(canvas: Canvas, name: str, bg_key: RGBA) -> int:
    assert canvas.w % 8 == 0 and canvas.h % 8 == 0, f"{name}: dims not multiple of 8"
    max_colors = 0
    for ty in range(0, canvas.h, 8):
        for tx in range(0, canvas.w, 8):
            colors: Set[RGBA] = set()
            for y in range(ty, ty + 8):
                for x in range(tx, tx + 8):
                    c = canvas.get(x, y)
                    if c[3] != 0 and c != bg_key:
                        colors.add(c)
            if len(colors) > 15:
                raise ValueError(f"{name}: tile ({tx//8},{ty//8}) has {len(colors)} opaque colors (>15)")
            max_colors = max(max_colors, len(colors))
    return max_colors


def verify_sprite_frames(canvas: Canvas, fw: int, fh: int, name: str) -> int:
    assert canvas.w % fw == 0 and canvas.h % fh == 0, f"{name}: dims not multiple of frame"
    max_colors = 0
    for fy in range(0, canvas.h, fh):
        for fx in range(0, canvas.w, fw):
            colors: Set[RGBA] = set()
            for y in range(fy, fy + fh):
                for x in range(fx, fx + fw):
                    c = canvas.get(x, y)
                    if c[3] != 0:
                        colors.add(c)
            if len(colors) > 15:
                raise ValueError(f"{name}: frame ({fx//fw},{fy//fh}) has {len(colors)} opaque colors (>15)")
            max_colors = max(max_colors, len(colors))
    return max_colors


# =============================================================================
# Crisp 5x7 Arcade Bitmap Font (ASCII 32..95)
# =============================================================================

FONT_5X7: Dict[str, List[str]] = {
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    '"': [".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."],
    "#": [".#.#.", "#####", ".#.#.", ".#.#.", "#####", ".#.#.", "....."],
    "$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."],
    "%": ["##..#", "##.#.", "..#..", ".#...", "#.##.", "#..##", "....."],
    "&": [".##..", "#..#.", ".##..", "#.#.#", "#..#.", ".##.#", "....."],
    "'": ["..#..", "..#..", ".....", ".....", ".....", ".....", "....."],
    "(": ["...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."],
    ")": [".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."],
    "*": [".....", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    ",": [".....", ".....", ".....", ".....", "..#..", "..#..", ".#..."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "/": ["....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."],
    "0": [".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "#...#", ".###."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    ";": [".....", "..#..", "..#..", ".....", "..#..", "..#..", ".#..."],
    "<": ["...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    ">": [".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."],
    "?": [".###.", "#...#", "...#.", "..#..", "..#..", ".....", "..#.."],
    "@": [".###.", "#...#", "#.###", "#.#.#", "#.###", "#....", ".###."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", ".#.#.", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "[": [".###.", ".#...", ".#...", ".#...", ".#...", ".#...", ".###."],
    "\\": ["#....", ".#...", ".#...", "..#..", "...#.", "...#.", "....#"],
    "]": [".###.", "...#.", "...#.", "...#.", "...#.", "...#.", ".###."],
    "^": ["..#..", ".#.#.", "#...#", ".....", ".....", ".....", "....."],
    "_": [".....", ".....", ".....", ".....", ".....", ".....", "#####"],
}


def draw_tile_glyph(canvas: Canvas, tile_idx: int, ch: str, fg: RGBA, shadow: RGBA) -> None:
    tx = (tile_idx % 32) * 8
    ty = (tile_idx // 32) * 8
    canvas.fill_rect(tx, ty, 8, 8, PANEL_DARK)
    rows = FONT_5X7.get(ch, FONT_5X7[" "])
    for r, row in enumerate(rows):
        for c, bit in enumerate(row):
            if bit == "#":
                canvas.set(tx + 2 + c, ty + 1 + r, shadow)
                canvas.set(tx + 1 + c, ty + 1 + r, shadow)
    for r, row in enumerate(rows):
        for c, bit in enumerate(row):
            if bit == "#":
                canvas.set(tx + 1 + c, ty + r, fg)


def tile_origin(tile_idx: int) -> Tuple[int, int]:
    return (tile_idx % 32) * 8, (tile_idx // 32) * 8


def draw_9slice(
    canvas: Canvas,
    start_idx: int,
    fill: RGBA,
    border_hi: RGBA,
    border_mid: RGBA,
    border_dark: RGBA,
    rivet: Optional[RGBA] = None,
) -> None:
    # 9 tiles: TL, T, TR, L, C, R, BL, B, BR
    for i in range(9):
        ox, oy = tile_origin(start_idx + i)
        canvas.fill_rect(ox, oy, 8, 8, fill)
        row, col = divmod(i, 3)
        if row == 0:
            canvas.hline(ox, ox + 7, oy, INK_BLACK)
            canvas.hline(ox, ox + 7, oy + 1, border_hi)
            canvas.hline(ox, ox + 7, oy + 2, border_mid)
        if row == 2:
            canvas.hline(ox, ox + 7, oy + 7, INK_BLACK)
            canvas.hline(ox, ox + 7, oy + 6, border_dark)
            canvas.hline(ox, ox + 7, oy + 5, border_mid)
        if col == 0:
            canvas.vline(ox, oy, oy + 7, INK_BLACK)
            canvas.vline(ox + 1, oy, oy + 7, border_hi)
            canvas.vline(ox + 2, oy, oy + 7, border_mid)
        if col == 2:
            canvas.vline(ox + 7, oy, oy + 7, INK_BLACK)
            canvas.vline(ox + 6, oy, oy + 7, border_dark)
            canvas.vline(ox + 5, oy, oy + 7, border_mid)
        # Clean corners
        if row == 0 and col == 0:
            canvas.set(ox, oy, KEY_BG)
            canvas.set(ox + 1, oy + 1, border_hi)
            if rivet:
                canvas.set(ox + 3, oy + 3, rivet)
        elif row == 0 and col == 2:
            canvas.set(ox + 7, oy, KEY_BG)
            canvas.set(ox + 6, oy + 1, border_mid)
            if rivet:
                canvas.set(ox + 4, oy + 3, rivet)
        elif row == 2 and col == 0:
            canvas.set(ox, oy + 7, KEY_BG)
            canvas.set(ox + 1, oy + 6, border_mid)
            if rivet:
                canvas.set(ox + 3, oy + 4, rivet)
        elif row == 2 and col == 2:
            canvas.set(ox + 7, oy + 7, KEY_BG)
            canvas.set(ox + 6, oy + 6, border_dark)
            if rivet:
                canvas.set(ox + 4, oy + 4, rivet)


# =============================================================================
# 1. Background Tileset (`bg_tiles.png`: 256x128 = 32x16 tiles)
# =============================================================================

def build_bg_tiles() -> Canvas:
    c = Canvas(256, 128, KEY_BG)

    # Row 0: HUD Panels, Dividers, Polarity & Chain Icons
    draw_9slice(c, 1, PANEL_MID, STEEL_LIGHT, PANEL_HI, PANEL_DARK, rivet=GOLD_DARK)
    draw_9slice(c, 10, PANEL_DARK, GOLD_HI, GOLD_DARK, PANEL_HI, rivet=CYAN_MID)

    # 19: HUD horizontal riveted divider
    ox, oy = tile_origin(19)
    c.fill_rect(ox, oy, 8, 8, PANEL_MID)
    c.hline(ox, ox + 7, oy + 3, INK_BLACK)
    c.hline(ox, ox + 7, oy + 4, STEEL_LIGHT)
    c.set(ox + 2, oy + 4, GOLD_DARK)
    c.set(ox + 5, oy + 4, GOLD_DARK)

    # 20: Solid dark recessed well
    ox, oy = tile_origin(20)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)

    # 21: Vertical playfield-to-HUD metallic border
    ox, oy = tile_origin(21)
    c.fill_rect(ox, oy, 8, 8, PANEL_MID)
    c.vline(ox, oy, oy + 7, INK_BLACK)
    c.vline(ox + 1, oy, oy + 7, STEEL_LIGHT)
    c.vline(ox + 2, oy, oy + 7, PANEL_HI)
    c.set(ox + 1, oy + 2, GOLD_HI)
    c.set(ox + 1, oy + 6, PANEL_DARK)

    # 22: Polarity Icon WHITE (8x8 luminous cyan-white emblem)
    ox, oy = tile_origin(22)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.fill_poly([(ox + 4, oy + 0.5), (ox + 7.5, oy + 4), (ox + 4, oy + 7.5), (ox + 0.5, oy + 4)], CYAN_MID)
    c.fill_poly([(ox + 4, oy + 1.5), (ox + 6.5, oy + 4), (ox + 4, oy + 6.5), (ox + 1.5, oy + 4)], CYAN_HI)
    c.fill_rect(ox + 3, oy + 3, 2, 2, WHITE_CORE)

    # 23: Polarity Icon BLACK (8x8 obsidian-crimson emblem)
    ox, oy = tile_origin(23)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.fill_poly([(ox + 4, oy + 0.5), (ox + 7.5, oy + 4), (ox + 4, oy + 7.5), (ox + 0.5, oy + 4)], CRIMSON_MID)
    c.fill_poly([(ox + 4, oy + 1.5), (ox + 6.5, oy + 4), (ox + 4, oy + 6.5), (ox + 1.5, oy + 4)], CRIMSON_HI)
    c.fill_rect(ox + 3, oy + 3, 2, 2, INK_BLACK)

    # 24: Chain Slot Empty
    ox, oy = tile_origin(24)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.rect_outline(ox + 1, oy + 1, 6, 6, PANEL_HI)
    c.fill_rect(ox + 2, oy + 2, 4, 4, INK_BLACK)

    # 25: Chain Slot WHITE
    ox, oy = tile_origin(25)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.rect_outline(ox + 1, oy + 1, 6, 6, CYAN_MID)
    c.fill_rect(ox + 2, oy + 2, 4, 4, CYAN_HI)
    c.fill_rect(ox + 3, oy + 3, 2, 2, WHITE_CORE)

    # 26: Chain Slot BLACK
    ox, oy = tile_origin(26)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.rect_outline(ox + 1, oy + 1, 6, 6, CRIMSON_HI)
    c.fill_rect(ox + 2, oy + 2, 4, 4, CRIMSON_MID)
    c.fill_rect(ox + 3, oy + 3, 2, 2, INK_BLACK)

    # 27: Life Ship Icon (mini white-gold fighter)
    ox, oy = tile_origin(27)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    ship_pat = [
        "...##...",
        "...##...",
        "..####..",
        ".##++##.",
        "###++###",
        "##.##.##",
        "#..##..#",
        "........",
    ]
    for ry, row in enumerate(ship_pat):
        for rx, ch in enumerate(row):
            if ch == "#":
                c.set(ox + rx, oy + ry, CYAN_HI)
            elif ch == "+":
                c.set(ox + rx, oy + ry, WHITE_CORE)

    # 28: Cursor Arrow '>'
    ox, oy = tile_origin(28)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    arrow = [
        ".##.....",
        ".###....",
        ".####...",
        ".#####..",
        ".####...",
        ".###....",
        ".##.....",
        "........",
    ]
    for ry, row in enumerate(arrow):
        for rx, ch in enumerate(row):
            if ch == "#":
                c.set(ox + rx, oy + ry, GOLD_HI)
                if rx + 1 < 8:
                    c.set(ox + rx + 1, oy + ry, INK_BLACK)

    # 29..30: Warning hazard stripes
    for i in range(2):
        ox, oy = tile_origin(29 + i)
        for y in range(8):
            for x in range(8):
                stripe = ((x + y + i * 4) // 3) % 2
                c.set(ox + x, oy + y, GOLD_HI if stripe == 0 else CRIMSON_MID)
        c.hline(ox, ox + 7, oy, INK_BLACK)
        c.hline(ox, ox + 7, oy + 7, INK_BLACK)

    # 31: Solid dark dim backdrop
    ox, oy = tile_origin(31)
    c.fill_rect(ox, oy, 8, 8, INK_BLACK)

    # Row 1: Laser Energy Gauge (White 32..40, Black 41..49) & Boss HP Bar (50..58)
    for step in range(9):
        # White energy bar
        ox, oy = tile_origin(32 + step)
        c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
        c.hline(ox, ox + 7, oy + 1, PANEL_HI)
        c.hline(ox, ox + 7, oy + 6, PANEL_HI)
        if step > 0:
            c.fill_rect(ox, oy + 2, step, 4, CYAN_MID)
            c.fill_rect(ox, oy + 2, step, 2, CYAN_HI)
            c.hline(ox, ox + step - 1, oy + 2, WHITE_CORE)

        # Black energy bar
        ox, oy = tile_origin(41 + step)
        c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
        c.hline(ox, ox + 7, oy + 1, PANEL_HI)
        c.hline(ox, ox + 7, oy + 6, PANEL_HI)
        if step > 0:
            c.fill_rect(ox, oy + 2, step, 4, CRIMSON_MID)
            c.fill_rect(ox, oy + 2, step, 2, CRIMSON_HI)
            c.hline(ox, ox + step - 1, oy + 2, GOLD_HI)

        # Boss HP bar
        ox, oy = tile_origin(50 + step)
        c.fill_rect(ox, oy, 8, 8, INK_BLACK)
        c.hline(ox, ox + 7, oy + 1, STEEL_LIGHT)
        c.hline(ox, ox + 7, oy + 6, STEEL_LIGHT)
        c.fill_rect(ox, oy + 2, 8, 4, PANEL_DARK)
        if step > 0:
            c.fill_rect(ox, oy + 2, step, 4, CRIMSON_MID)
            c.fill_rect(ox, oy + 2, step, 2, GOLD_HI)

        # Charged / MAX Gold-White Laser Bar (tiles 206..=214)
        ox, oy = tile_origin(206 + step)
        c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
        c.hline(ox, ox + 7, oy + 1, GOLD_HI)
        c.hline(ox, ox + 7, oy + 6, GOLD_HI)
        if step > 0:
            c.fill_rect(ox, oy + 2, step, 4, GOLD_DARK)
            c.fill_rect(ox, oy + 2, step, 3, GOLD_HI)
            c.hline(ox, ox + step - 1, oy + 2, WHITE_CORE)

    # 59, 60: Gauge caps
    ox, oy = tile_origin(59)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.fill_rect(ox + 4, oy + 1, 4, 6, STEEL_LIGHT)
    c.fill_rect(ox + 6, oy + 2, 2, 4, PANEL_DARK)
    ox, oy = tile_origin(60)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.fill_rect(ox, oy + 1, 4, 6, STEEL_LIGHT)
    c.fill_rect(ox, oy + 2, 2, 4, PANEL_DARK)

    # 61: Rank Star
    ox, oy = tile_origin(61)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    star = ["...##...", "...##...", ".######.", "..####..", "..####..", ".##..##.", "#......#", "........"]
    for ry, row in enumerate(star):
        for rx, ch in enumerate(row):
            if ch == "#":
                c.set(ox + rx, oy + ry, GOLD_HI)

    # 62: Music Note
    ox, oy = tile_origin(62)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    note = ["..#####.", "..#...#.", "..#...#.", "..#...#.", ".##..##.", ".##..##.", "........", "........"]
    for ry, row in enumerate(note):
        for rx, ch in enumerate(row):
            if ch == "#":
                c.set(ox + rx, oy + ry, CYAN_HI)

    # 63: Solid HUD Panel Fill (for clean HUD background)
    ox, oy = tile_origin(63)
    c.fill_rect(ox, oy, 8, 8, PANEL_MID)

    # Rows 2..3 (64..127): Ivory Arcade Font
    # Rows 4..5 (128..191): Gold Arcade Font
    # Rows 12..13 (384..447): Cyan Arcade Font
    # Rows 14..15 (448..511): Crimson Arcade Font
    for code in range(32, 96):
        ch = chr(code)
        idx = code - 32
        draw_tile_glyph(c, 64 + idx, ch, WHITE_CORE, INK_BLACK)
        draw_tile_glyph(c, 128 + idx, ch, GOLD_HI, INK_BLACK)
        draw_tile_glyph(c, 384 + idx, ch, CYAN_HI, INK_BLACK)
        draw_tile_glyph(c, 448 + idx, ch, CRIMSON_HI, INK_BLACK)

    # =========================================================================
    # Chapter 1: IDEAL (Cloudbound Skyway)
    # Row 6 (192..223): Deep Parallax Clouds & Sky
    # =========================================================================
    ox, oy = tile_origin(192)
    c.fill_rect(ox, oy, 8, 8, C1_SKY_DEEP)

    ox, oy = tile_origin(193)
    c.fill_rect(ox, oy, 8, 8, C1_SKY_DEEP)
    c.set(ox + 2, oy + 3, C1_SKY_MID)
    c.set(ox + 6, oy + 1, C1_CLD_DARK)
    c.set(ox + 5, oy + 6, C1_SKY_MID)

    # 194..201: Layered cumulus cloud tiles
    for i in range(8):
        ox, oy = tile_origin(194 + i)
        c.fill_rect(ox, oy, 8, 8, C1_SKY_MID if i % 2 == 0 else C1_SKY_DEEP)
        for y in range(8):
            for x in range(8):
                # Soft cloud lobes
                if i == 0:  # top-left puff
                    if (x - 6) ** 2 + (y - 6) ** 2 <= 22:
                        c.set(ox + x, oy + y, C1_CLD_HI if y < 4 else C1_CLD_MID)
                elif i == 1:  # top crest
                    if y >= 2 + ((x * 3) % 2):
                        c.set(ox + x, oy + y, C1_CLD_RIM if y == 2 else (C1_CLD_HI if y < 5 else C1_CLD_MID))
                elif i == 2:  # top-right puff
                    if (x - 1) ** 2 + (y - 6) ** 2 <= 22:
                        c.set(ox + x, oy + y, C1_CLD_HI if y < 4 else C1_CLD_MID)
                elif i == 3:  # cloud core mid
                    c.set(ox + x, oy + y, C1_CLD_MID if (x + y) % 5 else C1_CLD_HI)
                elif i == 4:  # cloud deep shade
                    c.set(ox + x, oy + y, C1_CLD_DARK if (x + y) % 4 else C1_CLD_MID)
                elif i == 5:  # cloud bottom-left
                    if (x - 6) ** 2 + (y - 1) ** 2 <= 24:
                        c.set(ox + x, oy + y, C1_CLD_DARK)
                elif i == 6:  # cloud bottom edge
                    if y <= 5 - (x % 2):
                        c.set(ox + x, oy + y, C1_CLD_DARK if y >= 3 else C1_CLD_MID)
                elif i == 7:  # wispy cirrus streak
                    if y in (3, 4) and 1 <= x <= 6:
                        c.set(ox + x, oy + y, C1_CLD_DARK if y == 4 else C1_CLD_MID)

    # Row 7 (224..255): Chapter 1 Near Parallax (Orbital Skyway Girders)
    # 224 stays transparent KEY_BG
    # 225: Left steel rail
    ox, oy = tile_origin(225)
    c.fill_rect(ox + 2, oy, 6, 8, C1_GIRD_DARK)
    c.vline(ox + 2, oy, oy + 7, C1_GIRD_HI)
    c.vline(ox + 3, oy, oy + 7, C1_GIRD_MID)
    c.vline(ox + 7, oy, oy + 7, C1_GIRD_MID)
    c.set(ox + 5, oy + 3, C1_BEACON_C)

    # 226: Truss cross-brace
    ox, oy = tile_origin(226)
    for k in range(8):
        c.set(ox + k, oy + k, C1_GIRD_MID)
        c.set(ox + 7 - k, oy + k, C1_GIRD_MID)
        if k + 1 < 8:
            c.set(ox + k + 1, oy + k, C1_GIRD_DARK)
    c.hline(ox, ox + 7, oy, C1_GIRD_HI)
    c.hline(ox, ox + 7, oy + 7, C1_GIRD_DARK)

    # 227: Right steel rail
    ox, oy = tile_origin(227)
    c.fill_rect(ox, oy, 6, 8, C1_GIRD_DARK)
    c.vline(ox + 5, oy, oy + 7, C1_GIRD_HI)
    c.vline(ox + 4, oy, oy + 7, C1_GIRD_MID)
    c.vline(ox, oy, oy + 7, C1_GIRD_MID)
    c.set(ox + 2, oy + 3, C1_BEACON_R)

    # 228: Horizontal skyway beam
    ox, oy = tile_origin(228)
    c.fill_rect(ox, oy + 1, 8, 6, C1_GIRD_DARK)
    c.hline(ox, ox + 7, oy + 1, C1_GIRD_HI)
    c.hline(ox, ox + 7, oy + 2, C1_GIRD_MID)
    c.hline(ox, ox + 7, oy + 6, C1_GIRD_MID)
    c.set(ox + 3, oy + 4, C1_GIRD_HI)

    # 229: Carrier deck plate
    ox, oy = tile_origin(229)
    c.fill_rect(ox, oy, 8, 8, C1_GIRD_DARK)
    c.rect_outline(ox, oy, 8, 8, C1_GIRD_MID)
    c.set(ox + 1, oy + 1, C1_GIRD_HI)
    c.set(ox + 6, oy + 6, C1_GIRD_HI)

    # =========================================================================
    # Chapter 2: TRIAL (Iron Foundry)
    # Row 8 (256..287): Deep Foundry Grates & Conduits
    # =========================================================================
    ox, oy = tile_origin(256)
    c.fill_rect(ox, oy, 8, 8, C2_ABYSS)

    # 257: Foundry mesh grate
    ox, oy = tile_origin(257)
    c.fill_rect(ox, oy, 8, 8, C2_FLOOR)
    for y in range(0, 8, 2):
        c.hline(ox, ox + 7, oy + y, C2_GRATE)
    for x in range(0, 8, 4):
        c.vline(ox + x, oy, oy + 7, C2_GRATE)

    # 258: Glowing furnace vent
    ox, oy = tile_origin(258)
    c.fill_rect(ox, oy, 8, 8, C2_FLOOR)
    c.fill_rect(ox + 1, oy + 1, 6, 6, C2_GLOW_DARK)
    c.fill_rect(ox + 2, oy + 2, 4, 4, C2_GLOW_MID)
    c.hline(ox + 1, ox + 6, oy + 3, C2_FLOOR)
    c.hline(ox + 1, ox + 6, oy + 5, C2_FLOOR)

    # 259: Vertical coolant pipe
    ox, oy = tile_origin(259)
    c.fill_rect(ox, oy, 8, 8, C2_ABYSS)
    c.fill_rect(ox + 2, oy, 4, 8, C2_PIPE_DARK)
    c.vline(ox + 3, oy, oy + 7, C2_PIPE_HI)
    c.hline(ox + 1, ox + 6, oy + 3, C2_PIPE_HI)

    # Row 9 (288..319): Chapter 2 Near Parallax (Armored Bulkheads)
    # 288 stays KEY_BG
    # 289: Heavy bulkhead pillar
    ox, oy = tile_origin(289)
    c.fill_rect(ox, oy, 8, 8, C2_WALL_DARK)
    c.vline(ox, oy, oy + 7, C2_WALL_HI)
    c.vline(ox + 1, oy, oy + 7, C2_WALL_MID)
    c.vline(ox + 7, oy, oy + 7, C2_WALL_HI)
    c.set(ox + 3, oy + 2, C2_BRASS)
    c.set(ox + 3, oy + 6, C2_BRASS)

    # 290: Overhead gantry truss
    ox, oy = tile_origin(290)
    c.fill_rect(ox, oy + 2, 8, 4, C2_WALL_DARK)
    c.hline(ox, ox + 7, oy + 2, C2_WALL_HI)
    c.hline(ox, ox + 7, oy + 5, C2_WALL_MID)
    c.set(ox + 2, oy + 3, C2_GLOW_MID)
    c.set(ox + 6, oy + 3, C2_GLOW_MID)

    # 291: Armored floor deck tile
    ox, oy = tile_origin(291)
    c.fill_rect(ox, oy, 8, 8, C2_WALL_DARK)
    c.rect_outline(ox, oy, 8, 8, C2_WALL_MID)
    c.hline(ox + 1, ox + 6, oy + 1, C2_WALL_HI)
    c.set(ox + 4, oy + 4, C2_BRASS)

    # =========================================================================
    # Chapter 3: FAITH (Orbital Sanctum)
    # Row 10 (320..351): Deep Starfield & Nebula
    # =========================================================================
    ox, oy = tile_origin(320)
    c.fill_rect(ox, oy, 8, 8, C3_SPACE)

    # 321..324: Starfield variants
    stars = [
        [(1, 2, C3_STAR_HI), (6, 5, C3_STAR_DIM)],
        [(4, 1, C3_STAR_DIM), (2, 6, C3_STAR_HI), (7, 3, C3_STAR_DIM)],
        [(3, 4, C3_STAR_HI), (0, 7, C3_STAR_DIM)],
        [(5, 2, C3_STAR_DIM), (1, 5, C3_STAR_DIM), (6, 6, C3_STAR_HI)],
    ]
    for i, pts in enumerate(stars):
        ox, oy = tile_origin(321 + i)
        c.fill_rect(ox, oy, 8, 8, C3_SPACE)
        for sx, sy, col in pts:
            c.set(ox + sx, oy + sy, col)

    # 325: Subtle indigo nebula wisp
    ox, oy = tile_origin(325)
    c.fill_rect(ox, oy, 8, 8, C3_SPACE)
    c.fill_circle(ox + 4, oy + 4, 3.5, C3_NEB_DARK)
    c.fill_circle(ox + 4, oy + 4, 2.0, C3_NEB_MID)
    c.set(ox + 4, oy + 3, C3_STAR_DIM)

    # Row 11 (352..383): Chapter 3 Near Parallax (Ancient Monolith Columns)
    # 352 stays KEY_BG
    # 353: Obsidian monolith pillar with gold rune circuit
    ox, oy = tile_origin(353)
    c.fill_rect(ox + 1, oy, 6, 8, C3_MON_DARK)
    c.vline(ox + 1, oy, oy + 7, C3_MON_HI)
    c.vline(ox + 6, oy, oy + 7, C3_MON_MID)
    c.vline(ox + 3, oy, oy + 7, C3_RUNE_DIM)
    c.set(ox + 3, oy + 2, C3_RUNE_HI)
    c.set(ox + 4, oy + 2, C3_RUNE_DIM)
    c.set(ox + 3, oy + 6, C3_RUNE_HI)

    # 354: Sacred geometry floating arch beam
    ox, oy = tile_origin(354)
    c.fill_rect(ox, oy + 2, 8, 4, C3_MON_DARK)
    c.hline(ox, ox + 7, oy + 2, C3_MON_HI)
    c.hline(ox, ox + 7, oy + 5, C3_MON_MID)
    c.hline(ox, ox + 7, oy + 3, C3_RUNE_DIM)
    c.set(ox + 3, oy + 3, C3_RUNE_HI)
    c.set(ox + 4, oy + 3, C3_RUNE_HI)

    # 355: Hexagonal monolith deck tile
    ox, oy = tile_origin(355)
    c.fill_rect(ox, oy, 8, 8, C3_MON_DARK)
    c.rect_outline(ox, oy, 8, 8, C3_MON_MID)
    c.set(ox + 3, oy + 3, C3_RUNE_HI)
    c.set(ox + 4, oy + 4, C3_RUNE_HI)
    c.set(ox + 3, oy + 4, C3_RUNE_DIM)
    c.set(ox + 4, oy + 3, C3_RUNE_DIM)

    return c


# =============================================================================
# 2. Title Screen Background (`title_bg.png`: 240x160 = 30x20 tiles)
# =============================================================================

def draw_big_letter(
    c: Canvas,
    ch: str,
    x0: int,
    y0: int,
    scale_x: int,
    scale_y: int,
    top_col: RGBA,
    mid_col: RGBA,
    bot_col: RGBA,
    outline: RGBA,
) -> None:
    rows = FONT_5X7[ch]
    # Outline pass
    for r, row in enumerate(rows):
        for col, bit in enumerate(row):
            if bit == "#":
                for dy in range(-1, scale_y + 2):
                    for dx in range(-1, scale_x + 2):
                        c.set(x0 + col * scale_x + dx, y0 + r * scale_y + dy, outline)
    # Fill pass
    for r, row in enumerate(rows):
        col_fill = top_col if r < 2 else (mid_col if r < 5 else bot_col)
        for col, bit in enumerate(row):
            if bit == "#":
                c.fill_rect(x0 + col * scale_x, y0 + r * scale_y, scale_x, scale_y, col_fill)


def build_title_bg() -> Canvas:
    c = Canvas(240, 160, PANEL_DARK)

    # Dual-polarity diagonal split sky (strictly using HUD 15-color palette so every tile <= 15!)
    for y in range(160):
        for x in range(240):
            # Diagonal split leaning cleanly through the center
            split_x = 120 + (y - 80) // 3
            if abs(x - split_x) <= 1:
                c.set(x, y, GOLD_HI if (y // 4) % 2 == 0 else GOLD_DARK)
            elif x < split_x:
                # Left: Light / White polarity sector (deep cyan-navy gradient + grid streaks)
                if y < 68 and (x + y * 2) % 29 == 0:
                    c.set(x, y, CYAN_DARK)
                elif (x % 16 == 0 or y % 16 == 0) and y < 80:
                    c.set(x, y, PANEL_MID)
                else:
                    c.set(x, y, PANEL_DARK)
            else:
                # Right: Shadow / Black polarity sector (deep obsidian + crimson grid streaks)
                if y < 68 and (x - y * 2) % 29 == 0:
                    c.set(x, y, CRIMSON_DARK)
                elif (x % 16 == 0 or y % 16 == 0) and y < 80:
                    c.set(x, y, INK_BLACK)
                else:
                    c.set(x, y, PANEL_DARK)

    # Subtle glowing polarity rings in upper corners (pure 2D emblem motif!)
    c.draw_ring(34, 34, 24, 22, CYAN_DARK)
    c.draw_ring(34, 34, 16, 15, CYAN_MID)
    c.draw_ring(206, 34, 24, 22, CRIMSON_DARK)
    c.draw_ring(206, 34, 16, 15, CRIMSON_MID)

    # Heroic twin-polarity Ikaruga fighter emblem behind title
    cx, cy = 120, 44
    # Left white wing
    c.fill_poly([(cx - 1, cy - 26), (cx - 1, cy + 16), (cx - 40, cy + 10), (cx - 14, cy - 12)], CYAN_DARK)
    c.fill_poly([(cx - 1, cy - 22), (cx - 1, cy + 10), (cx - 32, cy + 6), (cx - 12, cy - 10)], CYAN_MID)
    # Right black/crimson wing
    c.fill_poly([(cx + 1, cy - 26), (cx + 1, cy + 16), (cx + 40, cy + 10), (cx + 14, cy - 12)], CRIMSON_DARK)
    c.fill_poly([(cx + 1, cy - 22), (cx + 1, cy + 10), (cx + 32, cy + 6), (cx + 12, cy - 10)], CRIMSON_MID)

    # Bold "POLAR WING" split-polarity logo centered at y=14..42
    sx, sy = 3, 4
    spacing = 20
    left_word = "POLAR"
    right_word = "WING"
    gap = 14
    total_w = len(left_word) * spacing - 5 + gap + len(right_word) * spacing - 5
    start_x = (240 - total_w) // 2
    for idx, ch in enumerate(left_word):
        draw_big_letter(c, ch, start_x + idx * spacing, 14, sx, sy, WHITE_CORE, CYAN_HI, CYAN_MID, INK_BLACK)
    right_x = start_x + len(left_word) * spacing - 5 + gap
    for idx, ch in enumerate(right_word):
        draw_big_letter(c, ch, right_x + idx * spacing, 14, sx, sy, CRIMSON_HI, CRIMSON_MID, CRIMSON_DARK, INK_BLACK)

    # Crisp horizontal accent bar under logo
    c.fill_rect(22, 46, 98, 2, CYAN_HI)
    c.fill_rect(120, 46, 98, 2, CRIMSON_HI)
    c.fill_rect(116, 45, 8, 4, GOLD_HI)

    # Subtitle "DUAL POLARITY SHOOTER" rendered directly into pixels at y=52
    sub = "DUAL POLARITY SHOOTER"
    sub_x = (240 - len(sub) * 6) // 2
    for i, ch in enumerate(sub):
        rows = FONT_5X7.get(ch, FONT_5X7[" "])
        col = CYAN_HI if i < 5 else (GOLD_HI if i < 14 else CRIMSON_HI)
        for r, row in enumerate(rows):
            for k, bit in enumerate(row):
                if bit == "#":
                    c.set(sub_x + i * 6 + k + 1, 53 + r, INK_BLACK)
                    c.set(sub_x + i * 6 + k, 52 + r, col)

    # Clean recessed menu stage frame in lower half (x=24..216, y=64..152)
    c.fill_rect(24, 64, 192, 88, INK_BLACK)
    c.fill_rect(26, 66, 188, 84, PANEL_DARK)
    c.rect_outline(25, 65, 190, 86, PANEL_HI)
    c.hline(26, 119, 65, CYAN_MID)
    c.hline(120, 213, 65, CRIMSON_MID)
    c.hline(26, 213, 150, STEEL_LIGHT)

    return c


# =============================================================================
# 3. Sprite Sheets (all 4bpp verified <= 15 opaque colors per frame)
# =============================================================================

def draw_player_ship(c: Canvas, fx: int, polarity: int, bank: int) -> None:
    """Draw the iconic sleek delta-wing Ikaruga fighter (16x16)."""
    if polarity == 0:  # WHITE (Light)
        hull_hi, hull_mid, hull_dark = WHITE_CORE, WHITE_STEEL, WHITE_SHADE
        glow_hi, glow_mid = CYAN_HI, CYAN_MID
        outline = INK_BLACK
    else:  # BLACK (Shadow)
        hull_hi, hull_mid, hull_dark = OBS_HI, OBS_MID, OBS_DARK
        glow_hi, glow_mid = CRIMSON_HI, CRIMSON_MID
        outline = INK_BLACK

    cx = fx + 8.0
    # Slight bank narrows one wing by 1-2 px for snappy flight feel
    lw = 6.5 - (1.8 if bank < 0 else 0.0)
    rw = 6.5 - (1.8 if bank > 0 else 0.0)

    # Outer swept wings
    wing_pts = [
        (cx, 1.0),
        (cx + 2.2, 5.5),
        (cx + rw, 10.5),
        (cx + rw - 1.2, 13.5),
        (cx + 2.5, 12.0),
        (cx, 14.5),
        (cx - 2.5, 12.0),
        (cx - lw + 1.2, 13.5),
        (cx - lw, 10.5),
        (cx - 2.2, 5.5),
    ]
    c.fill_poly(wing_pts, outline)
    inner_pts = [
        (cx, 2.2),
        (cx + 1.6, 6.0),
        (cx + rw - 1.0, 10.6),
        (cx + rw - 1.6, 12.6),
        (cx + 2.0, 11.2),
        (cx, 13.2),
        (cx - 2.0, 11.2),
        (cx - lw + 1.6, 12.6),
        (cx - lw + 1.0, 10.6),
        (cx - 1.6, 6.0),
    ]
    c.fill_poly(inner_pts, hull_dark)

    # Fuselage highlight & wing energy trim
    c.fill_rect(fx + 7, 3, 2, 9, hull_hi)
    c.vline(fx + 6, 6, 10, hull_mid)
    c.vline(fx + 9, 6, 10, hull_mid)
    # Polarity accent stripes on wings
    if bank >= 0:
        c.set(fx + 4, 10, glow_mid)
        c.set(fx + 5, 9, glow_hi)
    if bank <= 0:
        c.set(fx + 11, 10, glow_mid)
        c.set(fx + 10, 9, glow_hi)
    # Center glowing core (exact hitbox visual marker!)
    c.fill_rect(fx + 7, 7, 2, 2, glow_hi)
    if polarity == 0:
        c.set(fx + 7, 7, WHITE_CORE)
    else:
        c.set(fx + 7, 7, GOLD_HI)
    # Twin thruster flames
    c.set(fx + 6, 14, glow_hi)
    c.set(fx + 9, 14, glow_hi)
    c.set(fx + 7, 15, WHITE_CORE if polarity == 0 else GOLD_HI)
    c.set(fx + 8, 15, WHITE_CORE if polarity == 0 else GOLD_HI)


def build_player_sheet() -> Canvas:
    c = Canvas(128, 16, TRANSPARENT)
    # 0..2: WHITE neutral, left, right
    draw_player_ship(c, 0, 0, 0)
    draw_player_ship(c, 16, 0, -1)
    draw_player_ship(c, 32, 0, 1)
    # 3..5: BLACK neutral, left, right
    draw_player_ship(c, 48, 1, 0)
    draw_player_ship(c, 64, 1, -1)
    draw_player_ship(c, 80, 1, 1)
    # 6: Polarity switch ring WHITE
    c.draw_ring(96 + 8.0, 8.0, 7.6, 5.6, CYAN_MID)
    c.draw_ring(96 + 8.0, 8.0, 6.8, 6.0, WHITE_CORE)
    # 7: Polarity switch ring BLACK
    c.draw_ring(112 + 8.0, 8.0, 7.6, 5.6, CRIMSON_MID)
    c.draw_ring(112 + 8.0, 8.0, 6.8, 6.0, GOLD_HI)
    return c


def build_shots_sheet() -> Canvas:
    c = Canvas(64, 16, TRANSPARENT)
    # 0: Twin laser WHITE (2 parallel high-speed bolts in 16x16)
    for bx in (3, 10):
        c.fill_rect(bx, 1, 3, 14, CYAN_MID)
        c.fill_rect(bx + 1, 0, 1, 15, WHITE_CORE)
        c.set(bx, 0, CYAN_HI)
        c.set(bx + 2, 0, CYAN_HI)
    # 1: Twin laser BLACK
    for bx in (19, 26):
        c.fill_rect(bx, 1, 3, 14, CRIMSON_MID)
        c.fill_rect(bx + 1, 0, 1, 15, CRIMSON_HI)
        c.fill_rect(bx + 1, 2, 1, 10, INK_BLACK)
        c.set(bx + 1, 0, GOLD_HI)
    # 2: Shield / Absorb Aura WHITE
    c.draw_ring(32 + 8.0, 8.0, 7.0, 4.5, CYAN_HI)
    c.draw_ring(32 + 8.0, 8.0, 5.2, 4.2, WHITE_CORE)
    # 3: Shield / Absorb Aura BLACK
    c.draw_ring(48 + 8.0, 8.0, 7.0, 4.5, CRIMSON_MID)
    c.draw_ring(48 + 8.0, 8.0, 5.2, 4.2, CRIMSON_HI)
    return c


def build_bullets_sheet() -> Canvas:
    c = Canvas(96, 8, TRANSPARENT)

    # 0: Enemy Orb WHITE (super crisp luminous cyan-white orb)
    c.fill_circle(4.0, 4.0, 3.6, CYAN_DARK)
    c.fill_circle(4.0, 4.0, 2.9, CYAN_MID)
    c.fill_circle(4.0, 4.0, 2.1, CYAN_HI)
    c.fill_rect(3, 3, 2, 2, WHITE_CORE)

    # 1: Enemy Orb BLACK (unmistakable dark obsidian core + blazing crimson-amber halo!)
    c.fill_circle(12.0, 4.0, 3.6, CRIMSON_MID)
    c.fill_circle(12.0, 4.0, 2.8, CRIMSON_HI)
    c.fill_circle(12.0, 4.0, 1.9, INK_BLACK)
    c.set(11, 2, GOLD_HI)

    # 2: Enemy Needle/Diamond WHITE
    c.fill_poly([(20.0, 0.2), (23.2, 4.0), (20.0, 7.8), (16.8, 4.0)], CYAN_MID)
    c.fill_poly([(20.0, 1.4), (22.0, 4.0), (20.0, 6.6), (18.0, 4.0)], WHITE_CORE)

    # 3: Enemy Needle/Diamond BLACK
    c.fill_poly([(28.0, 0.2), (31.2, 4.0), (28.0, 7.8), (24.8, 4.0)], CRIMSON_HI)
    c.fill_poly([(28.0, 1.4), (30.2, 4.0), (28.0, 6.6), (25.8, 4.0)], CRIMSON_MID)
    c.fill_rect(27, 3, 2, 2, INK_BLACK)

    # 4: Enemy Large Pulse Orb WHITE
    c.fill_circle(36.0, 4.0, 3.9, CYAN_MID)
    c.fill_circle(36.0, 4.0, 3.1, CYAN_HI)
    c.fill_circle(36.0, 4.0, 2.1, WHITE_CORE)

    # 5: Enemy Large Pulse Orb BLACK
    c.fill_circle(44.0, 4.0, 3.9, GOLD_HI)
    c.fill_circle(44.0, 4.0, 3.2, CRIMSON_MID)
    c.fill_circle(44.0, 4.0, 2.0, INK_BLACK)

    # 6: Homing Laser Head WHITE
    c.fill_circle(52.0, 4.0, 3.6, CYAN_MID)
    c.fill_circle(52.0, 4.0, 2.4, WHITE_CORE)
    c.hline(49, 54, 4, CYAN_HI)
    c.vline(52, 1, 6, CYAN_HI)

    # 7: Homing Laser Head BLACK
    c.fill_circle(60.0, 4.0, 3.6, CRIMSON_MID)
    c.fill_circle(60.0, 4.0, 2.4, GOLD_HI)
    c.fill_rect(59, 3, 2, 2, INK_BLACK)

    # 8: Homing Trail Spark WHITE
    c.fill_circle(68.0, 4.0, 2.5, CYAN_MID)
    c.fill_rect(67, 3, 2, 2, WHITE_CORE)

    # 9: Homing Trail Spark BLACK
    c.fill_circle(76.0, 4.0, 2.5, CRIMSON_MID)
    c.fill_rect(75, 3, 2, 2, CRIMSON_HI)

    # 10: Absorb Spark WHITE
    c.hline(81, 86, 4, CYAN_HI)
    c.vline(84, 1, 6, CYAN_HI)
    c.fill_rect(83, 3, 2, 2, WHITE_CORE)

    # 11: Absorb Spark BLACK
    c.hline(89, 94, 4, CRIMSON_HI)
    c.vline(92, 1, 6, CRIMSON_HI)
    c.fill_rect(91, 3, 2, 2, GOLD_HI)

    return c


def polarity_palette(pol: int) -> Tuple[RGBA, RGBA, RGBA, RGBA, RGBA, RGBA]:
    if pol == 0:  # WHITE
        return WHITE_CORE, WHITE_STEEL, WHITE_SHADE, CYAN_HI, CYAN_MID, CYAN_DARK
    return OBS_HI, OBS_MID, OBS_DARK, GOLD_HI, CRIMSON_HI, CRIMSON_MID


def build_enemies_16_sheet() -> Canvas:
    c = Canvas(192, 16, TRANSPARENT)

    for pol in (0, 1):
        hi, mid, dark, glow_hi, glow_mid, glow_dark = polarity_palette(pol)
        core = WHITE_CORE if pol == 0 else INK_BLACK

        # 0, 1: Scout Drone (nimble downward arrowhead)
        fx = pol * 16
        c.fill_poly([(fx + 8, 15), (fx + 14, 4), (fx + 8, 1), (fx + 2, 4)], INK_BLACK)
        c.fill_poly([(fx + 8, 13.5), (fx + 12.6, 5), (fx + 8, 2.5), (fx + 3.4, 5)], dark)
        c.fill_poly([(fx + 8, 12), (fx + 11, 5.5), (fx + 8, 4), (fx + 5, 5.5)], mid)
        c.fill_rect(fx + 7, 5, 2, 5, glow_mid)
        c.fill_rect(fx + 7, 6, 2, 2, glow_hi)
        c.set(fx + 8, 7, core)

        # 2, 3: Interceptor (swept twin-fang fighter)
        fx = (2 + pol) * 16
        c.fill_poly([(fx + 1, 2), (fx + 6, 14), (fx + 8, 11), (fx + 10, 14), (fx + 15, 2), (fx + 8, 5)], INK_BLACK)
        c.fill_poly([(fx + 2.5, 3.2), (fx + 6, 12.2), (fx + 8, 9.5), (fx + 10, 12.2), (fx + 13.5, 3.2), (fx + 8, 6)], dark)
        c.fill_rect(fx + 6, 4, 4, 6, hi)
        c.fill_rect(fx + 7, 5, 2, 4, glow_mid)
        c.set(fx + 4, 6, glow_hi)
        c.set(fx + 11, 6, glow_hi)

        # 4, 5: Spinner / Pinwheel turret
        fx = (4 + pol) * 16
        c.fill_circle(fx + 8, 8, 7.2, INK_BLACK)
        c.fill_circle(fx + 8, 8, 6.0, dark)
        for bx, by in [(8, 2), (14, 8), (8, 14), (2, 8)]:
            c.fill_circle(fx + bx, by, 2.2, glow_mid)
        c.fill_circle(fx + 8, 8, 3.6, hi)
        c.fill_circle(fx + 8, 8, 2.0, glow_hi)
        c.fill_rect(fx + 7, 7, 2, 2, core)

        # 6, 7: Turret Pod / Boss Orbiter
        fx = (6 + pol) * 16
        c.fill_circle(fx + 8, 8, 6.8, INK_BLACK)
        c.fill_circle(fx + 8, 8, 5.8, mid)
        c.draw_ring(fx + 8, 8, 5.2, 3.8, glow_mid)
        c.fill_circle(fx + 8, 8, 3.0, dark)
        c.fill_rect(fx + 7, 7, 2, 2, glow_hi)

        # 8, 9: Rival Ace KARASU (reverse-swept elite fighter)
        fx = (8 + pol) * 16
        c.fill_poly([(fx + 8, 15.5), (fx + 15, 7), (fx + 13, 1), (fx + 10, 5), (fx + 8, 1), (fx + 6, 5), (fx + 3, 1), (fx + 1, 7)], INK_BLACK)
        c.fill_poly([(fx + 8, 13.8), (fx + 13.5, 7), (fx + 12, 2.8), (fx + 9.5, 6), (fx + 8, 2.8), (fx + 6.5, 6), (fx + 4, 2.8), (fx + 2.5, 7)], dark)
        c.fill_rect(fx + 7, 4, 2, 8, hi)
        c.vline(fx + 5, 5, 10, glow_mid)
        c.vline(fx + 10, 5, 10, glow_mid)
        c.fill_rect(fx + 7, 7, 2, 3, glow_hi)

        # 10, 11: Shield-Bearer Vanguard (armored hexagonal prow)
        fx = (10 + pol) * 16
        c.fill_poly([(fx + 3, 2), (fx + 13, 2), (fx + 15, 8), (fx + 11, 14), (fx + 5, 14), (fx + 1, 8)], INK_BLACK)
        c.fill_poly([(fx + 4, 3), (fx + 12, 3), (fx + 13.8, 8), (fx + 10.5, 13), (fx + 5.5, 13), (fx + 2.2, 8)], mid)
        c.hline(fx + 4, fx + 11, 12, glow_hi)
        c.hline(fx + 5, fx + 10, 11, glow_mid)
        c.fill_rect(fx + 6, 5, 4, 4, dark)
        c.fill_rect(fx + 7, 6, 2, 2, glow_hi)

    return c


def build_enemies_32_sheet() -> Canvas:
    c = Canvas(320, 32, TRANSPARENT)

    for pol in (0, 1):
        hi, mid, dark, glow_hi, glow_mid, glow_dark = polarity_palette(pol)
        core = WHITE_CORE if pol == 0 else INK_BLACK

        # 0, 1: Heavy Frigate / Barrier Cruiser
        fx = pol * 32
        c.fill_poly([(fx + 2, 6), (fx + 30, 6), (fx + 28, 22), (fx + 22, 29), (fx + 10, 29), (fx + 4, 22)], INK_BLACK)
        c.fill_poly([(fx + 4, 8), (fx + 28, 8), (fx + 26, 21), (fx + 21, 27), (fx + 11, 27), (fx + 6, 21)], dark)
        c.fill_rect(fx + 8, 9, 16, 15, mid)
        c.fill_rect(fx + 11, 10, 10, 11, hi)
        # Twin cannons
        c.fill_rect(fx + 5, 22, 4, 8, mid)
        c.fill_rect(fx + 23, 22, 4, 8, mid)
        c.fill_rect(fx + 6, 27, 2, 3, glow_hi)
        c.fill_rect(fx + 24, 27, 2, 3, glow_hi)
        # Central energy core
        c.fill_circle(fx + 16, 16, 4.5, glow_mid)
        c.fill_circle(fx + 16, 16, 2.5, glow_hi)
        c.fill_rect(fx + 15, 15, 2, 2, core)

        # 2, 3: Mid-Boss Gunship Core (ASUKA / BUPPOU)
        fx = (2 + pol) * 32
        c.fill_poly([(fx + 1, 10), (fx + 10, 2), (fx + 22, 2), (fx + 31, 10), (fx + 29, 25), (fx + 16, 30), (fx + 3, 25)], INK_BLACK)
        c.fill_poly([(fx + 3, 11), (fx + 11, 4), (fx + 21, 4), (fx + 29, 11), (fx + 27, 23), (fx + 16, 28), (fx + 5, 23)], dark)
        c.fill_rect(fx + 7, 7, 18, 16, mid)
        c.fill_rect(fx + 10, 9, 12, 12, hi)
        c.hline(fx + 4, fx + 27, 15, glow_mid)
        c.fill_circle(fx + 16, 16, 5.2, glow_dark)
        c.fill_circle(fx + 16, 16, 3.6, glow_hi)
        c.fill_rect(fx + 15, 15, 2, 2, core)

        # 4, 5: Boss 1 EBIOS (Winged Sky Fortress Core)
        fx = (4 + pol) * 32
        c.fill_poly([(fx + 16, 1), (fx + 31, 12), (fx + 27, 28), (fx + 16, 31), (fx + 5, 28), (fx + 1, 12)], INK_BLACK)
        c.fill_poly([(fx + 16, 3), (fx + 29, 13), (fx + 25, 26), (fx + 16, 29), (fx + 7, 26), (fx + 3, 13)], dark)
        # Mechanical armored wing plates
        c.fill_poly([(fx + 5, 13), (fx + 13, 6), (fx + 13, 24), (fx + 7, 24)], mid)
        c.fill_poly([(fx + 27, 13), (fx + 19, 6), (fx + 19, 24), (fx + 25, 24)], mid)
        c.vline(fx + 8, 12, 23, glow_mid)
        c.vline(fx + 23, 12, 23, glow_mid)
        # Central eye core
        c.fill_circle(fx + 16, 16, 6.2, hi)
        c.fill_circle(fx + 16, 16, 4.5, glow_mid)
        c.fill_circle(fx + 16, 16, 2.8, glow_hi)
        c.fill_rect(fx + 15, 15, 2, 2, core)

        # 6, 7: Boss 2 BUTSU (Octagonal Armored Reactor)
        fx = (6 + pol) * 32
        c.fill_circle(fx + 16, 16, 15.0, INK_BLACK)
        c.fill_circle(fx + 16, 16, 13.5, dark)
        c.draw_ring(fx + 16, 16, 12.2, 9.2, mid)
        for bx, by in [(16, 4), (28, 16), (16, 28), (4, 16), (8, 8), (24, 8), (24, 24), (8, 24)]:
            c.fill_rect(fx + bx - 1, by - 1, 3, 3, glow_mid)
        c.fill_circle(fx + 16, 16, 7.6, hi)
        c.fill_circle(fx + 16, 16, 5.4, glow_mid)
        c.fill_circle(fx + 16, 16, 3.2, glow_hi)
        c.fill_rect(fx + 15, 15, 2, 2, core)

        # 8, 9: Final Boss THE STONE-LIKE (Sacred Geometry Monolith)
        fx = (8 + pol) * 32
        c.fill_poly([(fx + 16, 0.5), (fx + 31.5, 16), (fx + 16, 31.5), (fx + 0.5, 16)], INK_BLACK)
        c.fill_poly([(fx + 16, 2.5), (fx + 29.5, 16), (fx + 16, 29.5), (fx + 2.5, 16)], dark)
        c.fill_poly([(fx + 16, 5), (fx + 27, 16), (fx + 16, 27), (fx + 5, 16)], mid)
        # Gold sacred geometry inlays
        c.rect_outline(fx + 9, 9, 14, 14, GOLD_HI)
        c.fill_poly([(fx + 16, 8), (fx + 24, 16), (fx + 16, 24), (fx + 8, 16)], glow_dark)
        c.fill_circle(fx + 16, 16, 5.0, glow_mid)
        c.fill_circle(fx + 16, 16, 3.0, glow_hi)
        c.fill_rect(fx + 15, 15, 2, 2, core)

    return c


def build_fx_16_sheet() -> Canvas:
    c = Canvas(128, 16, TRANSPARENT)
    for pol in (0, 1):
        outer = CYAN_MID if pol == 0 else CRIMSON_MID
        mid = CYAN_HI if pol == 0 else CRIMSON_HI
        hot = WHITE_CORE if pol == 0 else GOLD_HI
        base = pol * 64

        # Frame 0: Bright core flash
        c.fill_circle(base + 8, 8, 5.8, outer)
        c.fill_circle(base + 8, 8, 4.0, mid)
        c.fill_circle(base + 8, 8, 2.2, hot)

        # Frame 1: Expanding shockwave ring + starburst
        c.draw_ring(base + 24, 8, 7.2, 4.2, outer)
        c.draw_ring(base + 24, 8, 5.8, 4.6, hot)
        c.hline(base + 17, base + 30, 8, mid)
        c.vline(base + 24, 1, 14, mid)

        # Frame 2: Fragmenting shards
        c.draw_ring(base + 40, 8, 7.6, 6.2, outer)
        for dx, dy in [(-5, -4), (4, -5), (5, 4), (-4, 5), (0, -6), (6, 0), (0, 6), (-6, 0)]:
            c.fill_rect(base + 40 + dx, 8 + dy, 2, 2, mid)
        c.fill_rect(base + 39, 7, 2, 2, hot)

        # Frame 3: Dissipating embers
        for dx, dy in [(-6, -5), (5, -6), (6, 5), (-5, 6), (-2, -7), (7, 1), (1, 7), (-7, -1)]:
            c.set(base + 56 + dx, 8 + dy, outer)
            c.set(base + 56 + dx // 2, 8 + dy // 2, mid)

    return c


def build_badges_sheet() -> Canvas:
    c = Canvas(192, 16, TRANSPARENT)
    specs = [
        ("CHAIN", CYAN_HI, CYAN_DARK, GOLD_HI),
        ("MAX!", GOLD_HI, CRIMSON_DARK, WHITE_CORE),
        ("FULL!", CYAN_HI, PANEL_HI, WHITE_CORE),
        ("1-UP!", GOLD_HI, CYAN_DARK, WHITE_CORE),
        ("BREAK", CRIMSON_HI, CRIMSON_DARK, GOLD_HI),
        ("CLEAR", GOLD_HI, PANEL_HI, CYAN_HI),
    ]
    for i, (label, border, fill, txt_col) in enumerate(specs):
        fx = i * 32
        c.fill_rect(fx + 1, 2, 30, 12, INK_BLACK)
        c.fill_rect(fx + 2, 3, 28, 10, fill)
        c.rect_outline(fx + 2, 3, 28, 10, border)
        tx = fx + (32 - len(label) * 5) // 2
        for j, ch in enumerate(label):
            rows = FONT_5X7.get(ch, FONT_5X7[" "])
            for r, row in enumerate(rows):
                for k, bit in enumerate(row):
                    if bit == "#":
                        # Compact 4x6 fit
                        if k < 5:
                            c.set(tx + j * 5 + k, 5 + r, txt_col)
    return c


# =============================================================================
# 4. 18157 Hz Mono PCM Shmup Audio Synthesizer (4 Driving BGM + 10 Crisp SFX)
# =============================================================================

def note_freq(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def osc_pulse(phase: float, duty: float = 0.25) -> float:
    frac = phase - math.floor(phase)
    return 1.0 if frac < duty else -1.0


def osc_saw(phase: float) -> float:
    frac = phase - math.floor(phase)
    return 2.0 * frac - 1.0


def osc_triangle(phase: float) -> float:
    frac = phase - math.floor(phase)
    return 4.0 * abs(frac - 0.5) - 1.0


def osc_sine(phase: float) -> float:
    return math.sin(2.0 * math.pi * phase)


def write_wav(path: str, samples: Sequence[float]) -> None:
    peak = max((abs(s) for s in samples), default=1.0)
    scale = 0.86 / max(peak, 0.86)
    pcm = bytearray()
    for s in samples:
        v = max(-1.0, min(1.0, s * scale))
        pcm.extend(struct.pack("<h", int(round(v * 32767.0))))
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(pcm))


def render_shmup_track(
    bpm: float,
    melody: Sequence[Tuple[int, float]],
    bass: Sequence[Tuple[int, float]],
    arp: Sequence[Tuple[List[int], float]],
    lead_duty: float = 0.25,
) -> List[float]:
    sec_per_beat = 60.0 / bpm
    total_beats = sum(d for _, d in melody)
    total_samples = int(round(total_beats * sec_per_beat * SAMPLE_RATE))
    buf = [0.0] * total_samples

    # 1. Heroic lead pulse synth
    t_beat = 0.0
    for midi, dur in melody:
        start = int(round(t_beat * sec_per_beat * SAMPLE_RATE))
        end = int(round((t_beat + dur) * sec_per_beat * SAMPLE_RATE))
        length = end - start
        if midi > 0 and length > 0:
            freq = note_freq(midi)
            phase = 0.0
            for i in range(length):
                idx = start + i
                if idx >= total_samples:
                    break
                t = i / SAMPLE_RATE
                rel = i / length
                vib = 1.0 + (0.004 * math.sin(2.0 * math.pi * 6.0 * t) if t > 0.10 else 0.0)
                phase += (freq * vib) / SAMPLE_RATE
                env = min(1.0, t / 0.008) * (1.0 - 0.35 * rel)
                if rel > 0.88:
                    env *= (1.0 - rel) / 0.12
                buf[idx] += 0.28 * env * osc_pulse(phase, lead_duty)
        t_beat += dur

    # 2. Driving 8th-note octave bassline
    t_beat = 0.0
    for midi, dur in bass:
        start = int(round(t_beat * sec_per_beat * SAMPLE_RATE))
        end = int(round((t_beat + dur) * sec_per_beat * SAMPLE_RATE))
        length = end - start
        if midi > 0 and length > 0:
            freq = note_freq(midi)
            phase = 0.0
            for i in range(length):
                idx = start + i
                if idx >= total_samples:
                    break
                t = i / SAMPLE_RATE
                rel = i / length
                phase += freq / SAMPLE_RATE
                env = min(1.0, t / 0.005) * max(0.25, 1.0 - 0.65 * rel)
                if rel > 0.85:
                    env *= (1.0 - rel) / 0.15
                buf[idx] += 0.26 * env * (0.65 * osc_saw(phase) + 0.35 * osc_triangle(phase))
        t_beat += dur

    # 3. Crisp 16th-note arcade chiptune arpeggio
    t_beat = 0.0
    step_beats = 0.25
    for chord, dur in arp:
        steps = max(1, int(round(dur / step_beats)))
        for s in range(steps):
            sb = t_beat + s * step_beats
            start = int(round(sb * sec_per_beat * SAMPLE_RATE))
            end = int(round((sb + step_beats) * sec_per_beat * SAMPLE_RATE))
            length = end - start
            midi = chord[s % len(chord)]
            freq = note_freq(midi)
            phase = 0.0
            for i in range(length):
                idx = start + i
                if idx >= total_samples:
                    break
                rel = i / max(1, length)
                phase += freq / SAMPLE_RATE
                env = (1.0 - rel) ** 1.3
                buf[idx] += 0.14 * env * osc_triangle(phase)
        t_beat += dur

    # 4. Crisp synthesized arcade kick & snare pulse on the beat
    num_half_beats = int(round(total_beats * 2.0))
    noise_seed = 0x51A7_BEEF
    for hb in range(num_half_beats):
        start = int(round(hb * 0.5 * sec_per_beat * SAMPLE_RATE))
        is_kick = (hb % 2 == 0)
        is_snare = (hb % 4 == 2)
        if is_kick:
            dur_s = int(0.065 * SAMPLE_RATE)
            phase = 0.0
            for i in range(dur_s):
                idx = start + i
                if idx >= total_samples:
                    break
                rel = i / dur_s
                f = 135.0 * ((1.0 - rel) ** 2.2) + 42.0
                phase += f / SAMPLE_RATE
                buf[idx] += 0.22 * (1.0 - rel) * osc_sine(phase)
        if is_snare:
            dur_s = int(0.055 * SAMPLE_RATE)
            for i in range(dur_s):
                idx = start + i
                if idx >= total_samples:
                    break
                noise_seed = (noise_seed * 1664525 + 1013904223) & 0xFFFFFFFF
                n = ((noise_seed >> 16) / 32768.0) - 1.0
                rel = i / dur_s
                buf[idx] += 0.12 * ((1.0 - rel) ** 1.8) * n

    # Seamless micro-fade at loop edges
    fade = min(64, total_samples // 16)
    for i in range(fade):
        w = i / fade
        buf[i] *= w
        buf[total_samples - 1 - i] *= w
    return buf


def synth_sweep(
    dur: float,
    f0: float,
    f1: float,
    wave_fn,
    noise_mix: float = 0.0,
    exp_curve: float = 1.0,
) -> List[float]:
    n = int(round(dur * SAMPLE_RATE))
    buf = [0.0] * n
    phase = 0.0
    seed = 0x1337_C0DE
    for i in range(n):
        rel = i / max(1, n - 1)
        f = f0 + (f1 - f0) * (rel ** exp_curve)
        phase += f / SAMPLE_RATE
        env = min(1.0, i / max(1, int(0.003 * SAMPLE_RATE))) * ((1.0 - rel) ** 1.4)
        tone = wave_fn(phase)
        if noise_mix > 0.0:
            seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF
            nz = ((seed >> 16) / 32768.0) - 1.0
            tone = (1.0 - noise_mix) * tone + noise_mix * nz
        buf[i] = 0.85 * env * tone
    return buf


def synth_arp_sfx(notes: Sequence[int], step_dur: float, tail_dur: float, duty: float = 0.25) -> List[float]:
    total = int(round((len(notes) * step_dur + tail_dur) * SAMPLE_RATE))
    buf = [0.0] * total
    for k, midi in enumerate(notes):
        start = int(round(k * step_dur * SAMPLE_RATE))
        length = int(round((step_dur + tail_dur) * SAMPLE_RATE))
        freq = note_freq(midi)
        phase = 0.0
        for i in range(length):
            idx = start + i
            if idx >= total:
                break
            rel = i / max(1, length)
            phase += freq / SAMPLE_RATE
            env = min(1.0, i / max(1, int(0.003 * SAMPLE_RATE))) * ((1.0 - rel) ** 1.5)
            buf[idx] += 0.42 * env * osc_pulse(phase, duty)
    return buf


def build_all_audio() -> None:
    # Track 0: IDEAL (Ch. 1 — Heroic driving D-minor aerial anthem, 138 BPM)
    mel0 = [
        (74, 1.0), (77, 0.5), (81, 0.5), (86, 1.5), (84, 0.5),
        (81, 1.0), (79, 0.5), (77, 0.5), (76, 1.5), (74, 0.5),
        (77, 1.0), (81, 0.5), (84, 0.5), (88, 1.5), (86, 0.5),
        (84, 0.5), (81, 0.5), (79, 0.5), (77, 0.5), (76, 2.0),
        (74, 0.5), (76, 0.5), (77, 0.5), (81, 0.5), (86, 1.0), (88, 1.0),
        (89, 1.0), (88, 0.5), (86, 0.5), (84, 1.0), (81, 1.0),
        (79, 0.5), (81, 0.5), (82, 1.0), (81, 0.5), (79, 0.5), (77, 1.0),
        (76, 1.0), (79, 0.5), (76, 0.5), (74, 2.0),
    ]
    bass0 = [
        (50, 0.5), (62, 0.5), (50, 0.5), (62, 0.5), (50, 0.5), (62, 0.5), (50, 0.5), (57, 0.5),
        (46, 0.5), (58, 0.5), (46, 0.5), (58, 0.5), (48, 0.5), (60, 0.5), (48, 0.5), (55, 0.5),
        (53, 0.5), (65, 0.5), (53, 0.5), (65, 0.5), (48, 0.5), (60, 0.5), (48, 0.5), (55, 0.5),
        (46, 0.5), (58, 0.5), (48, 0.5), (60, 0.5), (45, 0.5), (57, 0.5), (45, 0.5), (52, 0.5),
        (50, 0.5), (62, 0.5), (50, 0.5), (62, 0.5), (53, 0.5), (65, 0.5), (53, 0.5), (60, 0.5),
        (46, 0.5), (58, 0.5), (46, 0.5), (58, 0.5), (48, 0.5), (60, 0.5), (48, 0.5), (55, 0.5),
        (43, 0.5), (55, 0.5), (46, 0.5), (58, 0.5), (48, 0.5), (60, 0.5), (53, 0.5), (65, 0.5),
        (45, 0.5), (57, 0.5), (45, 0.5), (57, 0.5), (50, 1.0), (50, 1.0),
    ]
    arp0 = [
        ([62, 65, 69, 74], 4.0), ([58, 62, 65, 70], 2.0), ([60, 64, 67, 72], 2.0),
        ([65, 69, 72, 77], 2.0), ([60, 64, 67, 72], 2.0), ([58, 62, 65, 70], 2.0), ([57, 61, 64, 69], 2.0),
        ([62, 65, 69, 74], 2.0), ([65, 69, 72, 77], 2.0), ([58, 62, 65, 70], 2.0), ([60, 64, 67, 72], 2.0),
        ([55, 58, 62, 67], 2.0), ([60, 64, 67, 72], 2.0), ([57, 61, 64, 69], 2.0), ([62, 65, 69, 74], 2.0),
    ]
    write_wav(os.path.join(ASSETS_DIR, "bgm_ideal.wav"), render_shmup_track(138, mel0, bass0, arp0, 0.25))

    # Track 1: TRIAL (Ch. 2 — Relentless A-minor industrial assault, 144 BPM)
    mel1 = [
        (81, 0.5), (0, 0.5), (81, 0.5), (84, 0.5), (83, 1.0), (79, 1.0),
        (76, 0.5), (79, 0.5), (81, 1.0), (76, 1.5), (0, 0.5),
        (77, 0.5), (81, 0.5), (84, 0.5), (88, 0.5), (86, 1.0), (83, 1.0),
        (81, 0.5), (79, 0.5), (76, 0.5), (79, 0.5), (81, 2.0),
        (88, 0.5), (86, 0.5), (84, 0.5), (83, 0.5), (81, 1.0), (84, 1.0),
        (83, 0.5), (81, 0.5), (79, 0.5), (76, 0.5), (79, 1.5), (0, 0.5),
        (77, 1.0), (79, 1.0), (81, 0.5), (83, 0.5), (84, 1.0),
        (83, 1.0), (79, 1.0), (81, 2.0),
    ]
    bass1 = [
        (45, 0.5), (45, 0.5), (57, 0.5), (45, 0.5), (43, 0.5), (43, 0.5), (55, 0.5), (43, 0.5),
        (40, 0.5), (40, 0.5), (52, 0.5), (40, 0.5), (45, 0.5), (52, 0.5), (48, 0.5), (45, 0.5),
        (41, 0.5), (41, 0.5), (53, 0.5), (41, 0.5), (43, 0.5), (43, 0.5), (55, 0.5), (43, 0.5),
        (45, 0.5), (57, 0.5), (48, 0.5), (55, 0.5), (45, 1.0), (45, 1.0),
        (48, 0.5), (48, 0.5), (60, 0.5), (48, 0.5), (45, 0.5), (45, 0.5), (57, 0.5), (45, 0.5),
        (43, 0.5), (43, 0.5), (55, 0.5), (43, 0.5), (40, 0.5), (52, 0.5), (47, 0.5), (43, 0.5),
        (41, 0.5), (53, 0.5), (43, 0.5), (55, 0.5), (45, 0.5), (57, 0.5), (48, 0.5), (60, 0.5),
        (47, 0.5), (59, 0.5), (40, 0.5), (52, 0.5), (45, 1.0), (45, 1.0),
    ]
    arp1 = [
        ([57, 60, 64, 69], 2.0), ([55, 59, 62, 67], 2.0),
        ([52, 55, 59, 64], 2.0), ([57, 60, 64, 69], 2.0),
        ([53, 57, 60, 65], 2.0), ([55, 59, 62, 67], 2.0),
        ([57, 60, 64, 69], 4.0),
        ([60, 64, 67, 72], 2.0), ([57, 60, 64, 69], 2.0),
        ([55, 59, 62, 67], 2.0), ([52, 56, 59, 64], 2.0),
        ([53, 57, 60, 65], 2.0), ([57, 60, 64, 69], 2.0),
        ([52, 56, 59, 64], 2.0), ([57, 60, 64, 69], 2.0),
    ]
    write_wav(os.path.join(ASSETS_DIR, "bgm_trial.wav"), render_shmup_track(144, mel1, bass1, arp1, 0.125))

    # Track 2: FAITH (Ch. 3 — Transcendent urgent E-minor climax, 148 BPM)
    mel2 = [
        (76, 0.5), (79, 0.5), (83, 1.0), (88, 1.0), (86, 0.5), (83, 0.5),
        (84, 1.0), (83, 0.5), (81, 0.5), (79, 1.5), (78, 0.5),
        (76, 0.5), (79, 0.5), (83, 0.5), (86, 0.5), (91, 1.5), (88, 0.5),
        (86, 1.0), (83, 0.5), (81, 0.5), (83, 2.0),
        (88, 1.0), (86, 0.5), (84, 0.5), (83, 1.0), (79, 1.0),
        (81, 0.5), (83, 0.5), (84, 1.0), (83, 1.0), (78, 1.0),
        (79, 0.5), (81, 0.5), (83, 0.5), (86, 0.5), (88, 1.0), (86, 1.0),
        (83, 0.5), (81, 0.5), (78, 1.0), (76, 2.0),
    ]
    bass2 = [
        (52, 0.5), (64, 0.5), (52, 0.5), (64, 0.5), (52, 0.5), (64, 0.5), (50, 0.5), (62, 0.5),
        (48, 0.5), (60, 0.5), (48, 0.5), (60, 0.5), (47, 0.5), (59, 0.5), (47, 0.5), (54, 0.5),
        (52, 0.5), (64, 0.5), (52, 0.5), (64, 0.5), (55, 0.5), (67, 0.5), (55, 0.5), (62, 0.5),
        (50, 0.5), (62, 0.5), (50, 0.5), (62, 0.5), (47, 0.5), (59, 0.5), (47, 0.5), (59, 0.5),
        (48, 0.5), (60, 0.5), (50, 0.5), (62, 0.5), (52, 0.5), (64, 0.5), (52, 0.5), (59, 0.5),
        (45, 0.5), (57, 0.5), (48, 0.5), (60, 0.5), (47, 0.5), (59, 0.5), (47, 0.5), (54, 0.5),
        (48, 0.5), (60, 0.5), (50, 0.5), (62, 0.5), (52, 0.5), (64, 0.5), (50, 0.5), (62, 0.5),
        (47, 0.5), (59, 0.5), (47, 0.5), (54, 0.5), (52, 1.0), (52, 1.0),
    ]
    arp2 = [
        ([64, 67, 71, 76], 4.0), ([60, 64, 67, 72], 2.0), ([59, 63, 66, 71], 2.0),
        ([64, 67, 71, 76], 2.0), ([67, 71, 74, 79], 2.0), ([62, 66, 69, 74], 2.0), ([59, 63, 66, 71], 2.0),
        ([60, 64, 67, 72], 2.0), ([64, 67, 71, 76], 2.0), ([57, 60, 64, 69], 2.0), ([59, 63, 66, 71], 2.0),
        ([60, 64, 67, 72], 2.0), ([64, 67, 71, 76], 2.0), ([59, 63, 66, 71], 2.0), ([64, 67, 71, 76], 2.0),
    ]
    write_wav(os.path.join(ASSETS_DIR, "bgm_faith.wav"), render_shmup_track(148, mel2, bass2, arp2, 0.50))

    # Track 3: BUTSU (Boss Theme — Intense pulsing C-minor battle anthem, 152 BPM)
    mel3 = [
        (72, 0.5), (75, 0.5), (79, 0.5), (75, 0.5), (80, 1.0), (79, 1.0),
        (77, 0.5), (75, 0.5), (74, 0.5), (75, 0.5), (79, 1.5), (0, 0.5),
        (84, 0.5), (83, 0.5), (80, 0.5), (79, 0.5), (80, 1.0), (75, 1.0),
        (74, 0.5), (75, 0.5), (77, 0.5), (74, 0.5), (72, 2.0),
    ]
    bass3 = [
        (48, 0.5), (48, 0.5), (60, 0.5), (48, 0.5), (44, 0.5), (44, 0.5), (56, 0.5), (44, 0.5),
        (46, 0.5), (46, 0.5), (58, 0.5), (46, 0.5), (43, 0.5), (43, 0.5), (55, 0.5), (43, 0.5),
        (48, 0.5), (48, 0.5), (60, 0.5), (48, 0.5), (44, 0.5), (44, 0.5), (56, 0.5), (44, 0.5),
        (43, 0.5), (55, 0.5), (47, 0.5), (55, 0.5), (48, 1.0), (48, 1.0),
    ]
    arp3 = [
        ([60, 63, 67, 72], 2.0), ([56, 60, 63, 68], 2.0),
        ([58, 62, 65, 70], 2.0), ([55, 59, 62, 67], 2.0),
        ([60, 63, 67, 72], 2.0), ([56, 60, 63, 68], 2.0),
        ([55, 59, 62, 67], 2.0), ([60, 63, 67, 72], 2.0),
    ]
    write_wav(os.path.join(ASSETS_DIR, "bgm_boss.wav"), render_shmup_track(152, mel3, bass3, arp3, 0.25))

    # 10 Crisp Combat SFX (phase-clean, non-fatiguing)
    write_wav(os.path.join(ASSETS_DIR, "sfx_pol_white.wav"), synth_sweep(0.065, 520.0, 1280.0, lambda p: osc_pulse(p, 0.25), 0.0, 0.7))
    write_wav(os.path.join(ASSETS_DIR, "sfx_pol_black.wav"), synth_sweep(0.070, 740.0, 260.0, osc_triangle, 0.05, 0.8))
    write_wav(os.path.join(ASSETS_DIR, "sfx_shot.wav"), synth_sweep(0.032, 1100.0, 420.0, lambda p: osc_pulse(p, 0.125), 0.0, 1.1))
    write_wav(os.path.join(ASSETS_DIR, "sfx_absorb.wav"), synth_arp_sfx([86, 93], 0.018, 0.045, 0.50))
    write_wav(os.path.join(ASSETS_DIR, "sfx_homing.wav"), synth_sweep(0.180, 340.0, 1520.0, osc_saw, 0.08, 0.65))
    write_wav(os.path.join(ASSETS_DIR, "sfx_hit.wav"), synth_sweep(0.036, 460.0, 190.0, osc_triangle, 0.30, 1.0))
    write_wav(os.path.join(ASSETS_DIR, "sfx_explode.wav"), synth_sweep(0.165, 240.0, 48.0, osc_saw, 0.68, 0.7))
    write_wav(os.path.join(ASSETS_DIR, "sfx_chain.wav"), synth_arp_sfx([74, 78, 81, 86], 0.030, 0.110, 0.25))
    write_wav(os.path.join(ASSETS_DIR, "sfx_player_hit.wav"), synth_sweep(0.280, 320.0, 38.0, osc_saw, 0.72, 0.6))
    write_wav(os.path.join(ASSETS_DIR, "sfx_warning.wav"), synth_arp_sfx([79, 74, 79, 74], 0.085, 0.120, 0.25))


def main() -> int:
    os.makedirs(ASSETS_DIR, exist_ok=True)

    bg_tiles = build_bg_tiles()
    max_bg = verify_4bpp_tiles(bg_tiles, "bg_tiles.png", bg_key=KEY_BG)
    bg_tiles.write_png(os.path.join(ASSETS_DIR, "bg_tiles.png"))

    title_bg = build_title_bg()
    max_title = verify_4bpp_tiles(title_bg, "title_bg.png", bg_key=KEY_BG)
    title_bg.write_png(os.path.join(ASSETS_DIR, "title_bg.png"))

    player = build_player_sheet()
    m_pl = verify_sprite_frames(player, 16, 16, "spr_player.png")
    player.write_png(os.path.join(ASSETS_DIR, "spr_player.png"))

    shots = build_shots_sheet()
    m_sh = verify_sprite_frames(shots, 16, 16, "spr_shots.png")
    shots.write_png(os.path.join(ASSETS_DIR, "spr_shots.png"))

    bullets = build_bullets_sheet()
    m_bu = verify_sprite_frames(bullets, 8, 8, "spr_bullets.png")
    bullets.write_png(os.path.join(ASSETS_DIR, "spr_bullets.png"))

    en16 = build_enemies_16_sheet()
    m_e16 = verify_sprite_frames(en16, 16, 16, "spr_enemies_16.png")
    en16.write_png(os.path.join(ASSETS_DIR, "spr_enemies_16.png"))

    en32 = build_enemies_32_sheet()
    m_e32 = verify_sprite_frames(en32, 32, 32, "spr_enemies_32.png")
    en32.write_png(os.path.join(ASSETS_DIR, "spr_enemies_32.png"))

    fx16 = build_fx_16_sheet()
    m_fx = verify_sprite_frames(fx16, 16, 16, "spr_fx_16.png")
    fx16.write_png(os.path.join(ASSETS_DIR, "spr_fx_16.png"))

    badges = build_badges_sheet()
    m_bg = verify_sprite_frames(badges, 32, 16, "spr_badges.png")
    badges.write_png(os.path.join(ASSETS_DIR, "spr_badges.png"))

    build_all_audio()

    print(
        f"Generated all POLAR WING GBA assets in {ASSETS_DIR}\n"
        f"  4bpp max opaque colors: bg_tiles={max_bg}, title_bg={max_title}, "
        f"player={m_pl}, shots={m_sh}, bullets={m_bu}, en16={m_e16}, en32={m_e32}, fx={m_fx}, badges={m_bg}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
