//! Tile indices and sprite frame constants matching `tools/gen_assets.py`.

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FontColor {
    Ivory,
    Gold,
    Cyan,
    Crimson,
}

#[derive(Clone, Copy, Debug)]
pub struct NineSlice {
    pub tl: usize,
    pub t: usize,
    pub tr: usize,
    pub l: usize,
    pub c: usize,
    pub r: usize,
    pub bl: usize,
    pub b: usize,
    pub br: usize,
}

pub const MODAL_CARD: NineSlice = NineSlice {
    tl: 10,
    t: 11,
    tr: 12,
    l: 13,
    c: 14,
    r: 15,
    bl: 16,
    b: 17,
    br: 18,
};

pub const TILE_DARK_WELL: usize = 20;
pub const TILE_POL_WHITE: usize = 22;
pub const TILE_POL_BLACK: usize = 23;
pub const TILE_CHAIN_EMPTY: usize = 24;
pub const TILE_CHAIN_WHITE: usize = 25;
pub const TILE_CHAIN_BLACK: usize = 26;
pub const TILE_LIFE_ICON: usize = 27;
pub const TILE_CURSOR: usize = 28;
pub const TILE_HAZARD_A: usize = 29;
pub const TILE_HAZARD_B: usize = 30;
pub const TILE_SOLID_BLACK: usize = 31;

// Gauges (Row 1)
pub const TILE_GAUGE_WHITE_BASE: usize = 32; // 32..=40 (0..=8 px fill)
pub const TILE_GAUGE_BLACK_BASE: usize = 41; // 41..=49 (0..=8 px fill)
pub const TILE_BOSS_HP_BASE: usize = 50; // 50..=58 (0..=8 px fill)
pub const TILE_GAUGE_GOLD_BASE: usize = 206; // 206..=214 (charged gold-white bar!)
pub const TILE_LIFE_LOW: usize = 215;
pub const TILE_MODAL_DIV: usize = 216;
pub const TILE_HUD_SEP: usize = 217;
pub const TILE_CUE_BG: usize = 218;
pub const TILE_GAUGE_MAX_FLASH: usize = 220;
pub const TILE_STAR: usize = 61;

// Chapter 1: IDEAL (Cloudbound Skyway)
pub const C1_SKY_DEEP: usize = 192;
pub const C1_SKY_HAZE: usize = 193;
pub const C1_CLD_TL: usize = 194;
pub const C1_CLD_TOP: usize = 195;
pub const C1_CLD_TR: usize = 196;
pub const C1_CLD_MID: usize = 197;
pub const C1_CLD_DARK: usize = 198;
pub const C1_CLD_BL: usize = 199;
pub const C1_CLD_BOT: usize = 200;
pub const C1_CLD_WISP: usize = 201;
pub const C1_RAIL_L: usize = 225;
pub const C1_TRUSS: usize = 226;
pub const C1_RAIL_R: usize = 227;
pub const C1_BEAM_H: usize = 228;
pub const C1_DECK: usize = 229;

// Chapter 2: TRIAL (Iron Foundry)
pub const C2_ABYSS: usize = 256;
pub const C2_GRATE: usize = 257;
pub const C2_VENT: usize = 258;
pub const C2_PIPE: usize = 259;
pub const C2_PILLAR: usize = 289;
pub const C2_GANTRY: usize = 290;
pub const C2_ARMOR_DECK: usize = 291;

// Chapter 3: FAITH (Orbital Sanctum)
pub const C3_SPACE: usize = 320;
pub const C3_STAR_0: usize = 321;
pub const C3_STAR_1: usize = 322;
pub const C3_STAR_2: usize = 323;
pub const C3_STAR_3: usize = 324;
pub const C3_NEBULA: usize = 325;
pub const C3_MONOLITH: usize = 353;
pub const C3_ARCH: usize = 354;
pub const C3_HEX_DECK: usize = 355;

// Badge sprite frame indices
pub const BADGE_CHAIN: usize = 0;
pub const BADGE_MAX: usize = 1;
pub const BADGE_FULL: usize = 2;
pub const BADGE_EXTEND: usize = 3;
pub const BADGE_BREAK: usize = 4;
pub const BADGE_CLEAR: usize = 5;

#[inline]
pub const fn glyph_tile(ch: u8, color: FontColor) -> usize {
    let (upper_base, lower_base) = match color {
        FontColor::Ivory => (64, 512),
        FontColor::Gold => (128, 544),
        FontColor::Cyan => (384, 576),
        FontColor::Crimson => (448, 608),
    };
    if ch >= 32 && ch <= 95 {
        upper_base + (ch - 32) as usize
    } else if ch >= 96 && ch <= 126 {
        lower_base + (ch - 96) as usize
    } else {
        upper_base
    }
}
