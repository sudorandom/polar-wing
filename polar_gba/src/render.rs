//! 4-layer GBA tilemap + 128-OAM budgeted sprite renderer for Polar Wing (240x160).
//!
//! Full-width 240x160 playfield with a minimal 1-row (8 px) top HUD strip:
//! - `BG3` (`Priority::P3`): Seamless 32x32 scrolling deep parallax sky/foundry/space.
//! - `BG2` (`Priority::P2`): Seamless 32x32 scrolling foreground girders/bulkheads/monoliths.
//! - Gameplay OAM sprites (`Priority::P2`): Render cleanly across all 240 px and clip
//!   behind the top HUD strip (`BG1`) and modals (`BG0`).
//! - `BG1` (`Priority::P1`): Slim 1-tile top HUD bar + optional row-1 Boss HP bar.
//! - `BG0` (`Priority::P0`): Centered Pause, Controls, Chapter Clear, and Game Over modals.

use agb::display::{
    object::{Object, SpriteVram},
    tile_data::TileData,
    tiled::{RegularBackground, RegularBackgroundSize, TileFormat, TileSetting},
    GraphicsFrame, Priority,
};
use polar_core::{
    rank_letter, sin256, track_name, BulletStyle, Chapter, Difficulty, EnemyKind, GameState,
    Polarity, SaveData, TacticalCue, FP_SHIFT, MAX_ENERGY, PLAYFIELD_W,
};

use crate::assets::{backgrounds, sprites};
use crate::fx::FxState;
use crate::tile_ids::{self, FontColor, NineSlice};

pub const SCREEN_TILES_W: i32 = 30;
pub const SCREEN_TILES_H: i32 = 20;
const CACHE_LEN: usize = (SCREEN_TILES_W * SCREEN_TILES_H) as usize;
const TILE_BLANK: u16 = 0xFFFE;
const TILE_UNKNOWN: u16 = 0xFFFF;

/// Precomputed `floor((energy * 48) / MAX_ENERGY)` for the 6-tile (48 px) top laser gauge (zero division!).
const ENERGY_TO_PX: [u8; (MAX_ENERGY as usize) + 1] = {
    let mut lut = [0u8; (MAX_ENERGY as usize) + 1];
    let mut i = 0usize;
    while i <= MAX_ENERGY as usize {
        lut[i] = ((i * 48) / (MAX_ENERGY as usize)) as u8;
        i += 1;
    }
    lut
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ScreenMode {
    Title,
    Playing,
    Paused,
    ChapterClear,
    GameOver,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum BannerState {
    None,
    ChapterBanner,
    BossWarning(bool),
    BossHud,
    Cue(TacticalCue, bool),
}

#[derive(Clone, Copy, PartialEq, Eq)]
struct HudCache {
    valid: bool,
    score: u32,
    polarity: Polarity,
    chain_count: u16,
    chain_slots: [Option<Polarity>; 3],
    energy: u8,
    charge_pulse: bool,
    lives: u8,
    banner: BannerState,
    boss_hp: i16,
    boss_secs: u16,
}

impl HudCache {
    const INVALID: Self = Self {
        valid: false,
        score: u32::MAX,
        polarity: Polarity::White,
        chain_count: u16::MAX,
        chain_slots: [None; 3],
        energy: u8::MAX,
        charge_pulse: false,
        lives: u8::MAX,
        banner: BannerState::None,
        boss_hp: -1,
        boss_secs: u16::MAX,
    };
}

#[derive(Clone, Copy, PartialEq, Eq)]
struct TitleCache {
    valid: bool,
    selected: usize,
    chapter: Chapter,
    difficulty: u8,
    bgm_track: u8,
    bgm_muted: bool,
    blink: bool,
    high_score: u32,
    best_chain: u16,
}

impl TitleCache {
    const INVALID: Self = Self {
        valid: false,
        selected: usize::MAX,
        chapter: Chapter::Ideal,
        difficulty: u8::MAX,
        bgm_track: u8::MAX,
        bgm_muted: false,
        blink: false,
        high_score: u32::MAX,
        best_chain: u16::MAX,
    };
}

#[derive(Clone, Copy, PartialEq, Eq)]
struct PauseCache {
    valid: bool,
    selected: usize,
    bgm_track: u8,
    bgm_muted: bool,
    sfx_muted: bool,
    blink: bool,
}

impl PauseCache {
    const INVALID: Self = Self {
        valid: false,
        selected: usize::MAX,
        bgm_track: u8::MAX,
        bgm_muted: false,
        sfx_muted: false,
        blink: false,
    };
}

pub struct CachedBg {
    bg: RegularBackground,
    cache: [u16; CACHE_LEN],
}

impl CachedBg {
    fn new(priority: Priority) -> Self {
        Self {
            bg: RegularBackground::new(
                priority,
                RegularBackgroundSize::Background32x32,
                TileFormat::FourBpp,
            ),
            cache: [TILE_BLANK; CACHE_LEN],
        }
    }

    #[inline]
    fn set_scroll_pos(&mut self, pos: (i32, i32)) {
        self.bg.set_scroll_pos(pos);
    }

    #[inline]
    fn show(&self, frame: &mut GraphicsFrame<'_>) {
        self.bg.show(frame);
    }

    fn fill_with(&mut self, data: &TileData) {
        self.bg.fill_with(data);
        self.cache.fill(TILE_UNKNOWN);
    }

    #[inline]
    fn set_tile_raw(&mut self, x: i32, y: i32, tile_index: usize) {
        self.bg.set_tile(
            (x, y),
            &backgrounds::BG_TILES.tiles,
            backgrounds::BG_TILES.tile_settings[tile_index],
        );
    }

    #[inline]
    fn clear_tile_raw(&mut self, x: i32, y: i32) {
        self.bg
            .set_tile((x, y), &backgrounds::BG_TILES.tiles, TileSetting::BLANK);
    }

    #[inline]
    fn set_tile(&mut self, x: i32, y: i32, tile_index: usize) {
        if !(0..SCREEN_TILES_W).contains(&x) || !(0..SCREEN_TILES_H).contains(&y) {
            return;
        }
        let idx = (y * SCREEN_TILES_W + x) as usize;
        let want = tile_index as u16;
        if self.cache[idx] == want {
            return;
        }
        self.cache[idx] = want;
        self.set_tile_raw(x, y, tile_index);
    }

    #[inline]
    fn clear_tile(&mut self, x: i32, y: i32) {
        if !(0..SCREEN_TILES_W).contains(&x) || !(0..SCREEN_TILES_H).contains(&y) {
            return;
        }
        let idx = (y * SCREEN_TILES_W + x) as usize;
        if self.cache[idx] == TILE_BLANK {
            return;
        }
        self.cache[idx] = TILE_BLANK;
        self.clear_tile_raw(x, y);
    }

    fn clear_all(&mut self) {
        for y in 0..32 {
            for x in 0..32 {
                self.clear_tile_raw(x, y);
            }
        }
        self.cache.fill(TILE_BLANK);
    }

    fn clear_screen(&mut self) {
        for y in 0..SCREEN_TILES_H {
            for x in 0..SCREEN_TILES_W {
                self.clear_tile(x, y);
            }
        }
    }
}

pub struct Renderer {
    pub bg_deep: CachedBg,
    pub bg_near: CachedBg,
    pub bg_hud: CachedBg,
    pub bg_overlay: CachedBg,
    player_vram: [SpriteVram; 10],
    shot_vram: [SpriteVram; 4],
    bullet_vram: [SpriteVram; 12],
    enemy16_vram: [SpriteVram; 12],
    enemy32_vram: [SpriteVram; 10],
    fx16_vram: [SpriteVram; 8],
    badge_vram: [SpriteVram; 6],
    hud_cache: HudCache,
    title_cache: TitleCache,
    pause_cache: PauseCache,
}

impl Renderer {
    pub fn new() -> Self {
        let player_vram = core::array::from_fn(|i| SpriteVram::from(sprites::SPR_PLAYER.sprite(i)));
        let shot_vram = core::array::from_fn(|i| SpriteVram::from(sprites::SPR_SHOTS.sprite(i)));
        let bullet_vram =
            core::array::from_fn(|i| SpriteVram::from(sprites::SPR_BULLETS.sprite(i)));
        let enemy16_vram =
            core::array::from_fn(|i| SpriteVram::from(sprites::SPR_ENEMIES_16.sprite(i)));
        let enemy32_vram =
            core::array::from_fn(|i| SpriteVram::from(sprites::SPR_ENEMIES_32.sprite(i)));
        let fx16_vram = core::array::from_fn(|i| SpriteVram::from(sprites::SPR_FX_16.sprite(i)));
        let badge_vram = core::array::from_fn(|i| SpriteVram::from(sprites::SPR_BADGES.sprite(i)));

        Self {
            bg_deep: CachedBg::new(Priority::P3),
            bg_near: CachedBg::new(Priority::P2),
            bg_hud: CachedBg::new(Priority::P1),
            bg_overlay: CachedBg::new(Priority::P0),
            player_vram,
            shot_vram,
            bullet_vram,
            enemy16_vram,
            enemy32_vram,
            fx16_vram,
            badge_vram,
            hud_cache: HudCache::INVALID,
            title_cache: TitleCache::INVALID,
            pause_cache: PauseCache::INVALID,
        }
    }

    pub fn clear_overlay(&mut self) {
        self.bg_overlay.clear_screen();
        self.pause_cache = PauseCache::INVALID;
    }

    // =========================================================================
    // Title Screen & Controls Overlay
    // =========================================================================

    pub fn draw_title_static(&mut self) {
        self.bg_deep.set_scroll_pos((0, 0));
        self.bg_near.set_scroll_pos((0, 0));
        self.bg_hud.set_scroll_pos((0, 0));
        self.bg_overlay.set_scroll_pos((0, 0));

        self.bg_deep.fill_with(&backgrounds::TITLE_BG);
        self.bg_near.clear_all();
        self.bg_hud.clear_all();
        self.bg_overlay.clear_all();
        self.title_cache = TitleCache::INVALID;
        self.hud_cache = HudCache::INVALID;
        self.pause_cache = PauseCache::INVALID;
    }

    pub fn draw_title_menu(
        &mut self,
        save: &SaveData,
        selected: usize,
        chosen_chapter: Chapter,
        tick: u32,
    ) {
        let blink = ((tick >> 4) & 1) == 0;
        let next_cache = TitleCache {
            valid: true,
            selected,
            chapter: chosen_chapter,
            difficulty: save.difficulty,
            bgm_track: save.bgm_track,
            bgm_muted: save.bgm_muted,
            blink,
            high_score: save.high_score,
            best_chain: save.best_chain,
        };
        if self.title_cache == next_cache {
            return;
        }
        self.title_cache = next_cache;

        let diff = Difficulty::from_u8(save.difficulty);
        let bgm_label = if save.bgm_muted {
            "Off"
        } else {
            track_name(save.bgm_track)
        };
        let ch_rec = save.chapters[chosen_chapter.as_u8() as usize];

        draw_menu_row(
            &mut self.bg_hud,
            4,
            9,
            "Play Arcade",
            None,
            selected == 0,
            blink,
            false,
        );
        draw_menu_row(
            &mut self.bg_hud,
            4,
            10,
            "Chapter",
            Some(chosen_chapter.short_name()),
            selected == 1,
            blink,
            true,
        );
        if ch_rec.cleared {
            self.bg_hud.set_tile(24, 10, tile_ids::TILE_STAR);
            draw_text(
                &mut self.bg_hud,
                25,
                10,
                rank_letter(ch_rec.best_rank),
                FontColor::Gold,
            );
        } else {
            self.bg_hud.set_tile(24, 10, tile_ids::TILE_DARK_WELL);
            self.bg_hud.set_tile(25, 10, tile_ids::TILE_DARK_WELL);
        }
        draw_menu_row(
            &mut self.bg_hud,
            4,
            11,
            "Mode",
            Some(diff.label()),
            selected == 2,
            blink,
            true,
        );
        draw_menu_row(
            &mut self.bg_hud,
            4,
            12,
            "BGM",
            Some(bgm_label),
            selected == 3,
            blink,
            true,
        );
        draw_menu_row(
            &mut self.bg_hud,
            4,
            13,
            "How to Play",
            None,
            selected == 4,
            blink,
            false,
        );

        draw_divider(&mut self.bg_hud, 4, 25, 14);

        draw_text(&mut self.bg_hud, 5, 15, "Hi Score", FontColor::Cyan);
        draw_u32_right(
            &mut self.bg_hud,
            15,
            24,
            15,
            save.high_score,
            FontColor::Ivory,
        );

        draw_text(&mut self.bg_hud, 5, 16, "Max Chain", FontColor::Crimson);
        draw_u32_right(
            &mut self.bg_hud,
            16,
            24,
            16,
            save.best_chain as u32,
            FontColor::Gold,
        );

        draw_text(
            &mut self.bg_hud,
            3,
            19,
            "A:Play  L/R:Opt  Sel:BGM",
            FontColor::Ivory,
        );
    }

    pub fn draw_controls_overlay(&mut self) {
        draw_box(&mut self.bg_overlay, 1, 1, 28, 18, &tile_ids::MODAL_CARD);
        draw_text_centered(&mut self.bg_overlay, 15, 2, "How to Play", FontColor::Gold);
        draw_divider(&mut self.bg_overlay, 2, 27, 3);

        draw_text(
            &mut self.bg_overlay,
            3,
            4,
            "D-Pad  Move fighter",
            FontColor::Ivory,
        );
        draw_text(
            &mut self.bg_overlay,
            3,
            5,
            "A      Twin laser",
            FontColor::Ivory,
        );
        draw_text(
            &mut self.bg_overlay,
            3,
            6,
            "B / L  Flip polarity",
            FontColor::Cyan,
        );
        draw_text(
            &mut self.bg_overlay,
            3,
            7,
            "R      Homing ultimate",
            FontColor::Gold,
        );
        draw_text(
            &mut self.bg_overlay,
            3,
            8,
            "Sel    Switch BGM track",
            FontColor::Ivory,
        );
        draw_text(
            &mut self.bg_overlay,
            3,
            9,
            "Start  Pause mission",
            FontColor::Ivory,
        );

        draw_divider(&mut self.bg_overlay, 2, 27, 10);

        draw_text(
            &mut self.bg_overlay,
            3,
            11,
            "Same color shot = Absorb",
            FontColor::Cyan,
        );
        draw_text(
            &mut self.bg_overlay,
            3,
            12,
            "Other shot/ship = Dodge!",
            FontColor::Crimson,
        );
        draw_text(
            &mut self.bg_overlay,
            3,
            13,
            "3 same kills = Chain+Chg",
            FontColor::Gold,
        );
        draw_text(
            &mut self.bg_overlay,
            3,
            14,
            "Full bar -> R: Overdrive",
            FontColor::Gold,
        );

        draw_text_centered(
            &mut self.bg_overlay,
            15,
            16,
            "Press A or B to close",
            FontColor::Ivory,
        );
    }

    // =========================================================================
    // Full-Width Scrolling 2-Layer Chapter Maps & Slim 1-Row Top HUD
    // =========================================================================

    pub fn draw_chapter_static(&mut self, chapter: Chapter) {
        self.bg_deep.set_scroll_pos((0, 0));
        self.bg_near.set_scroll_pos((0, 0));
        self.bg_hud.set_scroll_pos((0, 0));
        self.bg_overlay.set_scroll_pos((0, 0));
        self.bg_overlay.clear_all();
        self.bg_hud.clear_all();

        self.populate_chapter_parallax(chapter);
        self.draw_top_bar_shell();
        self.hud_cache = HudCache::INVALID;
        self.pause_cache = PauseCache::INVALID;
    }

    fn populate_chapter_parallax(&mut self, chapter: Chapter) {
        for y in 0..32 {
            for x in 0..32 {
                let deep_tile = match chapter {
                    Chapter::Ideal => {
                        let band = (y + (x / 6) * 3) & 15;
                        match band {
                            2 => match x & 3 {
                                0 => tile_ids::C1_CLD_TL,
                                1 | 2 => tile_ids::C1_CLD_TOP,
                                _ => tile_ids::C1_CLD_TR,
                            },
                            3 => tile_ids::C1_CLD_MID,
                            4 => tile_ids::C1_CLD_DARK,
                            5 => match x & 3 {
                                0 => tile_ids::C1_CLD_BL,
                                _ => tile_ids::C1_CLD_BOT,
                            },
                            10 if (x + y) % 5 == 0 => tile_ids::C1_CLD_WISP,
                            _ => {
                                if (x * 7 + y * 13) % 19 == 0 {
                                    tile_ids::C1_SKY_HAZE
                                } else {
                                    tile_ids::C1_SKY_DEEP
                                }
                            }
                        }
                    }
                    Chapter::Trial => {
                        if x == 5 || x == 24 {
                            tile_ids::C2_PIPE
                        } else if (y & 7) == 3 && (x == 10 || x == 19) {
                            tile_ids::C2_VENT
                        } else if (8..=21).contains(&x) && ((x + y) & 1) == 0 {
                            tile_ids::C2_GRATE
                        } else {
                            tile_ids::C2_ABYSS
                        }
                    }
                    Chapter::Faith => {
                        let h = ((x * 37) ^ (y * 73)) & 31;
                        match h {
                            0 => tile_ids::C3_NEBULA,
                            3 => tile_ids::C3_STAR_0,
                            9 => tile_ids::C3_STAR_1,
                            17 => tile_ids::C3_STAR_2,
                            25 => tile_ids::C3_STAR_3,
                            _ => tile_ids::C3_SPACE,
                        }
                    }
                };
                self.bg_deep.set_tile_raw(x, y, deep_tile);

                // Near parallax architecture framing the full 30-tile screen (x=1 & x=28)
                let near_tile: Option<usize> = match chapter {
                    Chapter::Ideal => {
                        if x == 1 {
                            Some(tile_ids::C1_RAIL_L)
                        } else if x == 28 {
                            Some(tile_ids::C1_RAIL_R)
                        } else if (y & 15) == 7 && (x == 2 || x == 27) {
                            Some(tile_ids::C1_TRUSS)
                        } else if (y & 15) == 0 && (x == 2 || x == 3 || x == 26 || x == 27) {
                            Some(tile_ids::C1_BEAM_H)
                        } else if (y & 15) == 8 && (x == 14 || x == 15) {
                            Some(tile_ids::C1_DECK)
                        } else {
                            None
                        }
                    }
                    Chapter::Trial => {
                        if x == 0 || x == 29 {
                            Some(tile_ids::C2_PILLAR)
                        } else if (y & 7) == 0 && (x == 1 || x == 2 || x == 27 || x == 28) {
                            Some(tile_ids::C2_GANTRY)
                        } else if (y & 15) == 10 && (x == 1 || x == 28) {
                            Some(tile_ids::C2_ARMOR_DECK)
                        } else {
                            None
                        }
                    }
                    Chapter::Faith => {
                        if (x == 1 || x == 28) && (y & 3) != 3 {
                            Some(tile_ids::C3_MONOLITH)
                        } else if (y & 15) == 4 && (x == 2 || x == 3 || x == 26 || x == 27) {
                            Some(tile_ids::C3_ARCH)
                        } else if (y & 15) == 12 && (x == 14 || x == 15) {
                            Some(tile_ids::C3_HEX_DECK)
                        } else {
                            None
                        }
                    }
                };

                if let Some(t) = near_tile {
                    self.bg_near.set_tile_raw(x, y, t);
                } else {
                    self.bg_near.clear_tile_raw(x, y);
                }
            }
        }
        self.bg_deep.cache.fill(TILE_UNKNOWN);
        self.bg_near.cache.fill(TILE_UNKNOWN);
    }

    /// Minimal 1-row (8 px) top HUD strip across `x = 0..30`, leaving 240x152 open sky!
    fn draw_top_bar_shell(&mut self) {
        for x in 0..SCREEN_TILES_W {
            self.bg_hud.set_tile(x, 0, tile_ids::TILE_DARK_WELL);
        }
        self.bg_hud.set_tile(0, 0, tile_ids::TILE_LIFE_ICON);
        self.bg_hud.set_tile(2, 0, tile_ids::TILE_HUD_SEP);
        self.bg_hud.set_tile(10, 0, tile_ids::TILE_HUD_SEP);
        self.bg_hud.set_tile(17, 0, tile_ids::TILE_HUD_SEP);
    }

    /// Dirty-tracked slim top HUD + unmistakable full-charge indicator + tactical cues & boss bar.
    pub fn draw_play_dynamic(&mut self, game: &GameState, _save: &SaveData, fx: &FxState) {
        let c = &mut self.hud_cache;
        let force = !c.valid;

        // 1. Lives icon & count (`x = 0..=1`, crimson warning when at final life)
        if force || c.lives != game.lives {
            c.lives = game.lives;
            let low = game.lives <= 1;
            self.bg_hud.set_tile(
                0,
                0,
                if low {
                    tile_ids::TILE_LIFE_LOW
                } else {
                    tile_ids::TILE_LIFE_ICON
                },
            );
            let digit = b'0' + game.lives.min(9);
            self.bg_hud.set_tile(
                1,
                0,
                tile_ids::glyph_tile(
                    digit,
                    if low {
                        FontColor::Crimson
                    } else {
                        FontColor::Cyan
                    },
                ),
            );
        }

        // 2. Score (`x = 3..=9`, 7 digits right-aligned)
        if force || c.score != fx.displayed_score {
            c.score = fx.displayed_score;
            draw_u32_right(
                &mut self.bg_hud,
                3,
                9,
                0,
                fx.displayed_score,
                FontColor::Ivory,
            );
        }

        // 3. 3-Slot Chain Tracker (`x = 11..=13`) + Chain Multiplier (`x = 14..=16`)
        if force || c.chain_slots != game.chain_slots {
            c.chain_slots = game.chain_slots;
            for s in 0..3i32 {
                let t = match game.chain_slots[s as usize] {
                    None => tile_ids::TILE_CHAIN_EMPTY,
                    Some(Polarity::White) => tile_ids::TILE_CHAIN_WHITE,
                    Some(Polarity::Black) => tile_ids::TILE_CHAIN_BLACK,
                };
                self.bg_hud.set_tile(11 + s, 0, t);
            }
        }
        if force || c.chain_count != game.chain_count {
            c.chain_count = game.chain_count;
            if game.chain_count > 0 {
                let n = (game.chain_count as u32).min(99);
                draw_text(&mut self.bg_hud, 14, 0, "x", FontColor::Gold);
                if n < 10 {
                    self.bg_hud.set_tile(
                        15,
                        0,
                        tile_ids::glyph_tile(b'0' + (n as u8), FontColor::Gold),
                    );
                    self.bg_hud.set_tile(16, 0, tile_ids::TILE_DARK_WELL);
                } else {
                    draw_u32_right(&mut self.bg_hud, 15, 16, 0, n, FontColor::Gold);
                }
            } else {
                for x in 14..=16 {
                    self.bg_hud.set_tile(x, 0, tile_ids::TILE_DARK_WELL);
                }
            }
        }

        // 4. Polarity Emblem (`x = 18`) + 6-tile Gauge (`x = 19..=24`) + Charge Prompt (`x = 25..=29`)
        let stocks = game.homing_stocks();
        let is_max = game.is_energy_full();
        let pulse = if is_max {
            ((fx.tick >> 3) & 1) == 0
        } else {
            false
        };

        let pol_changed = force || c.polarity != game.polarity;
        if pol_changed {
            c.polarity = game.polarity;
            let icon = if game.polarity == Polarity::White {
                tile_ids::TILE_POL_WHITE
            } else {
                tile_ids::TILE_POL_BLACK
            };
            self.bg_hud.set_tile(18, 0, icon);
        }

        if force || pol_changed || c.energy != game.energy || c.charge_pulse != pulse {
            c.energy = game.energy;
            c.charge_pulse = pulse;

            if is_max {
                // FULL CHARGE: blazing animated Gold <-> White-Gold bar!
                let full_tile = if pulse {
                    tile_ids::TILE_GAUGE_MAX_FLASH
                } else {
                    tile_ids::TILE_GAUGE_GOLD_BASE + 8
                };
                for seg in 0..6i32 {
                    self.bg_hud.set_tile(19 + seg, 0, full_tile);
                }
                let col = if pulse {
                    FontColor::Ivory
                } else {
                    FontColor::Gold
                };
                draw_text(&mut self.bg_hud, 25, 0, "R:MAX", col);
            } else {
                // Charging: clean polarity-colored fill with dark track for exact progress read
                let fill_px = ENERGY_TO_PX[(game.energy as usize).min(MAX_ENERGY as usize)] as i32;
                let gauge_base = if game.polarity == Polarity::White {
                    tile_ids::TILE_GAUGE_WHITE_BASE
                } else {
                    tile_ids::TILE_GAUGE_BLACK_BASE
                };
                for seg in 0..6i32 {
                    let seg_fill = (fill_px - (seg << 3)).clamp(0, 8) as usize;
                    self.bg_hud.set_tile(19 + seg, 0, gauge_base + seg_fill);
                }

                if stocks > 0 {
                    let col = if game.polarity == Polarity::White {
                        FontColor::Cyan
                    } else {
                        FontColor::Crimson
                    };
                    self.bg_hud.set_tile(25, 0, tile_ids::TILE_DARK_WELL);
                    draw_text(&mut self.bg_hud, 26, 0, "R:", FontColor::Gold);
                    self.bg_hud
                        .set_tile(28, 0, tile_ids::glyph_tile(b'0' + stocks.min(9), col));
                    self.bg_hud.set_tile(29, 0, tile_ids::TILE_DARK_WELL);
                } else {
                    for x in 25..=29 {
                        self.bg_hud.set_tile(x, 0, tile_ids::TILE_DARK_WELL);
                    }
                }
            }
        }

        // 5. Centered Playfield Banner / Boss Warning / Slim Row-1 Boss Bar or Tactical Cue
        let desired_banner = if game.boss_warning_timer > 0 {
            BannerState::BossWarning(((fx.tick >> 3) & 1) == 0)
        } else if game.boss_active {
            BannerState::BossHud
        } else if game.banner_timer > 0 {
            BannerState::ChapterBanner
        } else if game.cue != TacticalCue::None && game.cue_timer > 0 {
            let cue_flash = game.cue == TacticalCue::MaxReady && ((fx.tick >> 3) & 1) == 0;
            BannerState::Cue(game.cue, cue_flash)
        } else {
            BannerState::None
        };

        if force || c.banner != desired_banner {
            match c.banner {
                BannerState::ChapterBanner | BannerState::BossWarning(_) => {
                    if !matches!(
                        desired_banner,
                        BannerState::ChapterBanner | BannerState::BossWarning(_)
                    ) {
                        for y in 7..12 {
                            for x in 4..26 {
                                self.bg_hud.clear_tile(x, y);
                            }
                        }
                    }
                }
                BannerState::BossHud | BannerState::Cue(_, _) => {
                    let clear_row1 = match (c.banner, desired_banner) {
                        (BannerState::Cue(prev, _), BannerState::Cue(next, _)) => prev != next,
                        (BannerState::BossHud, BannerState::BossHud) => false,
                        _ => true,
                    };
                    if clear_row1 {
                        for x in 0..SCREEN_TILES_W {
                            self.bg_hud.clear_tile(x, 1);
                        }
                    }
                }
                BannerState::None => {}
            }

            c.banner = desired_banner;
            match desired_banner {
                BannerState::BossWarning(flash) => {
                    let haz = if flash {
                        tile_ids::TILE_HAZARD_A
                    } else {
                        tile_ids::TILE_HAZARD_B
                    };
                    for x in 6..24 {
                        self.bg_hud.set_tile(x, 8, haz);
                        self.bg_hud.set_tile(x, 10, haz);
                        self.bg_hud.set_tile(x, 9, tile_ids::TILE_SOLID_BLACK);
                    }
                    draw_text_centered(
                        &mut self.bg_hud,
                        15,
                        9,
                        "Warning: Boss!",
                        if flash {
                            FontColor::Gold
                        } else {
                            FontColor::Crimson
                        },
                    );
                }
                BannerState::ChapterBanner => {
                    draw_box(&mut self.bg_hud, 4, 7, 22, 5, &tile_ids::MODAL_CARD);
                    draw_text_centered(
                        &mut self.bg_hud,
                        15,
                        8,
                        game.chapter.name(),
                        FontColor::Gold,
                    );
                    draw_text_centered(
                        &mut self.bg_hud,
                        15,
                        10,
                        game.chapter.subtitle(),
                        FontColor::Cyan,
                    );
                }
                BannerState::BossHud => {
                    for x in 0..SCREEN_TILES_W {
                        self.bg_hud.set_tile(x, 1, tile_ids::TILE_CUE_BG);
                    }
                    draw_text(
                        &mut self.bg_hud,
                        1,
                        1,
                        game.chapter.boss_name(),
                        FontColor::Crimson,
                    );
                    c.boss_hp = -1;
                    c.boss_secs = u16::MAX;
                }
                BannerState::Cue(cue, flash) => {
                    let msg = cue.text();
                    let len = msg.len() as i32;
                    let start_x = ((SCREEN_TILES_W - len) / 2).clamp(1, 28);
                    let pill_l = (start_x - 1).max(0);
                    let pill_r = (start_x + len).min(SCREEN_TILES_W - 1);
                    for x in 0..SCREEN_TILES_W {
                        if x >= pill_l && x <= pill_r {
                            self.bg_hud.set_tile(x, 1, tile_ids::TILE_DARK_WELL);
                        } else {
                            self.bg_hud.clear_tile(x, 1);
                        }
                    }
                    let color = match cue {
                        TacticalCue::MaxReady => {
                            let cap_col = if flash {
                                FontColor::Gold
                            } else {
                                FontColor::Ivory
                            };
                            self.bg_hud
                                .set_tile(pill_l, 1, tile_ids::glyph_tile(b'>', cap_col));
                            self.bg_hud
                                .set_tile(pill_r, 1, tile_ids::glyph_tile(b'<', cap_col));
                            if flash {
                                FontColor::Ivory
                            } else {
                                FontColor::Gold
                            }
                        }
                        TacticalCue::DodgeHulls => FontColor::Crimson,
                        TacticalCue::ChainTrio => FontColor::Gold,
                        _ => FontColor::Cyan,
                    };
                    draw_text(&mut self.bg_hud, start_x, 1, msg, color);
                }
                BannerState::None => {}
            }
        }

        if desired_banner == BannerState::BossHud {
            let secs = (((game.boss_timer as u32) * 1093) >> 16) as u16;
            if c.boss_secs != secs {
                c.boss_secs = secs;
                draw_u32_right(&mut self.bg_hud, 27, 29, 1, secs as u32, FontColor::Gold);
            }
            if c.boss_hp != game.boss_hp {
                c.boss_hp = game.boss_hp;
                let max_hp = game.boss_max_hp.max(1) as i32;
                let hp = game.boss_hp.clamp(0, game.boss_max_hp) as i32;
                let bar_px = (hp * 128) / max_hp; // 16 tiles = 128 px
                for seg in 0..16i32 {
                    let f = (bar_px - (seg << 3)).clamp(0, 8) as usize;
                    self.bg_hud
                        .set_tile(10 + seg, 1, tile_ids::TILE_BOSS_HP_BASE + f);
                }
            }
        }

        c.valid = true;
    }

    // =========================================================================
    // Centered Modal Overlays (Pause, Chapter Clear, Game Over)
    // =========================================================================

    pub fn draw_pause_overlay(&mut self, save: &SaveData, selected: usize, tick: u32) {
        let blink = ((tick >> 4) & 1) == 0;
        let next = PauseCache {
            valid: true,
            selected,
            bgm_track: save.bgm_track,
            bgm_muted: save.bgm_muted,
            sfx_muted: save.sfx_muted,
            blink,
        };
        if self.pause_cache == next {
            return;
        }
        let first_open = !self.pause_cache.valid;
        self.pause_cache = next;

        if first_open {
            draw_box(&mut self.bg_overlay, 4, 3, 22, 14, &tile_ids::MODAL_CARD);
            draw_text_centered(&mut self.bg_overlay, 15, 4, "Paused", FontColor::Gold);
            draw_divider(&mut self.bg_overlay, 5, 24, 5);
            draw_divider(&mut self.bg_overlay, 5, 24, 13);
            draw_text_centered(
                &mut self.bg_overlay,
                15,
                14,
                "B / Start : Resume",
                FontColor::Cyan,
            );
        }

        let bgm_val = if save.bgm_muted {
            "Off"
        } else {
            track_name(save.bgm_track)
        };
        let sfx_val = if save.sfx_muted { "Off" } else { "On" };

        draw_menu_row(
            &mut self.bg_overlay,
            6,
            7,
            "Resume",
            None,
            selected == 0,
            blink,
            false,
        );
        draw_menu_row(
            &mut self.bg_overlay,
            6,
            8,
            "BGM",
            Some(bgm_val),
            selected == 1,
            blink,
            true,
        );
        draw_menu_row(
            &mut self.bg_overlay,
            6,
            9,
            "SFX",
            Some(sfx_val),
            selected == 2,
            blink,
            true,
        );
        draw_menu_row(
            &mut self.bg_overlay,
            6,
            10,
            "Restart",
            None,
            selected == 3,
            blink,
            false,
        );
        draw_menu_row(
            &mut self.bg_overlay,
            6,
            11,
            "Title",
            None,
            selected == 4,
            blink,
            false,
        );
    }

    pub fn draw_chapter_clear_overlay(&mut self, game: &GameState, final_victory: bool) {
        draw_box(&mut self.bg_overlay, 4, 2, 22, 16, &tile_ids::MODAL_CARD);
        if final_victory {
            draw_text_centered(&mut self.bg_overlay, 15, 3, "All Clear!!", FontColor::Gold);
        } else {
            draw_text_centered(&mut self.bg_overlay, 15, 3, "Stage Clear!", FontColor::Gold);
        }
        draw_text_centered(
            &mut self.bg_overlay,
            15,
            4,
            game.chapter.name(),
            FontColor::Cyan,
        );
        draw_divider(&mut self.bg_overlay, 5, 24, 5);

        draw_text(&mut self.bg_overlay, 6, 7, "Score", FontColor::Ivory);
        draw_u32_right(
            &mut self.bg_overlay,
            14,
            23,
            7,
            game.chapter_score(),
            FontColor::Ivory,
        );

        draw_text(&mut self.bg_overlay, 6, 8, "Max Chain", FontColor::Ivory);
        draw_u32_right(
            &mut self.bg_overlay,
            18,
            23,
            8,
            game.chapter_max_chain as u32,
            FontColor::Gold,
        );

        draw_text(&mut self.bg_overlay, 6, 9, "Absorbed", FontColor::Cyan);
        draw_u32_right(
            &mut self.bg_overlay,
            17,
            23,
            9,
            game.chapter_absorbed,
            FontColor::Cyan,
        );

        draw_divider(&mut self.bg_overlay, 5, 24, 10);

        draw_text(&mut self.bg_overlay, 6, 12, "Rank Grade", FontColor::Gold);
        self.bg_overlay.set_tile(21, 12, tile_ids::TILE_STAR);
        draw_text(
            &mut self.bg_overlay,
            22,
            12,
            rank_letter(game.chapter_rank()),
            FontColor::Gold,
        );

        draw_divider(&mut self.bg_overlay, 5, 24, 14);

        if final_victory {
            draw_text_centered(
                &mut self.bg_overlay,
                15,
                15,
                "A: Title Screen",
                FontColor::Ivory,
            );
        } else {
            draw_text_centered(
                &mut self.bg_overlay,
                15,
                15,
                "A: Next Chapter",
                FontColor::Cyan,
            );
        }
    }

    pub fn draw_game_over_overlay(&mut self, game: &GameState, is_new_best: bool) {
        draw_box(&mut self.bg_overlay, 5, 3, 20, 14, &tile_ids::MODAL_CARD);
        draw_text_centered(&mut self.bg_overlay, 15, 4, "Game Over", FontColor::Crimson);
        if is_new_best {
            draw_text_centered(&mut self.bg_overlay, 15, 5, "New Record!", FontColor::Gold);
            draw_divider(&mut self.bg_overlay, 6, 23, 6);
        } else {
            draw_divider(&mut self.bg_overlay, 6, 23, 5);
        }

        draw_text(&mut self.bg_overlay, 7, 8, "Score", FontColor::Ivory);
        draw_u32_right(
            &mut self.bg_overlay,
            14,
            22,
            8,
            game.score,
            FontColor::Ivory,
        );

        draw_text(&mut self.bg_overlay, 7, 9, "Max Chain", FontColor::Gold);
        draw_u32_right(
            &mut self.bg_overlay,
            17,
            22,
            9,
            game.max_chain as u32,
            FontColor::Gold,
        );

        draw_divider(&mut self.bg_overlay, 6, 23, 11);
        draw_text(&mut self.bg_overlay, 7, 13, "A:Retry", FontColor::Cyan);
        draw_text(&mut self.bg_overlay, 16, 13, "B:Title", FontColor::Ivory);
    }

    // =========================================================================
    // Frame Commit (Backgrounds + 128-OAM Budgeted Sprites)
    // =========================================================================

    pub fn show(
        &mut self,
        frame: &mut GraphicsFrame<'_>,
        mode: ScreenMode,
        game: &GameState,
        fx: &FxState,
    ) {
        if mode != ScreenMode::Title {
            let (sx, sy) = fx.shake_offset();
            let scroll = game.scroll_y as i32;
            self.bg_deep.set_scroll_pos((sx, (-(scroll >> 1)) + sy));
            self.bg_near.set_scroll_pos((sx, (-scroll) + sy));
        }

        self.bg_deep.show(frame);
        self.bg_near.show(frame);
        self.bg_hud.show(frame);
        self.bg_overlay.show(frame);

        if mode == ScreenMode::Title {
            // Subtle flanking dual-polarity fighters gently bobbing on the title margins
            let bob_l = (sin256((fx.tick.wrapping_mul(3)) as u8) * 3) >> 8;
            let bob_r = (sin256((fx.tick.wrapping_mul(3).wrapping_add(128)) as u8) * 3) >> 8;
            let mut left_ship = Object::new(self.player_vram[0].clone());
            left_ship
                .set_pos((2, 92 + bob_l))
                .set_priority(Priority::P2);
            left_ship.show(frame);
            let mut right_ship = Object::new(self.player_vram[3].clone());
            right_ship
                .set_pos((222, 92 + bob_r))
                .set_priority(Priority::P2);
            right_ship.show(frame);
            return;
        }

        // 1. Popup Badge (1 sprite)
        if fx.badge.active && mode == ScreenMode::Playing {
            let mut obj = Object::new(self.badge_vram[fx.badge.frame].clone());
            obj.set_pos(((fx.badge.x as i32) - 16, (fx.badge.y_fp >> 8) - 8))
                .set_priority(Priority::P2);
            obj.show(frame);
        }

        // 2. Enemy Bullets (topmost combat sprites, up to 52)
        for b in game.bullets.iter() {
            if !b.active {
                continue;
            }
            let bx = (b.x_fp >> FP_SHIFT) - 4;
            let by = (b.y_fp >> FP_SHIFT) - 4;
            if !(-12..=PLAYFIELD_W + 4).contains(&bx) || !(-12..=168).contains(&by) {
                continue;
            }
            let base = match b.style {
                BulletStyle::Orb => 0,
                BulletStyle::Needle => 2,
                BulletStyle::Pulse => 4,
            };
            let idx = base + b.polarity.as_u8() as usize;
            let mut obj = Object::new(self.bullet_vram[idx].clone());
            obj.set_pos((bx, by)).set_priority(Priority::P2);
            obj.show(frame);
        }

        // 3. Player Ship + On-Ship Homing Charge Orbs + Polarity Ring/Aura (up to 4 sprites)
        if !game.game_over {
            let blink_hide = game.invuln_timer > 0 && (game.invuln_timer & 2) != 0;
            let cx = game.player_x_fp >> FP_SHIFT;
            let cy = game.player_y_fp >> FP_SHIFT;
            let px = cx - 8;
            let py = cy - 8;

            if !blink_hide {
                let base = if game.polarity == Polarity::White {
                    0
                } else {
                    3
                };
                let bank_off = if game.player_bank < 0 {
                    1
                } else if game.player_bank > 0 {
                    2
                } else {
                    0
                };
                let mut ship = Object::new(self.player_vram[base + bank_off].clone());
                ship.set_pos((px, py)).set_priority(Priority::P2);
                ship.show(frame);

                // Unmistakable in-world FULL CHARGE golden wing-lock halo (never bullet-shaped!)
                if game.is_energy_full() {
                    let halo_idx = if ((fx.tick >> 3) & 1) == 0 { 8 } else { 9 };
                    let mut halo = Object::new(self.player_vram[halo_idx].clone());
                    halo.set_pos((px, py)).set_priority(Priority::P2);
                    halo.show(frame);
                }
            }

            if game.polarity_ring_timer > 0 {
                let ring_vram = if game.polarity_ring_timer > 3 {
                    let idx = if game.polarity == Polarity::White {
                        6
                    } else {
                        7
                    };
                    &self.player_vram[idx]
                } else {
                    let idx = if game.polarity == Polarity::White {
                        2
                    } else {
                        3
                    };
                    &self.shot_vram[idx]
                };
                let mut ring = Object::new(ring_vram.clone());
                ring.set_pos((px, py)).set_priority(Priority::P2);
                ring.show(frame);
            } else if game.absorb_aura_timer > 0 {
                let aura_idx = if game.polarity == Polarity::White {
                    2
                } else {
                    3
                };
                let mut aura = Object::new(self.shot_vram[aura_idx].clone());
                aura.set_pos((px, py)).set_priority(Priority::P2);
                aura.show(frame);
            }
        }

        // 4. Explosions & Impact/Absorb Sparks
        for ex in fx.explosions.iter() {
            if !ex.active || ex.delay > 0 {
                continue;
            }
            let mut obj = Object::new(self.fx16_vram[ex.sprite_frame()].clone());
            obj.set_pos(((ex.x as i32) - 8, (ex.y as i32) - 8))
                .set_priority(Priority::P2);
            obj.show(frame);
        }
        for sp in fx.sparks.iter() {
            if !sp.active {
                continue;
            }
            let idx = 10 + sp.polarity.as_u8() as usize;
            let mut obj = Object::new(self.bullet_vram[idx].clone());
            obj.set_pos(((sp.x_fp >> 8) - 4, (sp.y_fp >> 8) - 4))
                .set_priority(Priority::P2);
            obj.show(frame);
        }

        // 5. Curved Homing Lasers + Separated Plasma Trails
        let mut trails_drawn = 0usize;
        for h in game.homing.iter() {
            if !h.active {
                continue;
            }
            let hx = (h.x_fp >> FP_SHIFT) - 4;
            let hy = (h.y_fp >> FP_SHIFT) - 4;
            let head_idx = 6 + h.polarity.as_u8() as usize;
            let mut obj = Object::new(self.bullet_vram[head_idx].clone());
            obj.set_pos((hx, hy)).set_priority(Priority::P2);
            obj.show(frame);

            if h.age >= 2 && trails_drawn < 8 {
                let tx = ((h.x_fp - (h.vx_fp << 1)) >> FP_SHIFT) - 4;
                let ty = ((h.y_fp - (h.vy_fp << 1)) >> FP_SHIFT) - 4;
                let trail_idx = 8 + h.polarity.as_u8() as usize;
                let mut t_obj = Object::new(self.bullet_vram[trail_idx].clone());
                t_obj.set_pos((tx, ty)).set_priority(Priority::P2);
                t_obj.show(frame);
                trails_drawn += 1;
            }
        }

        // 6. Player Primary Twin Lasers
        for s in game.shots.iter() {
            if !s.active {
                continue;
            }
            let idx = s.polarity.as_u8() as usize;
            let mut obj = Object::new(self.shot_vram[idx].clone());
            obj.set_pos(((s.x_fp >> FP_SHIFT) - 8, (s.y_fp >> FP_SHIFT) - 8))
                .set_priority(Priority::P2);
            obj.show(frame);
        }

        // 7. Enemies & Chapter Bosses
        for e in game.enemies.iter() {
            if !e.active {
                continue;
            }
            let pol = e.polarity.as_u8() as usize;
            let ex = e.x_fp >> FP_SHIFT;
            let recoil = if e.hit_flash >= 2 && !e.kind.is_boss() {
                -1
            } else {
                0
            };
            let ey = (e.y_fp >> FP_SHIFT) + recoil;

            if e.kind.is_large() {
                let base = match e.kind {
                    EnemyKind::Frigate => 0,
                    EnemyKind::MidBoss => 2,
                    EnemyKind::BossEbios => 4,
                    EnemyKind::BossButsu => 6,
                    EnemyKind::BossStone => 8,
                    _ => 0,
                };
                let mut obj = Object::new(self.enemy32_vram[base + pol].clone());
                obj.set_pos((ex - 16, ey - 16)).set_priority(Priority::P2);
                obj.show(frame);
            } else {
                let base = match e.kind {
                    EnemyKind::Scout => 0,
                    EnemyKind::Interceptor => 2,
                    EnemyKind::Spinner => 4,
                    EnemyKind::TurretPod => 6,
                    EnemyKind::RivalKarasu => 8,
                    EnemyKind::Vanguard => 10,
                    _ => 0,
                };
                let mut obj = Object::new(self.enemy16_vram[base + pol].clone());
                obj.set_pos((ex - 8, ey - 8)).set_priority(Priority::P2);
                obj.show(frame);
            }
        }
    }
}

// =============================================================================
// Tilemap Drawing Helpers
// =============================================================================

fn draw_box(bg: &mut CachedBg, x: i32, y: i32, w: i32, h: i32, slice: &NineSlice) {
    for row in 0..h {
        for col in 0..w {
            let t = match (row == 0, row == h - 1, col == 0, col == w - 1) {
                (true, _, true, _) => slice.tl,
                (true, _, _, true) => slice.tr,
                (true, _, _, _) => slice.t,
                (_, true, true, _) => slice.bl,
                (_, true, _, true) => slice.br,
                (_, true, _, _) => slice.b,
                (_, _, true, _) => slice.l,
                (_, _, _, true) => slice.r,
                _ => slice.c,
            };
            bg.set_tile(x + col, y + row, t);
        }
    }
}

fn draw_text(bg: &mut CachedBg, x: i32, y: i32, text: &str, color: FontColor) {
    for (i, &b) in text.as_bytes().iter().enumerate() {
        bg.set_tile(x + i as i32, y, tile_ids::glyph_tile(b, color));
    }
}

fn draw_text_centered(bg: &mut CachedBg, center_x: i32, y: i32, text: &str, color: FontColor) {
    let start_x = center_x - ((text.len() as i32) / 2);
    draw_text(bg, start_x, y, text, color);
}

fn draw_divider(bg: &mut CachedBg, x0: i32, x1: i32, y: i32) {
    for x in x0..=x1 {
        bg.set_tile(x, y, tile_ids::TILE_MODAL_DIV);
    }
}

#[allow(clippy::too_many_arguments)]
fn draw_menu_row(
    bg: &mut CachedBg,
    x: i32,
    y: i32,
    label: &str,
    val: Option<&str>,
    selected: bool,
    blink: bool,
    show_arrows: bool,
) {
    if selected && blink {
        bg.set_tile(x, y, tile_ids::TILE_CURSOR);
    } else {
        bg.set_tile(x, y, tile_ids::TILE_DARK_WELL);
    }
    let col = if selected {
        FontColor::Gold
    } else {
        FontColor::Ivory
    };
    draw_text(bg, x + 2, y, label, col);
    if let Some(v) = val {
        let vx = x + 11;
        for dx in 0..8 {
            bg.set_tile(vx + dx, y, tile_ids::TILE_DARK_WELL);
        }
        if selected && show_arrows {
            bg.set_tile(vx, y, tile_ids::glyph_tile(b'<', FontColor::Gold));
            draw_text(bg, vx + 1, y, v, FontColor::Cyan);
            let right_arrow_x = vx + 1 + (v.len() as i32);
            bg.set_tile(
                right_arrow_x,
                y,
                tile_ids::glyph_tile(b'>', FontColor::Gold),
            );
        } else {
            draw_text(
                bg,
                vx + 1,
                y,
                v,
                if selected {
                    FontColor::Cyan
                } else {
                    FontColor::Ivory
                },
            );
        }
    }
}

fn draw_u32_right(
    bg: &mut CachedBg,
    left_x: i32,
    right_x: i32,
    y: i32,
    mut val: u32,
    color: FontColor,
) {
    let mut digits = [b'0'; 10];
    let mut len = 0usize;
    if val == 0 {
        len = 1;
    } else {
        while val > 0 && len < digits.len() {
            digits[len] = b'0' + (val % 10) as u8;
            val /= 10;
            len += 1;
        }
    }
    let start_x = right_x - (len as i32) + 1;
    for x in left_x..start_x {
        bg.set_tile(x, y, tile_ids::glyph_tile(b' ', color));
    }
    for (i, &ch) in digits.iter().enumerate().take(len) {
        let x = right_x - i as i32;
        if x >= left_x {
            bg.set_tile(x, y, tile_ids::glyph_tile(ch, color));
        }
    }
}
