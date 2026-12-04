#!/usr/bin/env python3
"""
Asset generator for POLAR WING (2D Dual-Polarity Vertical Shoot-'Em-Up).
Zero external dependencies: runs with stock /usr/bin/python3 (stdlib only).

Generates:
  - polar_gba/assets/bg_tiles.png       (256x160, 32x20 tiles, 4bpp GBA palette safe)
  - polar_gba/assets/title_bg.png       (240x160, 30x20 tiles, 4bpp GBA palette safe)
  - polar_gba/assets/spr_player.png     (160x16, 10 frames of 16x16: White/Black ship + bank + ring + max halo)
  - polar_gba/assets/spr_shots.png      (64x16,   4 frames of 16x16: Twin laser + muzzle aura)
  - polar_gba/assets/spr_bullets.png    (96x8,   12 frames of 8x8: Orbs, needles, homing, sparks)
  - polar_gba/assets/spr_enemies_16.png (192x16, 12 frames of 16x16: Scouts..Vanguards)
  - polar_gba/assets/spr_enemies_32.png (320x32, 10 frames of 32x32: Cruisers & 3 Chapter Bosses)
  - polar_gba/assets/spr_fx_16.png      (128x16,  8 frames of 16x16: White/Black explosions)
  - polar_gba/assets/spr_badges.png     (192x16,  6 frames of 32x16: Arcade popup badges)
  - polar_gba/assets/bgm_*.wav          (4 driving 16-bit shmup tracks, 18157 Hz mono PCM)
  - polar_gba/assets/sfx_*.wav          (11 crisp combat SFX, 18157 Hz mono PCM)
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
# Crisp 5x7 (+1px descender) Arcade Bitmap Font (ASCII 32..=126)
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
    "`": [".#...", "..#..", ".....", ".....", ".....", ".....", "....."],
    "a": [".....", ".....", ".###.", "....#", ".####", "#...#", ".####"],
    "b": ["#....", "#....", "####.", "#...#", "#...#", "#...#", "####."],
    "c": [".....", ".....", ".###.", "#...#", "#....", "#...#", ".###."],
    "d": ["....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"],
    "e": [".....", ".....", ".###.", "#...#", "#####", "#....", ".###."],
    "f": ["..##.", ".#...", ".#...", "####.", ".#...", ".#...", ".#..."],
    "g": [".....", ".....", ".####", "#...#", "#...#", ".####", "....#", ".###."],
    "h": ["#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"],
    "i": ["..#..", ".....", ".##..", "..#..", "..#..", "..#..", ".###."],
    "j": ["...#.", ".....", "..##.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "k": ["#....", "#....", "#..#.", "#.#..", "##...", "#.#..", "#..#."],
    "l": [".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "m": [".....", ".....", "##.##", "#.#.#", "#.#.#", "#.#.#", "#...#"],
    "n": [".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"],
    "o": [".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."],
    "p": [".....", ".....", "####.", "#...#", "#...#", "####.", "#....", "#...."],
    "q": [".....", ".....", ".####", "#...#", "#...#", ".####", "....#", "....#"],
    "r": [".....", ".....", ".#.##", ".##..", ".#...", ".#...", ".#..."],
    "s": [".....", ".....", ".####", "#....", ".###.", "....#", "####."],
    "t": [".#...", ".#...", "####.", ".#...", ".#...", ".#...", "..##."],
    "u": [".....", ".....", "#...#", "#...#", "#...#", "#...#", ".####"],
    "v": [".....", ".....", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "w": [".....", ".....", "#...#", "#...#", "#.#.#", "#.#.#", ".#.#."],
    "x": [".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"],
    "y": [".....", ".....", "#...#", "#...#", "#...#", ".####", "....#", ".###."],
    "z": [".....", ".....", "#####", "...#.", "..#..", ".#...", "#####"],
    "{": ["..##.", ".#...", ".#...", "##...", ".#...", ".#...", "..##."],
    "|": ["..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "}": [".##..", "...#.", "...#.", "...##", "...#.", "...#.", ".##.."],
    "~": [".....", ".....", ".##.#", "#..#.", ".....", ".....", "....."],
}


def draw_tile_glyph(canvas: Canvas, tile_idx: int, ch: str, fg: RGBA, shadow: RGBA) -> None:
    tx = (tile_idx % 32) * 8
    ty = (tile_idx // 32) * 8
    canvas.fill_rect(tx, ty, 8, 8, PANEL_DARK)
    rows = FONT_5X7.get(ch, FONT_5X7[" "])
    for r, row in enumerate(rows):
        if 1 + r >= 8:
            continue
        for c, bit in enumerate(row):
            if bit == "#":
                canvas.set(tx + 2 + c, ty + 1 + r, shadow)
                canvas.set(tx + 1 + c, ty + 1 + r, shadow)
    for r, row in enumerate(rows):
        if r >= 8:
            continue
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
# 1. Background Tileset (`bg_tiles.png`: 256x160 = 32x20 tiles)
# =============================================================================

def build_bg_tiles() -> Canvas:
    c = Canvas(256, 160, KEY_BG)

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
        # White energy bar (recessed INK_BLACK track for crisp empty/fill contrast)
        ox, oy = tile_origin(32 + step)
        c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
        c.hline(ox, ox + 7, oy + 1, STEEL_LIGHT)
        c.hline(ox, ox + 7, oy + 6, PANEL_HI)
        c.fill_rect(ox, oy + 2, 8, 4, INK_BLACK)
        if step > 0:
            c.fill_rect(ox, oy + 2, step, 4, CYAN_MID)
            c.fill_rect(ox, oy + 2, step, 2, CYAN_HI)
            c.hline(ox, ox + step - 1, oy + 2, WHITE_CORE)

        # Black energy bar
        ox, oy = tile_origin(41 + step)
        c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
        c.hline(ox, ox + 7, oy + 1, STEEL_LIGHT)
        c.hline(ox, ox + 7, oy + 6, PANEL_HI)
        c.fill_rect(ox, oy + 2, 8, 4, INK_BLACK)
        if step > 0:
            c.fill_rect(ox, oy + 2, step, 4, CRIMSON_MID)
            c.fill_rect(ox, oy + 2, step, 2, CRIMSON_HI)
            c.hline(ox, ox + step - 1, oy + 2, WHITE_CORE)

        # Boss HP bar
        ox, oy = tile_origin(50 + step)
        c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
        c.hline(ox, ox + 7, oy + 1, STEEL_LIGHT)
        c.hline(ox, ox + 7, oy + 6, PANEL_HI)
        c.fill_rect(ox, oy + 2, 8, 4, INK_BLACK)
        if step > 0:
            c.fill_rect(ox, oy + 2, step, 4, CRIMSON_MID)
            c.fill_rect(ox, oy + 2, step, 2, GOLD_HI)
        c.hline(ox, ox + 7, oy + 7, PANEL_HI)

        # Charged / MAX Gold-White Laser Bar (tiles 206..=214)
        ox, oy = tile_origin(206 + step)
        c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
        c.hline(ox, ox + 7, oy + 1, GOLD_HI)
        c.hline(ox, ox + 7, oy + 6, GOLD_HI)
        c.fill_rect(ox, oy + 2, 8, 4, INK_BLACK)
        if step > 0:
            c.fill_rect(ox, oy + 2, step, 4, GOLD_DARK)
            c.fill_rect(ox, oy + 2, step, 3, GOLD_HI)
            c.hline(ox, ox + step - 1, oy + 2, WHITE_CORE)

    # 215: Low-Health Life Ship Icon (crimson warning variant for 1 ship left)
    ox, oy = tile_origin(215)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    for ry, row in enumerate(ship_pat):
        for rx, ch in enumerate(row):
            if ch == "#":
                c.set(ox + rx, oy + ry, CRIMSON_HI)
            elif ch == "+":
                c.set(ox + rx, oy + ry, GOLD_HI)

    # 216: Modal inner horizontal divider (sits cleanly inside PANEL_DARK modals)
    ox, oy = tile_origin(216)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.hline(ox, ox + 7, oy + 3, INK_BLACK)
    c.hline(ox, ox + 7, oy + 4, PANEL_HI)
    c.set(ox + 3, oy + 4, STEEL_LIGHT)

    # 217: Subtle vertical HUD divider pipe
    ox, oy = tile_origin(217)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.vline(ox + 3, oy + 1, oy + 6, INK_BLACK)
    c.vline(ox + 4, oy + 1, oy + 6, PANEL_HI)

    # 218: Row-1 slim dark ribbon well with crisp bottom bevel (for boss bar & tactical cues)
    ox, oy = tile_origin(218)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.hline(ox, ox + 7, oy + 7, PANEL_HI)

    # 219: Row-1 gold-accented ribbon well (for MAX CHARGE callout)
    ox, oy = tile_origin(219)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.hline(ox, ox + 7, oy, GOLD_DARK)
    c.hline(ox, ox + 7, oy + 7, GOLD_HI)

    # 220: Blazing White-Gold MAX Gauge Pulse Segment (alternates with tile 214 at FULL charge!)
    ox, oy = tile_origin(220)
    c.fill_rect(ox, oy, 8, 8, PANEL_DARK)
    c.hline(ox, ox + 7, oy + 1, WHITE_CORE)
    c.hline(ox, ox + 7, oy + 6, WHITE_CORE)
    c.fill_rect(ox, oy + 2, 8, 4, GOLD_HI)
    c.fill_rect(ox, oy + 3, 8, 2, WHITE_CORE)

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

    # Rows 2..3 (64..127) + Row 16 (512..542): Ivory Arcade Font
    # Rows 4..5 (128..191) + Row 17 (544..574): Gold Arcade Font
    # Rows 12..13 (384..447) + Row 18 (576..606): Cyan Arcade Font
    # Rows 14..15 (448..511) + Row 19 (608..638): Crimson Arcade Font
    for code in range(32, 96):
        ch = chr(code)
        idx = code - 32
        draw_tile_glyph(c, 64 + idx, ch, WHITE_CORE, INK_BLACK)
        draw_tile_glyph(c, 128 + idx, ch, GOLD_HI, INK_BLACK)
        draw_tile_glyph(c, 384 + idx, ch, CYAN_HI, INK_BLACK)
        draw_tile_glyph(c, 448 + idx, ch, CRIMSON_HI, INK_BLACK)

    for code in range(96, 127):
        ch = chr(code)
        idx = code - 96
        draw_tile_glyph(c, 512 + idx, ch, WHITE_CORE, INK_BLACK)
        draw_tile_glyph(c, 544 + idx, ch, GOLD_HI, INK_BLACK)
        draw_tile_glyph(c, 576 + idx, ch, CYAN_HI, INK_BLACK)
        draw_tile_glyph(c, 608 + idx, ch, CRIMSON_HI, INK_BLACK)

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

    # Dual-polarity diagonal split sky strictly above the subtitle band (y < 45)
    for y in range(160):
        for x in range(240):
            if y >= 64:
                # Subtle dark steel framing around menu card
                if (x + y) % 16 == 0 and (x < 20 or x >= 220):
                    c.set(x, y, PANEL_MID)
                else:
                    c.set(x, y, PANEL_DARK)
                continue
            if y >= 45:
                # Clean dark band behind subtitle so letters stay razor sharp
                c.set(x, y, PANEL_DARK)
                continue
            split_x = 120 + (y - 24) // 4
            if abs(x - split_x) <= 1:
                c.set(x, y, GOLD_HI if (y // 4) % 2 == 0 else GOLD_DARK)
            elif x < split_x:
                if (x + y * 2) % 31 == 0:
                    c.set(x, y, CYAN_DARK)
                elif x % 16 == 0 or y % 16 == 0:
                    c.set(x, y, PANEL_MID)
                else:
                    c.set(x, y, PANEL_DARK)
            else:
                if (x - y * 2) % 31 == 0:
                    c.set(x, y, CRIMSON_DARK)
                elif x % 16 == 0 or y % 16 == 0:
                    c.set(x, y, INK_BLACK)
                else:
                    c.set(x, y, PANEL_DARK)

    # Subtle glowing polarity rings framing the upper corners
    c.draw_ring(30, 30, 22, 20, CYAN_DARK)
    c.draw_ring(30, 30, 14, 13, CYAN_MID)
    c.draw_ring(210, 30, 22, 20, CRIMSON_DARK)
    c.draw_ring(210, 30, 14, 13, CRIMSON_MID)

    # Heroic twin-polarity fighter wing emblem behind logo
    cx, cy = 120, 38
    c.fill_poly([(cx - 1, cy - 22), (cx - 1, cy + 14), (cx - 38, cy + 8), (cx - 14, cy - 10)], CYAN_DARK)
    c.fill_poly([(cx - 1, cy - 18), (cx - 1, cy + 9), (cx - 30, cy + 5), (cx - 12, cy - 8)], CYAN_MID)
    c.fill_poly([(cx + 1, cy - 22), (cx + 1, cy + 14), (cx + 38, cy + 8), (cx + 14, cy - 10)], CRIMSON_DARK)
    c.fill_poly([(cx + 1, cy - 18), (cx + 1, cy + 9), (cx + 30, cy + 5), (cx + 12, cy - 8)], CRIMSON_MID)

    # Bold "POLAR WING" split-polarity logo centered at y=10..38
    sx, sy = 3, 4
    spacing = 20
    left_word = "POLAR"
    right_word = "WING"
    gap = 14
    total_w = len(left_word) * spacing - 5 + gap + len(right_word) * spacing - 5
    start_x = (240 - total_w) // 2
    for idx, ch in enumerate(left_word):
        draw_big_letter(c, ch, start_x + idx * spacing, 10, sx, sy, WHITE_CORE, CYAN_HI, CYAN_MID, INK_BLACK)
    right_x = start_x + len(left_word) * spacing - 5 + gap
    for idx, ch in enumerate(right_word):
        draw_big_letter(c, ch, right_x + idx * spacing, 10, sx, sy, CRIMSON_HI, CRIMSON_MID, CRIMSON_DARK, INK_BLACK)

    # Crisp horizontal accent bar under logo
    c.fill_rect(22, 42, 98, 2, CYAN_HI)
    c.fill_rect(120, 42, 98, 2, CRIMSON_HI)
    c.fill_rect(116, 41, 8, 4, GOLD_HI)

    # Subtitle "Dual Polarity Shooter" rendered cleanly at y=49
    sub = "Dual Polarity Shooter"
    sub_x = (240 - len(sub) * 6) // 2
    for i, ch in enumerate(sub):
        rows = FONT_5X7.get(ch, FONT_5X7[" "])
        col = CYAN_HI if i < 5 else (GOLD_HI if i < 14 else CRIMSON_HI)
        for r, row in enumerate(rows):
            for k, bit in enumerate(row):
                if bit == "#":
                    c.set(sub_x + i * 6 + k + 1, 50 + r, INK_BLACK)
                    c.set(sub_x + i * 6 + k, 49 + r, col)

    # Clean beveled menu card (x=18..222, y=62..144) leaving y=148..159 for footer bar
    c.fill_rect(18, 62, 204, 82, INK_BLACK)
    c.fill_rect(20, 64, 200, 78, PANEL_DARK)
    c.rect_outline(19, 63, 202, 80, PANEL_HI)
    c.hline(20, 118, 63, CYAN_MID)
    c.hline(122, 219, 63, CRIMSON_MID)
    c.fill_rect(118, 62, 4, 3, GOLD_HI)
    c.hline(20, 219, 142, STEEL_LIGHT)
    # Corner rivets
    for rx, ry in [(22, 66), (217, 66), (22, 139), (217, 139)]:
        c.set(rx, ry, STEEL_LIGHT)

    # Subtle bottom control bar strip (y=148..159) matching glyph PANEL_DARK seamlessly
    c.hline(0, 239, 148, PANEL_HI)
    c.fill_rect(0, 149, 240, 11, PANEL_DARK)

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
    c = Canvas(160, 16, TRANSPARENT)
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

    # 8: MAX CHARGE Golden Wing Brackets A (geometric chevrons, unmistakably NOT bullets!)
    fx = 128
    # Four crisp golden corner lock brackets around the fighter
    for bx, by, sx, sy in [(1, 2, 1, 1), (14, 2, -1, 1), (1, 13, 1, -1), (14, 13, -1, -1)]:
        c.set(fx + bx, by, WHITE_CORE)
        c.set(fx + bx + sx, by, GOLD_HI)
        c.set(fx + bx + sx * 2, by, GOLD_DARK)
        c.set(fx + bx, by + sy, GOLD_HI)
        c.set(fx + bx, by + sy * 2, GOLD_DARK)
    # Subtle top crown glint
    c.hline(fx + 6, fx + 9, 0, GOLD_HI)
    c.set(fx + 7, 0, WHITE_CORE)
    c.set(fx + 8, 0, WHITE_CORE)

    # 9: MAX CHARGE Golden Wing Brackets B (pulsed/expanded bright phase)
    fx = 144
    for bx, by, sx, sy in [(0, 1, 1, 1), (15, 1, -1, 1), (0, 14, 1, -1), (15, 14, -1, -1)]:
        c.set(fx + bx, by, WHITE_CORE)
        c.set(fx + bx + sx, by, WHITE_CORE)
        c.set(fx + bx + sx * 2, by, GOLD_HI)
        c.set(fx + bx + sx * 3, by, GOLD_DARK)
        c.set(fx + bx, by + sy, WHITE_CORE)
        c.set(fx + bx, by + sy * 2, GOLD_HI)
        c.set(fx + bx, by + sy * 3, GOLD_DARK)
    # Bright wingtip spark chevrons on sides
    c.vline(fx + 0, 6, 9, GOLD_HI)
    c.vline(fx + 15, 6, 9, GOLD_HI)
    c.set(fx + 0, 7, WHITE_CORE)
    c.set(fx + 15, 7, WHITE_CORE)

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

    # 1: Enemy Orb BLACK (pure obsidian core + blazing crimson halo; gold reserved for player power!)
    c.fill_circle(12.0, 4.0, 3.6, CRIMSON_DARK)
    c.fill_circle(12.0, 4.0, 3.0, CRIMSON_MID)
    c.fill_circle(12.0, 4.0, 2.2, CRIMSON_HI)
    c.fill_circle(12.0, 4.0, 1.5, INK_BLACK)

    # 2: Enemy Energy Diamond WHITE (luminous 4-point energy star, clearly absorbable)
    c.fill_poly([(20.0, 0.4), (23.6, 4.0), (20.0, 7.6), (16.4, 4.0)], CYAN_MID)
    c.fill_poly([(20.0, 1.4), (22.6, 4.0), (20.0, 6.6), (17.4, 4.0)], CYAN_HI)
    c.fill_rect(19, 3, 2, 2, WHITE_CORE)

    # 3: Enemy Energy Diamond BLACK (luminous crimson 4-point star with dark core)
    c.fill_poly([(28.0, 0.4), (31.6, 4.0), (28.0, 7.6), (24.4, 4.0)], CRIMSON_MID)
    c.fill_poly([(28.0, 1.4), (30.6, 4.0), (28.0, 6.6), (25.4, 4.0)], CRIMSON_HI)
    c.fill_rect(27, 3, 2, 2, INK_BLACK)

    # 4: Enemy Large Pulse Orb WHITE
    c.fill_circle(36.0, 4.0, 3.9, CYAN_MID)
    c.fill_circle(36.0, 4.0, 3.1, CYAN_HI)
    c.fill_circle(36.0, 4.0, 2.1, WHITE_CORE)

    # 5: Enemy Large Pulse Orb BLACK (pure crimson/obsidian ring, no gold confusion)
    c.fill_circle(44.0, 4.0, 3.9, CRIMSON_HI)
    c.fill_circle(44.0, 4.0, 3.1, CRIMSON_MID)
    c.fill_circle(44.0, 4.0, 1.9, INK_BLACK)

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

        # 0, 1: Scout Drone (unmistakable wide-winged combat fighter ship, NOT a rocket/dart!)
        fx = pol * 16
        # Wide swept wings + twin rear pods + central nose hull
        c.fill_poly([
            (fx + 1, 5), (fx + 4, 2), (fx + 6, 4), (fx + 10, 4), (fx + 12, 2), (fx + 15, 5),
            (fx + 14, 9), (fx + 11, 10), (fx + 8, 14), (fx + 5, 10), (fx + 2, 9),
        ], INK_BLACK)
        c.fill_poly([
            (fx + 2.2, 5.5), (fx + 4.4, 3.2), (fx + 6, 5), (fx + 10, 5), (fx + 11.6, 3.2), (fx + 13.8, 5.5),
            (fx + 13, 8.2), (fx + 10.5, 9), (fx + 8, 12.6), (fx + 5.5, 9), (fx + 3, 8.2),
        ], dark)
        # Mechanical armored wing plates & fuselage spine
        c.fill_rect(fx + 3, 6, 3, 2, mid)
        c.fill_rect(fx + 10, 6, 3, 2, mid)
        c.fill_rect(fx + 6, 5, 4, 6, hi)
        # Twin rear engine glow dots at top
        c.set(fx + 4, 2, glow_hi)
        c.set(fx + 11, 2, glow_hi)
        # Clear cockpit / polarity reactor core
        c.fill_rect(fx + 7, 6, 2, 3, glow_mid)
        c.set(fx + 7, 7, glow_hi)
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
        ("R:MAX", GOLD_HI, GOLD_DARK, WHITE_CORE),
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


class ShmupLCG:
    """Deterministic PRNG for crisp arcade drums and cymbals."""

    def __init__(self, seed: int = 0x51A7BEEF) -> None:
        self.state = seed & 0xFFFFFFFF

    def next_float(self) -> float:
        self.state = (1664525 * self.state + 1013904223) & 0xFFFFFFFF
        return (self.state / 2147483648.0) - 1.0


def one_pole_lowpass(samples: List[float], cutoff_hz: float, circular: bool = True) -> List[float]:
    rc = 1.0 / (2.0 * math.pi * cutoff_hz)
    dt = 1.0 / SAMPLE_RATE
    alpha = dt / (rc + dt)
    out = [0.0] * len(samples)
    y = 0.0
    if circular and samples:
        warm = min(len(samples), 2048)
        for i in range(len(samples) - warm, len(samples)):
            y += alpha * (samples[i] - y)
    for i, x in enumerate(samples):
        y += alpha * (x - y)
        out[i] = y
    return out


class ShmupTrackBuilder:
    """Band-limited 16-bit arcade shoot-'em-up synthesizer with exact circular wrap."""

    def __init__(self, bpm: float, num_bars: int = 32, seed: int = 0x51A7BEEF) -> None:
        self.step_samples = int(round((60.0 / bpm / 4.0) * SAMPLE_RATE))
        self.num_bars = num_bars
        self.num_steps = num_bars * 16
        self.total_samples = self.num_steps * self.step_samples
        self.buf = [0.0] * self.total_samples
        self.rng = ShmupLCG(seed)

    def add_lead(
        self,
        notes: Sequence[Tuple[int, int, int]],
        style: str = "fm_brass",
        amp: float = 0.21,
        echo_steps: int = 3,
        echo_gain: float = 0.16,
    ) -> None:
        """
        Band-limited arcade synth leads:
          - 'fm_brass': blazing heroic saw+pulse FM brass with punchy bright attack & vibrato
          - 'sharp_pulse': cutting 16-bit arcade lead (industrial/urgent)
          - 'twin': warmer harmonizing partner voice (3rds/6ths)
        """
        buf = self.buf
        total = self.total_samples
        sr = SAMPLE_RATE
        step_s = self.step_samples
        echo_off = echo_steps * step_s
        sin = math.sin
        exp = math.exp
        two_pi = 2.0 * math.pi
        nyq_limit = sr * 0.44

        for step, dur_steps, midi in notes:
            if midi <= 0:
                continue
            start = (step * step_s) % total
            dur_sec = dur_steps * step_s / sr
            rel_sec = 0.09
            note_len = int((dur_sec + rel_sec) * sr)
            inv_rel = 1.0 / rel_sec
            freq = note_freq(midi)
            w1 = two_pi * freq / sr
            max_h = max(1, min(6, int(nyq_limit / freq)))
            phase = 0.0
            for n in range(note_len):
                t = n / sr
                att = 1.0 if t >= 0.006 else (t / 0.006)
                rel = 1.0 if t < dur_sec else max(0.0, 1.0 - (t - dur_sec) * inv_rel)
                env = att * (0.72 + 0.28 * exp(-t * 4.5)) * rel
                if env <= 4e-4:
                    if t > 0.02:
                        break
                    continue
                vib = 1.0 + (0.0055 * sin(two_pi * 6.2 * t) if t > 0.10 else 0.0)
                phase += w1 * vib
                br = exp(-t * 9.0)
                if style == "sharp_pulse":
                    s = 0.62 * sin(phase)
                    if max_h >= 2:
                        s += (0.34 + 0.10 * br) * sin(2.0 * phase)
                    if max_h >= 3:
                        s += 0.22 * sin(3.0 * phase)
                    if max_h >= 4:
                        s += (0.14 * br + 0.05) * sin(4.0 * phase)
                    if max_h >= 5:
                        s += 0.08 * sin(5.0 * phase)
                elif style == "twin":
                    s = 0.68 * sin(phase)
                    if max_h >= 2:
                        s += 0.26 * sin(2.0 * phase)
                    if max_h >= 3:
                        s += 0.15 * sin(3.0 * phase)
                    if max_h >= 4:
                        s += 0.06 * sin(4.0 * phase)
                else:  # fm_brass
                    s = 0.56 * sin(phase)
                    if max_h >= 2:
                        s += (0.32 + 0.12 * br) * sin(2.0 * phase)
                    if max_h >= 3:
                        s += (0.20 + 0.10 * br) * sin(3.0 * phase)
                    if max_h >= 4:
                        s += (0.12 + 0.08 * br) * sin(4.0 * phase)
                    if max_h >= 5:
                        s += 0.07 * sin(5.0 * phase)
                val = s * env * amp
                buf[(start + n) % total] += val
                if echo_gain > 0.0:
                    buf[(start + echo_off + n) % total] += val * echo_gain

    def add_bass(self, notes: Sequence[Tuple[int, int, int]], amp: float = 0.23) -> None:
        """Punchy band-limited FM/saw arcade octave bass."""
        buf = self.buf
        total = self.total_samples
        sr = SAMPLE_RATE
        step_s = self.step_samples
        sin = math.sin
        exp = math.exp
        two_pi = 2.0 * math.pi
        for step, dur_steps, midi in notes:
            if midi <= 0:
                continue
            start = (step * step_s) % total
            dur_sec = dur_steps * step_s / sr
            rel_sec = 0.045
            note_len = int((dur_sec + rel_sec) * sr)
            inv_rel = 1.0 / rel_sec
            freq = note_freq(midi)
            w1 = two_pi * freq / sr
            w2, w3, w4 = 2.0 * w1, 3.0 * w1, 4.0 * w1
            for n in range(note_len):
                t = n / sr
                att = 1.0 if t >= 0.004 else (t / 0.004)
                rel = 1.0 if t < dur_sec else max(0.0, 1.0 - (t - dur_sec) * inv_rel)
                env = att * (0.42 + 0.58 * exp(-t * 8.0)) * rel
                if env <= 4e-4:
                    if t > 0.02:
                        break
                    continue
                bite = exp(-t * 16.0)
                s = (
                    0.66 * sin(w1 * n)
                    + (0.28 + 0.14 * bite) * sin(w2 * n)
                    + (0.14 + 0.10 * bite) * sin(w3 * n)
                    + (0.09 * bite) * sin(w4 * n)
                )
                buf[(start + n) % total] += s * env * amp

    def add_arp(
        self,
        segments: Sequence[Tuple[int, int, Sequence[int]]],
        amp: float = 0.088,
        step_inc: int = 1,
    ) -> None:
        """Crisp 16th-note chiptune arpeggio bed."""
        buf = self.buf
        total = self.total_samples
        sr = SAMPLE_RATE
        step_s = self.step_samples
        sin = math.sin
        exp = math.exp
        two_pi = 2.0 * math.pi
        note_len = int(step_inc * step_s * 1.15)
        for start_step, dur_steps, chord in segments:
            if not chord:
                continue
            count = dur_steps // step_inc
            for k in range(count):
                midi = chord[k % len(chord)]
                if midi <= 0:
                    continue
                start = ((start_step + k * step_inc) * step_s) % total
                freq = note_freq(midi)
                w1 = two_pi * freq / sr
                w2 = 2.0 * w1
                for n in range(note_len):
                    t = n / sr
                    env = (1.0 if t >= 0.002 else (t / 0.002)) * exp(-t * 15.0)
                    if env <= 5e-4:
                        if t > 0.01:
                            break
                        continue
                    s = 0.78 * sin(w1 * n) + 0.24 * sin(w2 * n)
                    buf[(start + n) % total] += s * env * amp

    def add_pad(self, pads: Sequence[Tuple[int, int, Sequence[int]]], amp: float = 0.056) -> None:
        """Heroic synth-strings/brass pad for bridges & climaxes."""
        buf = self.buf
        total = self.total_samples
        sr = SAMPLE_RATE
        step_s = self.step_samples
        sin = math.sin
        two_pi = 2.0 * math.pi
        for step, dur_steps, notes in pads:
            start = (step * step_s) % total
            dur_sec = dur_steps * step_s / sr
            rel_sec = 0.22
            note_len = int((dur_sec + rel_sec) * sr)
            inv_rel = 1.0 / rel_sec
            amp_v = amp / math.sqrt(max(1.0, len(notes) / 3.0))
            for midi in notes:
                freq = note_freq(midi)
                w1 = two_pi * freq / sr
                w2, w3 = 2.0 * w1, 3.0 * w1
                for n in range(note_len):
                    t = n / sr
                    att = 1.0 if t >= 0.075 else (t / 0.075)
                    rel = 1.0 if t < dur_sec else max(0.0, 1.0 - (t - dur_sec) * inv_rel)
                    env = att * rel
                    if env <= 4e-4:
                        continue
                    s = 0.70 * sin(w1 * n) + 0.22 * sin(w2 * n) + 0.08 * sin(w3 * n)
                    buf[(start + n) % total] += s * env * amp_v

    def add_drums(
        self,
        kicks: Sequence[Tuple[int, float]],
        snares: Sequence[Tuple[int, float]],
        hats: Sequence[Tuple[int, float, bool]],
        crashes: Sequence[int],
    ) -> None:
        buf = self.buf
        total = self.total_samples
        sr = SAMPLE_RATE
        step_s = self.step_samples
        rng = self.rng

        # Punchy tight arcade kick
        klen = int(0.085 * sr)
        kwave = []
        ph = 0.0
        for n in range(klen):
            t = n / sr
            f = 44.0 + 115.0 * math.exp(-t * 48.0)
            ph += 2.0 * math.pi * f / sr
            env = min(1.0, t / 0.002) * math.exp(-t * 28.0)
            kwave.append(math.sin(ph) * env * 0.25)
        for st, g in kicks:
            base = (st * step_s) % total
            for n, v in enumerate(kwave):
                buf[(base + n) % total] += v * g

        # Crispy arcade snare (punchy body + band-limited noise burst)
        slen = int(0.082 * sr)
        for st, g in snares:
            base = (st * step_s) % total
            lp = 0.0
            for n in range(slen):
                t = n / sr
                nz = rng.next_float()
                lp += 0.48 * (nz - lp)
                body = math.sin(2.0 * math.pi * (215.0 - 55.0 * min(1.0, t * 25.0)) * t) * math.exp(-t * 52.0)
                env = min(1.0, t / 0.0015) * math.exp(-t * 36.0)
                buf[(base + n) % total] += (lp * 0.145 + body * 0.105) * env * g

        # Closed & open hi-hats
        for st, g, is_open in hats:
            base = (st * step_s) % total
            hlen = int((0.085 if is_open else 0.026) * sr)
            decay = 24.0 if is_open else 115.0
            prev = 0.0
            for n in range(hlen):
                t = n / sr
                w = rng.next_float()
                hp = w - 0.78 * prev
                prev = w
                env = min(1.0, t / 0.0015) * math.exp(-t * decay)
                buf[(base + n) % total] += hp * env * 0.045 * g

        # Metallic crash cymbal on section downbeats
        clen = int(0.42 * sr)
        for st in crashes:
            base = (st * step_s) % total
            prev = 0.0
            for n in range(clen):
                t = n / sr
                w = rng.next_float()
                hp = w - 0.70 * prev
                prev = w
                shimmer = 0.18 * math.sin(2.0 * math.pi * 3870.0 * t) + 0.14 * math.sin(2.0 * math.pi * 5420.0 * t)
                env = min(1.0, t / 0.004) * math.exp(-t * 7.2)
                buf[(base + n) % total] += (hp + shimmer) * env * 0.068

    def master(self, cutoff_hz: float = 5400.0) -> List[float]:
        buf = one_pole_lowpass(self.buf, cutoff_hz=cutoff_hz, circular=True)
        buf = [math.tanh(x * 1.18) for x in buf]
        peak = max(abs(x) for x in buf) or 1.0
        scale = 0.88 / peak
        return [x * scale for x in buf]


def _make_oct_bass(bar_specs: Sequence[Tuple[int, int, int]]) -> List[Tuple[int, int, int]]:
    """Build energetic 8th-note octave bass from (bar_idx, root1, root2) where root1=first 2 beats, root2=last 2 beats."""
    out: List[Tuple[int, int, int]] = []
    for b, r1, r2 in bar_specs:
        base = b * 16
        out += [
            (base + 0, 2, r1), (base + 2, 2, r1 + 12),
            (base + 4, 2, r1), (base + 6, 2, r1 + 12),
            (base + 8, 2, r2), (base + 10, 2, r2 + 12),
            (base + 12, 2, r2), (base + 14, 2, r2 + 7),
        ]
    return out


def _standard_shmup_drums(num_bars: int = 32, intense_boss: bool = False):
    """Build dynamic 4-section arcade shmup drums: A -> A' (fills) -> B (half-time -> roll) -> C (full climax)."""
    kicks: List[Tuple[int, float]] = []
    snares: List[Tuple[int, float]] = []
    hats: List[Tuple[int, float, bool]] = []
    crashes: List[int] = [0, 8 * 16, 16 * 16, 24 * 16]

    for b in range(num_bars):
        base = b * 16
        if 16 <= b < 20:
            # B1: dramatic atmospheric half-time!
            kicks += [(base + 0, 1.0), (base + 10, 0.85)]
            snares += [(base + 8, 1.0)]
            for o in range(0, 16, 2):
                hats.append((base + o, 0.75 if o % 4 == 0 else 0.50, o == 14))
        elif 20 <= b < 24:
            # B2: escalating driving build -> snare roll crescendo on bar 23!
            kicks += [(base + 0, 1.0), (base + 6, 0.85), (base + 8, 1.0), (base + 14, 0.85)]
            snares += [(base + 4, 1.0), (base + 12, 1.0)]
            if b == 22:
                snares += [(base + 14, 0.70), (base + 15, 0.80)]
            if b == 23:
                for o in range(8, 16):
                    snares.append((base + o, 0.55 + 0.06 * (o - 8)))
                kicks += [(base + 10, 0.90), (base + 12, 0.95)]
            for o in range(0, 16, 2):
                hats.append((base + o, 0.95 if o % 4 == 0 else 0.65, o == 14))
        else:
            # A (0-7), A' (8-15), C (24-31)
            in_climax = b >= 24
            in_ap = 8 <= b < 16
            if intense_boss or in_climax:
                k_offs = (0, 2, 6, 8, 10, 14) if (b % 2 == 1) else (0, 6, 8, 10)
            elif in_ap:
                k_offs = (0, 6, 8, 14) if (b % 2 == 1) else (0, 8, 10)
            else:
                k_offs = (0, 8, 10) if (b % 2 == 0) else (0, 6, 8)
            for o in k_offs:
                kicks.append((base + o, 1.0))
            snares += [(base + 4, 1.0), (base + 12, 1.0)]
            # Section transition fills
            if b in (7, 15, 31):
                snares += [(base + 10, 0.70), (base + 13, 0.72), (base + 14, 0.85), (base + 15, 1.0)]
            elif b in (3, 11, 27):
                snares.append((base + 14, 0.68))
            # Hats: 8ths in A, driving 16ths in A' & C
            step_h = 1 if (in_climax or intense_boss) else 2
            for o in range(0, 16, step_h):
                is_op = (o == 14 and b % 2 == 0)
                g = 1.0 if (o % 4 == 0) else (0.72 if o % 2 == 0 else 0.45)
                hats.append((base + o, g, is_op))
    return kicks, snares, hats, crashes


def generate_bgm_ideal() -> List[float]:
    """
    Track 0 ("IDEAL" / bgm_ideal.wav): Ch. 1 — 32-bar heroic D-minor aerial anthem (~55.7s at 138 BPM).
      A  (bars  0-7):  Soaring D-minor sortie motif
      A' (bars  8-15): Intensified reprise with twin-lead 3rds/6ths harmony & double-kick fills
      B  (bars 16-23): Expansive Bb-major/F-major sky-break bridge -> soaring snare crescendo
      C  (bars 24-31): Full-throttle high-octave aerial climax with blazing twin leads
    """
    tb = ShmupTrackBuilder(bpm=138.0, num_bars=32, seed=0x1DEA_0001)

    Dm = [62, 65, 69, 74]
    Bb = [58, 62, 65, 70]
    C  = [60, 64, 67, 72]
    F  = [65, 69, 72, 77]
    A  = [57, 61, 64, 69]
    Gm = [55, 58, 62, 67]
    Am = [57, 60, 64, 69]

    bass_specs = [
        # A (0-7)
        (0, 50, 50), (1, 46, 48), (2, 53, 48), (3, 46, 45),
        (4, 50, 53), (5, 46, 48), (6, 43, 48), (7, 45, 50),
        # A' (8-15)
        (8, 50, 50), (9, 46, 48), (10, 53, 48), (11, 46, 45),
        (12, 50, 53), (13, 46, 48), (14, 43, 45), (15, 50, 48),
        # B (16-23): soaring Bb -> C -> Dm -> F -> Gm -> Am -> Bb -> A7
        (16, 46, 46), (17, 48, 48), (18, 50, 50), (19, 53, 53),
        (20, 43, 43), (21, 45, 45), (22, 46, 46), (23, 45, 45),
        # C (24-31): full-throttle climax
        (24, 50, 50), (25, 46, 46), (26, 48, 48), (27, 53, 53),
        (28, 43, 43), (29, 50, 50), (30, 46, 45), (31, 50, 45),
    ]
    tb.add_bass(_make_oct_bass(bass_specs), amp=0.225)

    # 16th-note arcade arpeggios
    arp_bars = [
        (0, Dm, Dm), (1, Bb, C), (2, F, C), (3, Bb, A),
        (4, Dm, F), (5, Bb, C), (6, Gm, C), (7, A, Dm),
        (8, Dm, Dm), (9, Bb, C), (10, F, C), (11, Bb, A),
        (12, Dm, F), (13, Bb, C), (14, Gm, A), (15, Dm, C),
        (16, Bb, Bb), (17, C, C), (18, Dm, Dm), (19, F, F),
        (20, Gm, Gm), (21, Am, Am), (22, Bb, Bb), (23, A, A),
        (24, Dm, Dm), (25, Bb, Bb), (26, C, C), (27, F, F),
        (28, Gm, Gm), (29, Dm, Dm), (30, Bb, A), (31, Dm, A),
    ]
    arp_segs = []
    for b, c1, c2 in arp_bars:
        if 16 <= b < 20:
            arp_segs += [(b * 16, 16, c1)]  # slower 8th shimmer in B1
        else:
            arp_segs += [(b * 16, 8, c1), (b * 16 + 8, 8, c2)]
    tb.add_arp([s for s in arp_segs if s[0] < 16 * 16 or s[0] >= 20 * 16], amp=0.082, step_inc=1)
    tb.add_arp([s for s in arp_segs if 16 * 16 <= s[0] < 20 * 16], amp=0.072, step_inc=2)

    # Lush heroic synth-strings pad in B & C
    pads = [(b * 16, 16, arp_bars[b][1][:3]) for b in range(16, 32)]
    tb.add_pad(pads, amp=0.056)

    # Main FM-Brass Heroic Lead (32 bars)
    mel = [
        # A (0-7)
        (0, 4, 74), (4, 2, 77), (6, 2, 81), (8, 6, 86), (14, 2, 84),
        (16, 4, 81), (20, 2, 79), (22, 2, 77), (24, 6, 76), (30, 2, 74),
        (32, 4, 77), (36, 2, 81), (38, 2, 84), (40, 6, 88), (46, 2, 86),
        (48, 2, 84), (50, 2, 81), (52, 2, 79), (54, 2, 77), (56, 8, 76),
        (64, 2, 74), (66, 2, 76), (68, 2, 77), (70, 2, 81), (72, 4, 86), (76, 4, 88),
        (80, 4, 89), (84, 2, 88), (86, 2, 86), (88, 4, 84), (92, 4, 81),
        (96, 2, 79), (98, 2, 81), (100, 4, 82), (104, 2, 81), (106, 2, 79), (108, 4, 77),
        (112, 4, 76), (116, 2, 79), (118, 2, 76), (120, 8, 74),
        # A' (8-15): heightened heroic answer
        (128, 4, 74), (132, 2, 77), (134, 2, 81), (136, 4, 86), (140, 2, 88), (142, 2, 86),
        (144, 4, 82), (148, 2, 81), (150, 2, 79), (152, 6, 84), (158, 2, 81),
        (160, 4, 84), (164, 2, 86), (166, 2, 88), (168, 6, 91), (174, 2, 88),
        (176, 2, 86), (178, 2, 84), (180, 2, 82), (182, 2, 81), (184, 8, 85),
        (192, 2, 86), (194, 2, 84), (196, 2, 81), (198, 2, 86), (200, 4, 89), (204, 4, 88),
        (208, 4, 86), (212, 2, 84), (214, 2, 82), (216, 4, 84), (220, 4, 81),
        (224, 2, 79), (226, 2, 82), (228, 4, 86), (232, 4, 85), (236, 4, 81),
        (240, 6, 86), (246, 2, 84), (248, 4, 81), (252, 4, 79),
        # B (16-23): sweeping sky-break bridge!
        (256, 6, 82), (262, 2, 81), (264, 4, 77), (268, 4, 82),
        (272, 6, 84), (278, 2, 81), (280, 8, 79),
        (288, 6, 86), (294, 2, 84), (296, 4, 81), (300, 4, 86),
        (304, 8, 88), (312, 8, 84),
        (320, 4, 82), (324, 2, 81), (326, 2, 79), (328, 4, 82), (332, 4, 86),
        (336, 6, 84), (342, 2, 81), (344, 8, 79),
        (352, 4, 82), (356, 4, 86), (360, 4, 89), (364, 4, 86),
        (368, 6, 88), (374, 2, 85), (376, 4, 81), (380, 4, 85),
        # C (24-31): blazing high-octave aerial climax!
        (384, 4, 86), (388, 2, 88), (390, 2, 89), (392, 6, 93), (398, 2, 91),
        (400, 4, 89), (404, 2, 86), (406, 2, 82), (408, 6, 86), (414, 2, 84),
        (416, 4, 84), (420, 2, 86), (422, 2, 88), (424, 6, 91), (430, 2, 88),
        (432, 4, 89), (436, 2, 88), (438, 2, 86), (440, 8, 84),
        (448, 2, 86), (450, 2, 82), (452, 4, 79), (456, 4, 82), (460, 4, 86),
        (464, 4, 89), (468, 2, 88), (470, 2, 86), (472, 4, 81), (476, 4, 86),
        (480, 4, 82), (484, 4, 86), (488, 4, 85), (492, 4, 88),
        (496, 8, 86), (504, 4, 81), (508, 4, 85),
    ]
    tb.add_lead(mel, style="fm_brass", amp=0.205, echo_steps=3, echo_gain=0.16)

    # Twin-lead heroic harmony in A' & C
    twin = [
        (136, 6, 81), (144, 6, 77), (152, 6, 79), (168, 6, 84), (184, 8, 81),
        (200, 4, 84), (204, 4, 81), (208, 6, 82), (216, 6, 79), (232, 8, 81), (240, 8, 81),
        (384, 4, 81), (392, 6, 86), (400, 6, 82), (408, 6, 82), (416, 4, 79), (424, 6, 84),
        (432, 6, 84), (440, 8, 81), (448, 8, 79), (464, 8, 81), (480, 8, 77), (488, 8, 81), (496, 8, 81),
    ]
    tb.add_lead(twin, style="twin", amp=0.105, echo_steps=0, echo_gain=0.0)

    tb.add_drums(*_standard_shmup_drums(32, intense_boss=False))
    return tb.master(cutoff_hz=5400.0)


def generate_bgm_trial() -> List[float]:
    """
    Track 1 ("TRIAL" / bgm_trial.wav): Ch. 2 — 32-bar A-minor industrial assault (~53.3s at 144 BPM).
      A  (bars  0-7):  Relentless syncopated A-minor machine riff
      A' (bars  8-15): Counter-stab twin lead & busier octave bass drive
      B  (bars 16-23): Dark foundry half-time breakdown -> menacing E7 snare roll
      C  (bars 24-31): Overdrive industrial climax at full double-kick throttle
    """
    tb = ShmupTrackBuilder(bpm=144.0, num_bars=32, seed=0x781A_0002)

    Am = [57, 60, 64, 69]
    G  = [55, 59, 62, 67]
    Em = [52, 55, 59, 64]
    F  = [53, 57, 60, 65]
    C  = [60, 64, 67, 72]
    E  = [52, 56, 59, 64]
    Dm = [50, 57, 60, 65]

    bass_specs = [
        # A (0-7)
        (0, 45, 43), (1, 40, 45), (2, 41, 43), (3, 45, 45),
        (4, 48, 45), (5, 43, 40), (6, 41, 45), (7, 40, 45),
        # A' (8-15)
        (8, 45, 43), (9, 40, 45), (10, 41, 43), (11, 48, 40),
        (12, 45, 43), (13, 41, 38), (14, 40, 40), (15, 45, 43),
        # B (16-23): F -> G -> Em -> Am -> Dm -> F -> Dm -> E7
        (16, 41, 41), (17, 43, 43), (18, 40, 40), (19, 45, 45),
        (20, 38, 38), (21, 41, 41), (22, 38, 41), (23, 40, 40),
        # C (24-31): overdrive climax
        (24, 45, 45), (25, 41, 41), (26, 43, 43), (27, 48, 48),
        (28, 38, 38), (29, 45, 45), (30, 41, 40), (31, 45, 40),
    ]
    tb.add_bass(_make_oct_bass(bass_specs), amp=0.23)

    arp_bars = [
        (0, Am, G), (1, Em, Am), (2, F, G), (3, Am, Am),
        (4, C, Am), (5, G, E), (6, F, Am), (7, E, Am),
        (8, Am, G), (9, Em, Am), (10, F, G), (11, C, E),
        (12, Am, G), (13, F, Dm), (14, E, E), (15, Am, G),
        (16, F, F), (17, G, G), (18, Em, Em), (19, Am, Am),
        (20, Dm, Dm), (21, F, F), (22, Dm, F), (23, E, E),
        (24, Am, Am), (25, F, F), (26, G, G), (27, C, C),
        (28, Dm, Dm), (29, Am, Am), (30, F, E), (31, Am, E),
    ]
    arp_segs = []
    for b, c1, c2 in arp_bars:
        arp_segs += [(b * 16, 8, c1), (b * 16 + 8, 8, c2)]
    tb.add_arp([s for s in arp_segs if s[0] < 16 * 16 or s[0] >= 20 * 16], amp=0.082, step_inc=1)
    tb.add_arp([s for s in arp_segs if 16 * 16 <= s[0] < 20 * 16], amp=0.068, step_inc=2)

    pads = [(b * 16, 16, arp_bars[b][1][:3]) for b in range(16, 32)]
    tb.add_pad(pads, amp=0.056)

    # Cutting Sharp-Pulse Industrial Lead (32 bars)
    mel = [
        # A (0-7)
        (0, 2, 81), (4, 2, 81), (6, 2, 84), (8, 4, 83), (12, 4, 79),
        (16, 2, 76), (18, 2, 79), (20, 4, 81), (24, 6, 76),
        (32, 2, 77), (34, 2, 81), (36, 2, 84), (38, 2, 88), (40, 4, 86), (44, 4, 83),
        (48, 2, 81), (50, 2, 79), (52, 2, 76), (54, 2, 79), (56, 8, 81),
        (64, 2, 88), (66, 2, 86), (68, 2, 84), (70, 2, 83), (72, 4, 81), (76, 4, 84),
        (80, 2, 83), (82, 2, 81), (84, 2, 79), (86, 2, 76), (88, 6, 80),
        (96, 4, 77), (100, 4, 79), (104, 2, 81), (106, 2, 83), (108, 4, 84),
        (112, 4, 83), (116, 4, 80), (120, 8, 81),
        # A' (8-15): aggressive rhythmic escalation
        (128, 2, 81), (132, 2, 84), (134, 2, 88), (136, 4, 86), (140, 4, 83),
        (144, 2, 79), (146, 2, 83), (148, 4, 84), (152, 6, 81),
        (160, 2, 81), (162, 2, 84), (164, 2, 86), (166, 2, 88), (168, 4, 91), (172, 4, 86),
        (176, 4, 88), (180, 4, 84), (184, 8, 83),
        (192, 2, 88), (194, 2, 91), (196, 2, 88), (198, 2, 84), (200, 4, 86), (204, 4, 83),
        (208, 2, 84), (210, 2, 81), (212, 4, 77), (216, 4, 81), (220, 4, 86),
        (224, 4, 83), (228, 4, 80), (232, 4, 83), (236, 4, 88),
        (240, 6, 81), (246, 2, 84), (248, 4, 83), (252, 4, 79),
        # B (16-23): menacing foundry half-time bridge
        (256, 6, 81), (262, 2, 84), (264, 8, 89),
        (272, 6, 86), (278, 2, 83), (280, 8, 79),
        (288, 6, 83), (294, 2, 86), (296, 8, 88),
        (304, 6, 84), (310, 2, 81), (312, 8, 84),
        (320, 4, 86), (324, 2, 84), (326, 2, 81), (328, 4, 86), (332, 4, 89),
        (336, 6, 88), (342, 2, 84), (344, 8, 81),
        (352, 4, 86), (356, 4, 84), (360, 4, 81), (364, 4, 84),
        (368, 4, 83), (372, 4, 80), (376, 4, 83), (380, 4, 88),
        # C (24-31): full overdrive foundry climax
        (384, 2, 93), (388, 2, 93), (390, 2, 91), (392, 4, 88), (396, 4, 84),
        (400, 2, 89), (402, 2, 88), (404, 4, 84), (408, 6, 81),
        (416, 2, 86), (418, 2, 88), (420, 4, 91), (424, 4, 88), (428, 4, 86),
        (432, 4, 88), (436, 2, 86), (438, 2, 84), (440, 8, 88),
        (448, 2, 86), (450, 2, 89), (452, 4, 93), (456, 4, 89), (460, 4, 86),
        (464, 4, 88), (468, 2, 86), (470, 2, 84), (472, 8, 81),
        (480, 4, 84), (484, 4, 81), (488, 4, 83), (492, 4, 80),
        (496, 8, 81), (504, 4, 83), (508, 4, 80),
    ]
    tb.add_lead(mel, style="sharp_pulse", amp=0.20, echo_steps=3, echo_gain=0.15)

    twin = [
        (136, 4, 83), (140, 4, 79), (152, 6, 76), (168, 6, 86), (184, 8, 80),
        (192, 8, 84), (208, 8, 77), (224, 8, 80), (240, 8, 76),
        (384, 8, 84), (400, 8, 81), (416, 8, 83), (432, 8, 84),
        (448, 8, 81), (464, 8, 84), (480, 8, 80), (496, 8, 76),
    ]
    tb.add_lead(twin, style="twin", amp=0.105, echo_steps=0, echo_gain=0.0)

    tb.add_drums(*_standard_shmup_drums(32, intense_boss=False))
    return tb.master(cutoff_hz=5500.0)


def generate_bgm_faith() -> List[float]:
    """
    Track 2 ("FAITH" / bgm_faith.wav): Ch. 3 — 32-bar transcendent E-minor climax (~51.9s at 148 BPM).
      A  (bars  0-7):  Urgent soaring E-minor cosmic assault
      A' (bars  8-15): Luminous twin-lead counterpoint & octave climbs
      B  (bars 16-23): Radiant G-major orbital sanctuary bridge -> dramatic B7 surge
      C  (bars 24-31): Breathtaking final-stage twin-lead peak
    """
    tb = ShmupTrackBuilder(bpm=148.0, num_bars=32, seed=0xFA17_0003)

    Em = [64, 67, 71, 76]
    C  = [60, 64, 67, 72]
    B  = [59, 63, 66, 71]
    G  = [67, 71, 74, 79]
    D  = [62, 66, 69, 74]
    Am = [57, 60, 64, 69]

    bass_specs = [
        # A (0-7)
        (0, 52, 50), (1, 48, 47), (2, 52, 55), (3, 50, 47),
        (4, 48, 52), (5, 45, 47), (6, 48, 52), (7, 47, 52),
        # A' (8-15)
        (8, 52, 50), (9, 48, 47), (10, 52, 55), (11, 50, 47),
        (12, 48, 50), (13, 52, 45), (14, 48, 47), (15, 52, 50),
        # B (16-23): radiant C -> D -> G -> Em -> Am -> D -> C -> B7
        (16, 48, 48), (17, 50, 50), (18, 43, 43), (19, 52, 52),
        (20, 45, 45), (21, 50, 50), (22, 48, 48), (23, 47, 47),
        # C (24-31): transcendent peak
        (24, 52, 52), (25, 48, 48), (26, 50, 50), (27, 43, 43),
        (28, 45, 45), (29, 52, 52), (30, 48, 47), (31, 52, 47),
    ]
    tb.add_bass(_make_oct_bass(bass_specs), amp=0.225)

    arp_bars = [
        (0, Em, Em), (1, C, B), (2, Em, G), (3, D, B),
        (4, C, Em), (5, Am, B), (6, C, Em), (7, B, Em),
        (8, Em, Em), (9, C, B), (10, Em, G), (11, D, B),
        (12, C, D), (13, Em, Am), (14, C, B), (15, Em, D),
        (16, C, C), (17, D, D), (18, G, G), (19, Em, Em),
        (20, Am, Am), (21, D, D), (22, C, C), (23, B, B),
        (24, Em, Em), (25, C, C), (26, D, D), (27, G, G),
        (28, Am, Am), (29, Em, Em), (30, C, B), (31, Em, B),
    ]
    arp_segs = []
    for b, c1, c2 in arp_bars:
        arp_segs += [(b * 16, 8, c1), (b * 16 + 8, 8, c2)]
    tb.add_arp([s for s in arp_segs if s[0] < 16 * 16 or s[0] >= 20 * 16], amp=0.082, step_inc=1)
    tb.add_arp([s for s in arp_segs if 16 * 16 <= s[0] < 20 * 16], amp=0.072, step_inc=2)

    pads = [(b * 16, 16, arp_bars[b][1][:3]) for b in range(16, 32)]
    tb.add_pad(pads, amp=0.060)

    # Soaring Transcendent FM-Brass Lead (32 bars)
    mel = [
        # A (0-7)
        (0, 2, 76), (2, 2, 79), (4, 4, 83), (8, 4, 88), (12, 2, 86), (14, 2, 83),
        (16, 4, 84), (20, 2, 83), (22, 2, 81), (24, 6, 79), (30, 2, 78),
        (32, 2, 76), (34, 2, 79), (36, 2, 83), (38, 2, 86), (40, 6, 91), (46, 2, 88),
        (48, 4, 86), (52, 2, 83), (54, 2, 81), (56, 8, 83),
        (64, 4, 88), (68, 2, 86), (70, 2, 84), (72, 4, 83), (76, 4, 79),
        (80, 2, 81), (82, 2, 83), (84, 4, 84), (88, 4, 83), (92, 4, 78),
        (96, 2, 79), (98, 2, 81), (100, 2, 83), (102, 2, 86), (104, 4, 88), (108, 4, 86),
        (112, 2, 83), (114, 2, 81), (116, 4, 78), (120, 8, 76),
        # A' (8-15): elevated soaring variation
        (128, 2, 76), (130, 2, 79), (132, 4, 83), (136, 4, 88), (140, 2, 90), (142, 2, 88),
        (144, 4, 84), (148, 2, 83), (150, 2, 81), (152, 6, 87), (158, 2, 83),
        (160, 2, 83), (162, 2, 86), (164, 2, 88), (166, 2, 91), (168, 6, 95), (174, 2, 91),
        (176, 4, 90), (180, 2, 88), (182, 2, 86), (184, 8, 87),
        (192, 4, 88), (196, 2, 86), (198, 2, 84), (200, 4, 86), (204, 4, 90),
        (208, 4, 91), (212, 2, 88), (214, 2, 86), (216, 4, 84), (220, 4, 81),
        (224, 4, 84), (228, 4, 83), (232, 4, 87), (236, 4, 83),
        (240, 8, 88), (248, 4, 86), (252, 4, 83),
        # B (16-23): radiant orbital sanctuary bridge!
        (256, 6, 84), (262, 2, 83), (264, 4, 79), (268, 4, 84),
        (272, 6, 86), (278, 2, 83), (280, 8, 81),
        (288, 6, 91), (294, 2, 90), (296, 4, 86), (300, 4, 83),
        (304, 8, 88), (312, 8, 83),
        (320, 4, 84), (324, 2, 83), (326, 2, 81), (328, 4, 84), (332, 4, 88),
        (336, 6, 86), (342, 2, 83), (344, 8, 81),
        (352, 4, 84), (356, 4, 88), (360, 4, 91), (364, 4, 88),
        (368, 6, 87), (374, 2, 83), (376, 4, 87), (380, 4, 90),
        # C (24-31): breathtaking cosmic climax!
        (384, 4, 91), (388, 2, 90), (390, 2, 88), (392, 6, 95), (398, 2, 91),
        (400, 4, 88), (404, 2, 86), (406, 2, 84), (408, 8, 88),
        (416, 4, 90), (420, 2, 88), (422, 2, 86), (424, 6, 93), (430, 2, 90),
        (432, 4, 91), (436, 2, 90), (438, 2, 86), (440, 8, 83),
        (448, 4, 88), (452, 2, 86), (454, 2, 84), (456, 4, 81), (460, 4, 84),
        (464, 4, 88), (468, 2, 86), (470, 2, 83), (472, 8, 79),
        (480, 4, 84), (484, 4, 88), (488, 4, 87), (492, 4, 90),
        (496, 8, 88), (504, 4, 83), (508, 4, 87),
    ]
    tb.add_lead(mel, style="fm_brass", amp=0.20, echo_steps=3, echo_gain=0.17)

    twin = [
        (136, 6, 83), (144, 6, 79), (152, 6, 83), (168, 6, 91), (184, 8, 83),
        (192, 8, 84), (208, 8, 83), (224, 8, 79), (240, 8, 83),
        (384, 8, 88), (400, 8, 84), (416, 8, 86), (432, 8, 86),
        (448, 8, 84), (464, 8, 83), (480, 8, 79), (488, 8, 83), (496, 8, 83),
    ]
    tb.add_lead(twin, style="twin", amp=0.105, echo_steps=0, echo_gain=0.0)

    tb.add_drums(*_standard_shmup_drums(32, intense_boss=False))
    return tb.master(cutoff_hz=5500.0)


def generate_bgm_boss() -> List[float]:
    """
    Track 3 ("APEX" / bgm_boss.wav): Boss Theme — 32-bar C-minor multi-phase battle anthem (~49.9s at 154 BPM).
      A  (bars  0-7):  Relentless pulsing C-minor boss ostinato
      A' (bars  8-15): Menacing Phrygian Db inflection + twin-lead battle stabs
      B  (bars 16-23): Towering Phase-2 dread & heroic counterattack -> 2-bar countdown roll
      C  (bars 24-31): Blistering Final-Phase showdown at full double-kick intensity
    """
    tb = ShmupTrackBuilder(bpm=154.0, num_bars=32, seed=0xB055_0004)

    Cm = [60, 63, 67, 72]
    Ab = [56, 60, 63, 68]
    Bb = [58, 62, 65, 70]
    G  = [55, 59, 62, 67]
    Fm = [53, 56, 60, 65]
    Db = [61, 65, 68, 73]
    Eb = [63, 67, 70, 75]

    bass_specs = [
        # A (0-7)
        (0, 48, 44), (1, 46, 43), (2, 48, 44), (3, 43, 48),
        (4, 48, 41), (5, 44, 43), (6, 41, 44), (7, 43, 43),
        # A' (8-15): Phrygian Db tension!
        (8, 48, 44), (9, 46, 43), (10, 48, 49), (11, 46, 43),
        (12, 48, 41), (13, 44, 46), (14, 49, 43), (15, 48, 43),
        # B (16-23): Phase-2 Ab -> Bb -> Cm -> Eb -> Fm -> Cm -> Db -> G7
        (16, 44, 44), (17, 46, 46), (18, 48, 48), (19, 51, 51),
        (20, 41, 41), (21, 48, 48), (22, 49, 49), (23, 43, 43),
        # C (24-31): Final-phase bullet-hell showdown
        (24, 48, 48), (25, 44, 44), (26, 46, 46), (27, 43, 43),
        (28, 48, 48), (29, 41, 41), (30, 44, 43), (31, 48, 43),
    ]
    tb.add_bass(_make_oct_bass(bass_specs), amp=0.235)

    arp_bars = [
        (0, Cm, Ab), (1, Bb, G), (2, Cm, Ab), (3, G, Cm),
        (4, Cm, Fm), (5, Ab, G), (6, Fm, Ab), (7, G, G),
        (8, Cm, Ab), (9, Bb, G), (10, Cm, Db), (11, Bb, G),
        (12, Cm, Fm), (13, Ab, Bb), (14, Db, G), (15, Cm, G),
        (16, Ab, Ab), (17, Bb, Bb), (18, Cm, Cm), (19, Eb, Eb),
        (20, Fm, Fm), (21, Cm, Cm), (22, Db, Db), (23, G, G),
        (24, Cm, Cm), (25, Ab, Ab), (26, Bb, Bb), (27, G, G),
        (28, Cm, Cm), (29, Fm, Fm), (30, Ab, G), (31, Cm, G),
    ]
    arp_segs = []
    for b, c1, c2 in arp_bars:
        arp_segs += [(b * 16, 8, c1), (b * 16 + 8, 8, c2)]
    tb.add_arp([s for s in arp_segs if s[0] < 16 * 16 or s[0] >= 20 * 16], amp=0.086, step_inc=1)
    tb.add_arp([s for s in arp_segs if 16 * 16 <= s[0] < 20 * 16], amp=0.072, step_inc=2)

    pads = [(b * 16, 16, arp_bars[b][1][:3]) for b in range(16, 32)]
    tb.add_pad(pads, amp=0.058)

    # Relentless Boss Lead (32 bars)
    mel = [
        # A (0-7): iconic pulsing C-minor boss theme
        (0, 2, 72), (2, 2, 75), (4, 2, 79), (6, 2, 75), (8, 4, 80), (12, 4, 79),
        (16, 2, 77), (18, 2, 75), (20, 2, 74), (22, 2, 75), (24, 6, 79),
        (32, 2, 84), (34, 2, 83), (36, 2, 80), (38, 2, 79), (40, 4, 80), (44, 4, 75),
        (48, 2, 74), (50, 2, 75), (52, 2, 77), (54, 2, 74), (56, 8, 72),
        (64, 2, 72), (66, 2, 75), (68, 2, 79), (70, 2, 84), (72, 4, 89), (76, 4, 87),
        (80, 2, 84), (82, 2, 80), (84, 4, 79), (88, 4, 83), (92, 4, 79),
        (96, 2, 77), (98, 2, 80), (100, 4, 84), (104, 4, 80), (108, 4, 79),
        (112, 4, 74), (116, 4, 79), (120, 4, 83), (124, 4, 79),
        # A' (8-15): Phrygian Db fury!
        (128, 2, 84), (130, 2, 79), (132, 2, 84), (134, 2, 87), (136, 4, 89), (140, 4, 87),
        (144, 2, 86), (146, 2, 84), (148, 2, 82), (150, 2, 84), (152, 6, 83),
        (160, 2, 84), (162, 2, 87), (164, 2, 85), (166, 2, 84), (168, 4, 85), (172, 4, 80),
        (176, 4, 82), (180, 4, 77), (184, 8, 79),
        (192, 2, 84), (194, 2, 87), (196, 4, 91), (200, 4, 89), (204, 4, 84),
        (208, 4, 87), (212, 4, 84), (216, 4, 86), (220, 4, 82),
        (224, 4, 85), (228, 4, 80), (232, 4, 83), (236, 4, 79),
        (240, 8, 84), (248, 4, 83), (252, 4, 79),
        # B (16-23): towering Phase-2 battle bridge
        (256, 6, 80), (262, 2, 84), (264, 8, 87),
        (272, 6, 86), (278, 2, 82), (280, 8, 86),
        (288, 6, 84), (294, 2, 87), (296, 8, 91),
        (304, 6, 87), (310, 2, 86), (312, 8, 82),
        (320, 4, 89), (324, 2, 87), (326, 2, 84), (328, 4, 89), (332, 4, 92),
        (336, 6, 91), (342, 2, 87), (344, 8, 84),
        (352, 4, 85), (356, 4, 89), (360, 4, 92), (364, 4, 89),
        (368, 4, 91), (372, 4, 86), (376, 4, 83), (380, 4, 86),
        # C (24-31): final-phase bullet-hell showdown!
        (384, 2, 84), (386, 2, 87), (388, 2, 91), (390, 2, 87), (392, 4, 92), (396, 4, 91),
        (400, 2, 89), (402, 2, 87), (404, 4, 84), (408, 6, 80),
        (416, 2, 86), (418, 2, 89), (420, 4, 94), (424, 4, 91), (428, 4, 89),
        (432, 4, 91), (436, 2, 89), (438, 2, 86), (440, 8, 83),
        (448, 2, 84), (450, 2, 87), (452, 4, 91), (456, 4, 96), (460, 4, 91),
        (464, 4, 89), (468, 2, 87), (470, 2, 84), (472, 8, 80),
        (480, 4, 84), (484, 4, 80), (488, 4, 83), (492, 4, 86),
        (496, 8, 84), (504, 4, 83), (508, 4, 79),
    ]
    tb.add_lead(mel, style="sharp_pulse", amp=0.205, echo_steps=3, echo_gain=0.14)

    twin = [
        (136, 4, 84), (140, 4, 80), (152, 6, 79), (168, 8, 80), (184, 8, 74),
        (192, 8, 84), (208, 8, 80), (224, 8, 80), (232, 8, 74), (240, 8, 79),
        (384, 8, 79), (400, 8, 80), (416, 8, 86), (432, 8, 79),
        (448, 8, 87), (464, 8, 84), (480, 8, 80), (488, 8, 79), (496, 8, 79),
    ]
    tb.add_lead(twin, style="twin", amp=0.105, echo_steps=0, echo_gain=0.0)

    tb.add_drums(*_standard_shmup_drums(32, intense_boss=True))
    return tb.master(cutoff_hz=5600.0)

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
    write_wav(os.path.join(ASSETS_DIR, "bgm_ideal.wav"), generate_bgm_ideal())
    write_wav(os.path.join(ASSETS_DIR, "bgm_trial.wav"), generate_bgm_trial())
    write_wav(os.path.join(ASSETS_DIR, "bgm_faith.wav"), generate_bgm_faith())
    write_wav(os.path.join(ASSETS_DIR, "bgm_boss.wav"), generate_bgm_boss())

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
    write_wav(os.path.join(ASSETS_DIR, "sfx_full.wav"), synth_arp_sfx([81, 86, 90, 93], 0.032, 0.140, 0.25))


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
