//! 4-layer GBA tilemap + 128-OAM budgeted sprite renderer for Polar Wing (240x160).
//!
//! Optimized for locked 60 FPS on ARM7TDMI:
//! - Dirty-tracked HUD, banner, and menu caches ensure zero redundant `agb` VRAM/tile
//!   allocator mutations and zero software divisions on steady frames.
//! - GBA OAM draw order places bullets and player ship cleanly in front of polarity
//!   rings, trails, explosions, and enemies, while `Priority::P2` hardware-clips all
//!   playfield sprites behind `BG1` HUD and `BG0` modals.

use agb::display::{
    object::{Object, SpriteVram},
    tile_data::TileData,
    tiled::{RegularBackground, RegularBackgroundSize, TileFormat, TileSetting},
    GraphicsFrame, Priority,
};
use polar_core::{
    rank_letter, track_name, BulletStyle, Chapter, Difficulty, EnemyKind, GameState, Polarity,
    SaveData, FP_SHIFT, MAX_ENERGY, PLAYFIELD_W,
};

use crate::assets::{backgrounds, sprites};
use crate::fx::FxState;
use crate::tile_ids::{self, FontColor, NineSlice};

pub const SCREEN_TILES_W: i32 = 30;
pub const SCREEN_TILES_H: i32 = 20;
const HUD_X: i32 = 22; // Playfield = 0..22 tiles (176px), HUD = 22..30 tiles (64px)
const CACHE_LEN: usize = (SCREEN_TILES_W * SCREEN_TILES_H) as usize;
const TILE_BLANK: u16 = 0xFFFE;
const TILE_UNKNOWN: u16 = 0xFFFF;

/// Precomputed `floor((energy * 56) / 72)` for `energy = 0..=72` (zero runtime division!).
const ENERGY_TO_PX: [u8; (MAX_ENERGY as usize) + 1] = {
    let mut lut = [0u8; (MAX_ENERGY as usize) + 1];
    let mut i = 0usize;
    while i <= MAX_ENERGY as usize {
        lut[i] = ((i * 56) / (MAX_ENERGY as usize)) as u8;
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
}

#[derive(Clone, Copy, PartialEq, Eq)]
struct HudCache {
    valid: bool,
    score: u32,
    high_score: u32,
    polarity: Polarity,
    chain_count: u16,
    max_chain: u16,
    chain_slots: [Option<Polarity>; 3],
    energy: u8,
    lives: u8,
    chapter: Chapter,
    difficulty: Difficulty,
    bgm_track: u8,
    bgm_muted: bool,
    banner: BannerState,
    boss_hp: i16,
    boss_secs: u16,
}

impl HudCache {
    const INVALID: Self = Self {
        valid: false,
        score: u32::MAX,
        high_score: u32::MAX,
        polarity: Polarity::White,
        chain_count: u16::MAX,
        max_chain: u16::MAX,
        chain_slots: [None; 3],
        energy: u8::MAX,
        lives: u8::MAX,
        chapter: Chapter::Ideal,
        difficulty: Difficulty::Normal,
        bgm_track: u8::MAX,
        bgm_muted: false,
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
    player_vram: [SpriteVram; 8],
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
            "OFF"
        } else {
            track_name(save.bgm_track)
        };
        let ch_rec = save.chapters[chosen_chapter.as_u8() as usize];

        draw_menu_row(
            &mut self.bg_hud,
            5,
            9,
            "PLAY ARCADE",
            None,
            selected == 0,
            blink,
        );
        draw_menu_row(
            &mut self.bg_hud,
            5,
            10,
            "CHAPTER",
            Some(chosen_chapter.short_name()),
            selected == 1,
            blink,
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
            5,
            11,
            "MODE",
            Some(diff.label()),
            selected == 2,
            blink,
        );
        draw_menu_row(
            &mut self.bg_hud,
            5,
            12,
            "BGM",
            Some(bgm_label),
            selected == 3,
            blink,
        );
        draw_menu_row(
            &mut self.bg_hud,
            5,
            13,
            "CONTROLS",
            None,
            selected == 4,
            blink,
        );

        draw_text(&mut self.bg_hud, 5, 15, "HI SCORE", FontColor::Cyan);
        draw_u32_right(
            &mut self.bg_hud,
            15,
            24,
            15,
            save.high_score,
            FontColor::Ivory,
        );

        draw_text(&mut self.bg_hud, 5, 16, "MAX CHAIN", FontColor::Crimson);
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
            4,
            17,
            "A:FIRE B/L:POL R:HOM",
            FontColor::Ivory,
        );
    }

    pub fn draw_controls_overlay(&mut self) {
        draw_box(&mut self.bg_overlay, 2, 2, 26, 16, &tile_ids::MODAL_CARD);
        draw_text(&mut self.bg_overlay, 8, 3, "COMBAT MANUAL", FontColor::Gold);
        draw_text(
            &mut self.bg_overlay,
            4,
            5,
            "DPAD  MOVE FIGHTER",
            FontColor::Ivory,
        );
        draw_text(
            &mut self.bg_overlay,
            4,
            6,
            "A     TWIN LASER",
            FontColor::Ivory,
        );
        draw_text(
            &mut self.bg_overlay,
            4,
            7,
            "B / L SWITCH POLARITY",
            FontColor::Cyan,
        );
        draw_text(
            &mut self.bg_overlay,
            4,
            8,
            "R     HOMING LASERS",
            FontColor::Crimson,
        );
        draw_text(
            &mut self.bg_overlay,
            4,
            9,
            "SEL   CYCLE BGM TRACK",
            FontColor::Ivory,
        );
        draw_text(
            &mut self.bg_overlay,
            4,
            10,
            "START PAUSE MISSION",
            FontColor::Ivory,
        );

        draw_text(
            &mut self.bg_overlay,
            4,
            12,
            "SAME COLOR: ABSORB!",
            FontColor::Cyan,
        );
        draw_text(
            &mut self.bg_overlay,
            4,
            13,
            "OPPOSITE:   2X DAMAGE",
            FontColor::Crimson,
        );
        draw_text(
            &mut self.bg_overlay,
            4,
            14,
            "3 SAME KILLS = CHAIN!",
            FontColor::Gold,
        );
        draw_text(
            &mut self.bg_overlay,
            7,
            16,
            "PRESS A/B TO CLOSE",
            FontColor::Ivory,
        );
    }

    // =========================================================================
    // Scrolling 2-Layer Chapter Maps & Static Tactical HUD
    // =========================================================================

    pub fn draw_chapter_static(&mut self, chapter: Chapter) {
        self.bg_deep.set_scroll_pos((0, 0));
        self.bg_near.set_scroll_pos((0, 0));
        self.bg_hud.set_scroll_pos((0, 0));
        self.bg_overlay.set_scroll_pos((0, 0));
        self.bg_overlay.clear_all();
        self.bg_hud.clear_all();

        self.populate_chapter_parallax(chapter);
        self.draw_hud_static_shell();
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
                        if x == 4 || x == 17 {
                            tile_ids::C2_PIPE
                        } else if (y & 7) == 3 && (x == 8 || x == 13) {
                            tile_ids::C2_VENT
                        } else if (6..=15).contains(&x) && ((x + y) & 1) == 0 {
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

                let near_tile: Option<usize> = match chapter {
                    Chapter::Ideal => {
                        if x == 1 {
                            Some(tile_ids::C1_RAIL_L)
                        } else if x == 20 {
                            Some(tile_ids::C1_RAIL_R)
                        } else if (y & 15) == 7 && (x == 2 || x == 19) {
                            Some(tile_ids::C1_TRUSS)
                        } else if (y & 15) == 0 && x > 1 && x < 20 && !(5..=16).contains(&x) {
                            Some(tile_ids::C1_BEAM_H)
                        } else if (y & 15) == 8 && (x == 10 || x == 11) {
                            Some(tile_ids::C1_DECK)
                        } else {
                            None
                        }
                    }
                    Chapter::Trial => {
                        if x == 0 || x == 21 {
                            Some(tile_ids::C2_PILLAR)
                        } else if (y & 7) == 0 && (x == 1 || x == 2 || x == 19 || x == 20) {
                            Some(tile_ids::C2_GANTRY)
                        } else if (y & 15) == 10 && (x == 1 || x == 20) {
                            Some(tile_ids::C2_ARMOR_DECK)
                        } else {
                            None
                        }
                    }
                    Chapter::Faith => {
                        if (x == 1 || x == 20) && (y & 3) != 3 {
                            Some(tile_ids::C3_MONOLITH)
                        } else if (y & 15) == 4 && (x == 2 || x == 3 || x == 18 || x == 19) {
                            Some(tile_ids::C3_ARCH)
                        } else if (y & 15) == 12 && (x == 10 || x == 11) {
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

    fn draw_hud_static_shell(&mut self) {
        for y in 0..SCREEN_TILES_H {
            self.bg_hud
                .set_tile(HUD_X, y, tile_ids::TILE_PLAYFIELD_BORDER);
            for x in (HUD_X + 1)..SCREEN_TILES_W {
                self.bg_hud.set_tile(x, y, tile_ids::TILE_DARK_WELL);
            }
        }

        draw_text(&mut self.bg_hud, HUD_X + 1, 0, "SCORE  ", FontColor::Cyan);
        draw_text(&mut self.bg_hud, HUD_X + 1, 2, "H", FontColor::Gold);
        draw_hud_divider(&mut self.bg_hud, 3);

        draw_text(&mut self.bg_hud, HUD_X + 1, 4, "POLAR ", FontColor::Ivory);
        draw_hud_divider(&mut self.bg_hud, 6);

        draw_text(&mut self.bg_hud, HUD_X + 1, 7, "CHAIN", FontColor::Gold);
        draw_text(&mut self.bg_hud, HUD_X + 1, 9, "MAX ", FontColor::Ivory);
        draw_hud_divider(&mut self.bg_hud, 10);

        draw_text(&mut self.bg_hud, HUD_X + 1, 11, "LASER", FontColor::Cyan);
        draw_hud_divider(&mut self.bg_hud, 13);

        draw_text(&mut self.bg_hud, HUD_X + 1, 14, "SHIPS  ", FontColor::Ivory);
        draw_hud_divider(&mut self.bg_hud, 16);
        draw_hud_divider(&mut self.bg_hud, 19);
    }

    /// Dirty-tracked HUD & banner update: zero VRAM writes or divisions on unchanged fields!
    pub fn draw_play_dynamic(&mut self, game: &GameState, save: &SaveData, fx: &FxState) {
        let c = &mut self.hud_cache;
        let force = !c.valid;

        // 1. Score & High Score
        if force || c.score != fx.displayed_score {
            c.score = fx.displayed_score;
            draw_u32_right(
                &mut self.bg_hud,
                HUD_X + 1,
                29,
                1,
                fx.displayed_score,
                FontColor::Ivory,
            );
        }
        let clamped_hi = game.high_score.min(999_999);
        if force || c.high_score != clamped_hi {
            c.high_score = clamped_hi;
            draw_u32_right(
                &mut self.bg_hud,
                HUD_X + 2,
                29,
                2,
                clamped_hi,
                FontColor::Gold,
            );
        }

        // 2. Polarity Indicator
        let pol_changed = force || c.polarity != game.polarity;
        if pol_changed {
            c.polarity = game.polarity;
            if game.polarity == Polarity::White {
                self.bg_hud.set_tile(29, 4, tile_ids::TILE_POL_WHITE);
                draw_text(&mut self.bg_hud, HUD_X + 1, 5, "WHITE  ", FontColor::Cyan);
            } else {
                self.bg_hud.set_tile(29, 4, tile_ids::TILE_POL_BLACK);
                draw_text(
                    &mut self.bg_hud,
                    HUD_X + 1,
                    5,
                    "BLACK  ",
                    FontColor::Crimson,
                );
            }
        }

        // 3. Chain Count, 3-Slot Tracker & Max Chain
        if force || c.chain_count != game.chain_count {
            c.chain_count = game.chain_count;
            draw_u32_right(
                &mut self.bg_hud,
                HUD_X + 6,
                29,
                7,
                game.chain_count as u32,
                FontColor::Gold,
            );
        }
        if force || c.chain_slots != game.chain_slots {
            c.chain_slots = game.chain_slots;
            for s in 0..3i32 {
                let t = match game.chain_slots[s as usize] {
                    None => tile_ids::TILE_CHAIN_EMPTY,
                    Some(Polarity::White) => tile_ids::TILE_CHAIN_WHITE,
                    Some(Polarity::Black) => tile_ids::TILE_CHAIN_BLACK,
                };
                self.bg_hud.set_tile(HUD_X + 2 + s * 2, 8, t);
            }
        }
        if force || c.max_chain != game.max_chain {
            c.max_chain = game.max_chain;
            draw_u32_right(
                &mut self.bg_hud,
                HUD_X + 5,
                29,
                9,
                game.max_chain as u32,
                FontColor::Ivory,
            );
        }

        // 4. Homing Laser Stock & Smooth 56-px Energy Bar (zero division via LUT!)
        if force || pol_changed || c.energy != game.energy {
            c.energy = game.energy;
            let stocks = game.homing_stocks();
            draw_u32_right(
                &mut self.bg_hud,
                HUD_X + 6,
                29,
                11,
                stocks as u32,
                if stocks > 0 {
                    FontColor::Gold
                } else {
                    FontColor::Ivory
                },
            );
            let fill_px = ENERGY_TO_PX[(game.energy as usize).min(MAX_ENERGY as usize)] as i32;
            let gauge_base = if game.polarity == Polarity::White {
                tile_ids::TILE_GAUGE_WHITE_BASE
            } else {
                tile_ids::TILE_GAUGE_BLACK_BASE
            };
            for seg in 0..7i32 {
                let seg_fill = (fill_px - (seg << 3)).clamp(0, 8) as usize;
                self.bg_hud
                    .set_tile(HUD_X + 1 + seg, 12, gauge_base + seg_fill);
            }
        }

        // 5. Remaining Lives
        if force || c.lives != game.lives {
            c.lives = game.lives;
            let shown_lives = game.lives.min(7) as i32;
            for i in 0..7i32 {
                let t = if i < shown_lives {
                    tile_ids::TILE_LIFE_ICON
                } else {
                    tile_ids::TILE_DARK_WELL
                };
                self.bg_hud.set_tile(HUD_X + 1 + i, 15, t);
            }
        }

        // 6. Chapter & Difficulty + BGM Footer (only updated on actual change!)
        if force || c.chapter != game.chapter || c.difficulty != game.difficulty {
            c.chapter = game.chapter;
            c.difficulty = game.difficulty;
            let diff_ch = match game.difficulty {
                Difficulty::Easy => "E",
                Difficulty::Normal => "N",
                Difficulty::Hard => "H",
            };
            draw_text(
                &mut self.bg_hud,
                HUD_X + 1,
                17,
                game.chapter.short_name(),
                FontColor::Gold,
            );
            draw_text(&mut self.bg_hud, 28, 17, " ", FontColor::Ivory);
            draw_text(&mut self.bg_hud, 29, 17, diff_ch, FontColor::Cyan);
        }

        if force || c.bgm_track != save.bgm_track || c.bgm_muted != save.bgm_muted {
            c.bgm_track = save.bgm_track;
            c.bgm_muted = save.bgm_muted;
            self.bg_hud
                .set_tile(HUD_X + 1, 18, tile_ids::TILE_MUSIC_NOTE);
            let trk = if save.bgm_muted {
                "OFF   "
            } else {
                match save.bgm_track & 3 {
                    0 => "IDEAL ",
                    1 => "TRIAL ",
                    2 => "FAITH ",
                    _ => "APEX  ",
                }
            };
            draw_text(&mut self.bg_hud, HUD_X + 2, 18, trk, FontColor::Ivory);
        }

        // 7. Playfield Banner / Boss Warning / Boss HP Bar (state-tracked: ZERO per-frame clear+redraw!)
        let desired_banner = if game.boss_warning_timer > 0 {
            BannerState::BossWarning(((fx.tick >> 3) & 1) == 0)
        } else if game.boss_active {
            BannerState::BossHud
        } else if game.banner_timer > 0 {
            BannerState::ChapterBanner
        } else {
            BannerState::None
        };

        if force || c.banner != desired_banner {
            // Clear only the region that the previous banner occupied
            match c.banner {
                BannerState::ChapterBanner | BannerState::BossWarning(_) => {
                    if !matches!(
                        desired_banner,
                        BannerState::ChapterBanner | BannerState::BossWarning(_)
                    ) {
                        for y in 8..11 {
                            for x in 2..20 {
                                self.bg_hud.clear_tile(x, y);
                            }
                        }
                    }
                }
                BannerState::BossHud => {
                    if desired_banner != BannerState::BossHud {
                        for y in 0..2 {
                            for x in 1..21 {
                                self.bg_hud.clear_tile(x, y);
                            }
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
                    for x in 2..20 {
                        self.bg_hud.set_tile(x, 8, haz);
                        self.bg_hud.set_tile(x, 10, haz);
                        self.bg_hud.set_tile(x, 9, tile_ids::TILE_SOLID_BLACK);
                    }
                    draw_text(
                        &mut self.bg_hud,
                        4,
                        9,
                        "WARNING: BOSS!",
                        if flash {
                            FontColor::Gold
                        } else {
                            FontColor::Crimson
                        },
                    );
                }
                BannerState::ChapterBanner => {
                    for x in 3..19 {
                        self.bg_hud.set_tile(x, 8, tile_ids::TILE_DARK_WELL);
                        self.bg_hud.set_tile(x, 9, tile_ids::TILE_DARK_WELL);
                    }
                    draw_text(&mut self.bg_hud, 6, 8, game.chapter.name(), FontColor::Gold);
                    draw_text(&mut self.bg_hud, 5, 9, "GET READY!!", FontColor::Cyan);
                }
                BannerState::BossHud => {
                    draw_text(
                        &mut self.bg_hud,
                        1,
                        0,
                        game.chapter.boss_name(),
                        FontColor::Crimson,
                    );
                    c.boss_hp = -1;
                    c.boss_secs = u16::MAX;
                }
                BannerState::None => {}
            }
        }

        if desired_banner == BannerState::BossHud {
            // Fast zero-division approximation of `boss_timer / 60` (`(t * 1093) >> 16`)
            let secs = (((game.boss_timer as u32) * 1093) >> 16) as u16;
            if c.boss_secs != secs {
                c.boss_secs = secs;
                draw_u32_right(&mut self.bg_hud, 17, 20, 0, secs as u32, FontColor::Gold);
            }
            if c.boss_hp != game.boss_hp {
                c.boss_hp = game.boss_hp;
                let max_hp = game.boss_max_hp.max(1) as i32;
                let hp = game.boss_hp.clamp(0, game.boss_max_hp) as i32;
                let bar_px = (hp * 144) / max_hp;
                for seg in 0..18i32 {
                    let f = (bar_px - (seg << 3)).clamp(0, 8) as usize;
                    self.bg_hud
                        .set_tile(2 + seg, 1, tile_ids::TILE_BOSS_HP_BASE + f);
                }
            }
        }

        c.valid = true;
    }

    // =========================================================================
    // Modal Overlays (Pause, Chapter Clear, Game Over)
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
            draw_box(&mut self.bg_overlay, 2, 4, 20, 12, &tile_ids::MODAL_CARD);
            draw_text(&mut self.bg_overlay, 9, 5, "PAUSED", FontColor::Gold);
            draw_text(
                &mut self.bg_overlay,
                5,
                13,
                "B/START:RESUME",
                FontColor::Cyan,
            );
        }

        let bgm_val = if save.bgm_muted {
            "OFF"
        } else {
            track_name(save.bgm_track)
        };
        let sfx_val = if save.sfx_muted { "OFF" } else { "ON" };

        draw_menu_row(
            &mut self.bg_overlay,
            4,
            7,
            "RESUME",
            None,
            selected == 0,
            blink,
        );
        draw_menu_row(
            &mut self.bg_overlay,
            4,
            8,
            "BGM",
            Some(bgm_val),
            selected == 1,
            blink,
        );
        draw_menu_row(
            &mut self.bg_overlay,
            4,
            9,
            "SFX",
            Some(sfx_val),
            selected == 2,
            blink,
        );
        draw_menu_row(
            &mut self.bg_overlay,
            4,
            10,
            "RESTART",
            None,
            selected == 3,
            blink,
        );
        draw_menu_row(
            &mut self.bg_overlay,
            4,
            11,
            "TITLE",
            None,
            selected == 4,
            blink,
        );
    }

    pub fn draw_chapter_clear_overlay(&mut self, game: &GameState, final_victory: bool) {
        draw_box(&mut self.bg_overlay, 2, 3, 20, 14, &tile_ids::MODAL_CARD);
        if final_victory {
            draw_text(&mut self.bg_overlay, 5, 4, "ALL CLEAR!!", FontColor::Gold);
        } else {
            draw_text(&mut self.bg_overlay, 5, 4, "STAGE CLEAR!", FontColor::Gold);
        }
        draw_text(
            &mut self.bg_overlay,
            6,
            5,
            game.chapter.name(),
            FontColor::Cyan,
        );

        draw_text(&mut self.bg_overlay, 4, 7, "SCORE", FontColor::Ivory);
        draw_u32_right(
            &mut self.bg_overlay,
            11,
            19,
            7,
            game.chapter_score(),
            FontColor::Ivory,
        );

        draw_text(&mut self.bg_overlay, 4, 8, "MAX CHAIN", FontColor::Ivory);
        draw_u32_right(
            &mut self.bg_overlay,
            15,
            19,
            8,
            game.chapter_max_chain as u32,
            FontColor::Gold,
        );

        draw_text(&mut self.bg_overlay, 4, 9, "ABSORBED", FontColor::Cyan);
        draw_u32_right(
            &mut self.bg_overlay,
            14,
            19,
            9,
            game.chapter_absorbed,
            FontColor::Cyan,
        );

        draw_text(&mut self.bg_overlay, 4, 11, "RANK GRADE", FontColor::Gold);
        draw_text(
            &mut self.bg_overlay,
            18,
            11,
            rank_letter(game.chapter_rank()),
            FontColor::Gold,
        );

        if final_victory {
            draw_text(
                &mut self.bg_overlay,
                5,
                14,
                "A:TITLE SCREEN",
                FontColor::Ivory,
            );
        } else {
            draw_text(
                &mut self.bg_overlay,
                4,
                14,
                "A:NEXT CHAPTER",
                FontColor::Cyan,
            );
        }
    }

    pub fn draw_game_over_overlay(&mut self, game: &GameState, is_new_best: bool) {
        draw_box(&mut self.bg_overlay, 3, 4, 18, 12, &tile_ids::MODAL_CARD);
        draw_text(&mut self.bg_overlay, 7, 5, "GAME OVER", FontColor::Crimson);
        if is_new_best {
            draw_text(&mut self.bg_overlay, 6, 6, "NEW RECORD!", FontColor::Gold);
        }

        draw_text(&mut self.bg_overlay, 5, 8, "SCORE", FontColor::Ivory);
        draw_u32_right(
            &mut self.bg_overlay,
            11,
            18,
            8,
            game.score,
            FontColor::Ivory,
        );

        draw_text(&mut self.bg_overlay, 5, 9, "CHAIN", FontColor::Gold);
        draw_u32_right(
            &mut self.bg_overlay,
            13,
            18,
            9,
            game.max_chain as u32,
            FontColor::Gold,
        );

        draw_text(&mut self.bg_overlay, 5, 11, "A:RETRY", FontColor::Cyan);
        draw_text(&mut self.bg_overlay, 5, 13, "B:TITLE", FontColor::Ivory);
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
            // Apply damped rumble ONLY to background parallax layers (keeps bullets & player rock-steady!)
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
            return;
        }

        // GBA OAM renders earlier submissions IN FRONT of later submissions!
        // All gameplay sprites share Priority::P2 so they cleanly clip behind BG1 HUD & BG0 modals.

        // 1. Popup Badge (1 sprite)
        if fx.badge.active && mode == ScreenMode::Playing {
            let mut obj = Object::new(self.badge_vram[fx.badge.frame].clone());
            obj.set_pos(((fx.badge.x as i32) - 16, (fx.badge.y_fp >> 8) - 8))
                .set_priority(Priority::P2);
            obj.show(frame);
        }

        // 2. Enemy Bullets (always topmost combat elements! Up to 52 sprites)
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

        // 3. Player Ship IN FRONT OF Polarity Switch Ring / Absorb Aura (up to 2 sprites)
        if !game.game_over {
            let blink_hide = game.invuln_timer > 0 && (game.invuln_timer & 2) != 0;
            let px = (game.player_x_fp >> FP_SHIFT) - 8;
            let py = (game.player_y_fp >> FP_SHIFT) - 8;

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
            }

            if game.polarity_ring_timer > 0 {
                // Crisp 2-stage switch flash behind the fighter: outer halo -> inner aura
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

        // 4. Explosions & Impact/Absorb Sparks (up to 18 sprites)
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

        // 5. Curved Homing Lasers + Clean Separated Plasma Trails (up to 20 sprites)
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
                // Place trail cleanly ~7-8 px behind velocity vector so it forms a sleek ribbon!
                let tx = ((h.x_fp - (h.vx_fp << 1)) >> FP_SHIFT) - 4;
                let ty = ((h.y_fp - (h.vy_fp << 1)) >> FP_SHIFT) - 4;
                let trail_idx = 8 + h.polarity.as_u8() as usize;
                let mut t_obj = Object::new(self.bullet_vram[trail_idx].clone());
                t_obj.set_pos((tx, ty)).set_priority(Priority::P2);
                t_obj.show(frame);
                trails_drawn += 1;
            }
        }

        // 6. Player Primary Twin Lasers (up to 12 sprites)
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

        // 7. Enemies & Chapter Bosses (never vanish on hit; subtle 1px recoil on non-bosses!)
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

fn draw_hud_divider(bg: &mut CachedBg, y: i32) {
    for x in (HUD_X + 1)..SCREEN_TILES_W {
        bg.set_tile(x, y, tile_ids::TILE_HUD_DIVIDER);
    }
}

fn draw_text(bg: &mut CachedBg, x: i32, y: i32, text: &str, color: FontColor) {
    for (i, &b) in text.as_bytes().iter().enumerate() {
        bg.set_tile(x + i as i32, y, tile_ids::glyph_tile(b, color));
    }
}

fn draw_menu_row(
    bg: &mut CachedBg,
    x: i32,
    y: i32,
    label: &str,
    val: Option<&str>,
    selected: bool,
    blink: bool,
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
        for dx in 0..6 {
            bg.set_tile(vx + dx, y, tile_ids::TILE_DARK_WELL);
        }
        draw_text(
            bg,
            vx,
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
