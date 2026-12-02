//! Core types, hardware-budgeted pool limits, polarity rules, and audio/FX event flags.

use crate::math::FP_SHIFT;

/// Playfield dimensions in pixels (`22x20` tiles on the left side of the 240x160 GBA screen).
pub const PLAYFIELD_W: i32 = 176;
pub const PLAYFIELD_H: i32 = 160;
pub const PLAYFIELD_W_FP: i32 = PLAYFIELD_W << FP_SHIFT;
pub const PLAYFIELD_H_FP: i32 = PLAYFIELD_H << FP_SHIFT;

pub const NUM_CHAPTERS: usize = 3;
pub const BGM_TRACK_COUNT: u8 = 4;

/// Energy absorbed per homing laser stock (6 absorbed bullets = 1 homing laser).
pub const ENERGY_PER_STOCK: u8 = 6;
/// Maximum homing laser stocks (12 simultaneous lasers, matching arcade Ikaruga!).
pub const MAX_HOMING_STOCKS: u8 = 12;
pub const MAX_ENERGY: u8 = ENERGY_PER_STOCK * MAX_HOMING_STOCKS; // 72

/// Strict OAM-safe entity pool capacities (total sprites always <= 124 < 128 GBA OAM slots).
pub const MAX_PLAYER_SHOTS: usize = 12;
pub const MAX_HOMING_BOLTS: usize = 12;
pub const MAX_ENEMIES: usize = 24;
pub const MAX_BULLETS: usize = 52;
pub const MAX_EXPLOSIONS: usize = 10;

/// Dual polarity at the heart of Ikaruga.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Polarity {
    White = 0,
    Black = 1,
}

impl Polarity {
    #[inline]
    pub const fn flip(self) -> Self {
        match self {
            Self::White => Self::Black,
            Self::Black => Self::White,
        }
    }

    #[inline]
    pub const fn as_u8(self) -> u8 {
        self as u8
    }

    #[inline]
    pub const fn from_u8(v: u8) -> Self {
        if v & 1 == 0 {
            Self::White
        } else {
            Self::Black
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Difficulty {
    Easy = 0,
    Normal = 1,
    Hard = 2,
}

impl Difficulty {
    pub const fn from_u8(v: u8) -> Self {
        match v {
            0 => Self::Easy,
            2 => Self::Hard,
            _ => Self::Normal,
        }
    }

    pub const fn label(self) -> &'static str {
        match self {
            Self::Easy => "EASY",
            Self::Normal => "NORMAL",
            Self::Hard => "HARD",
        }
    }

    pub const fn starting_lives(self) -> u8 {
        match self {
            Self::Easy => 5,
            Self::Normal => 3,
            Self::Hard => 3,
        }
    }

    pub const fn revenge_bullets(self) -> u8 {
        match self {
            Self::Easy => 0,
            Self::Normal => 2,
            Self::Hard => 3,
        }
    }

    /// Bullet speed scale in Q0.8 (`256 = 1.0x`).
    pub const fn bullet_speed_scale(self) -> i32 {
        match self {
            Self::Easy => 210,
            Self::Normal => 256,
            Self::Hard => 300,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Chapter {
    Ideal = 0,
    Trial = 1,
    Faith = 2,
}

impl Chapter {
    pub const fn from_u8(v: u8) -> Self {
        match v {
            1 => Self::Trial,
            2 => Self::Faith,
            _ => Self::Ideal,
        }
    }

    pub const fn as_u8(self) -> u8 {
        self as u8
    }

    pub const fn name(self) -> &'static str {
        match self {
            Self::Ideal => "CH1 IDEAL",
            Self::Trial => "CH2 TRIAL",
            Self::Faith => "CH3 FAITH",
        }
    }

    pub const fn short_name(self) -> &'static str {
        match self {
            Self::Ideal => "IDEAL",
            Self::Trial => "TRIAL",
            Self::Faith => "FAITH",
        }
    }

    pub const fn boss_name(self) -> &'static str {
        match self {
            Self::Ideal => "AETHER",
            Self::Trial => "VORTEX",
            Self::Faith => "MONOLITH",
        }
    }

    pub const fn next(self) -> Option<Self> {
        match self {
            Self::Ideal => Some(Self::Trial),
            Self::Trial => Some(Self::Faith),
            Self::Faith => None,
        }
    }
}

pub const fn track_name(track: u8) -> &'static str {
    match track % BGM_TRACK_COUNT {
        0 => "IDEAL",
        1 => "TRIAL",
        2 => "FAITH",
        _ => "APEX",
    }
}

/// Chapter Clear rank grade (`0 = none, 1 = C, 2 = B, 3 = A, 4 = S`).
pub const fn rank_letter(rank: u8) -> &'static str {
    match rank {
        4 => "S",
        3 => "A",
        2 => "B",
        1 => "C",
        _ => "-",
    }
}

/// Per-frame player control state passed into `GameState::step`.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct InputState {
    pub dx: i8,
    pub dy: i8,
    pub fire: bool,
    pub switch_polarity: bool,
    pub release_homing: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum BulletStyle {
    Orb = 0,
    Needle = 1,
    Pulse = 2,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum EnemyKind {
    Scout = 0,
    Interceptor = 1,
    Spinner = 2,
    TurretPod = 3,
    RivalKarasu = 4,
    Vanguard = 5,
    Frigate = 6,
    MidBoss = 7,
    BossEbios = 8,
    BossButsu = 9,
    BossStone = 10,
}

impl EnemyKind {
    #[inline]
    pub const fn is_large(self) -> bool {
        matches!(
            self,
            Self::Frigate | Self::MidBoss | Self::BossEbios | Self::BossButsu | Self::BossStone
        )
    }

    #[inline]
    pub const fn is_boss(self) -> bool {
        matches!(self, Self::BossEbios | Self::BossButsu | Self::BossStone)
    }

    #[inline]
    pub const fn hitbox_radius(self) -> i32 {
        match self {
            Self::Scout | Self::Interceptor => 7,
            Self::Spinner | Self::TurretPod | Self::RivalKarasu | Self::Vanguard => 8,
            Self::Frigate | Self::MidBoss => 13,
            Self::BossEbios | Self::BossButsu | Self::BossStone => 15,
        }
    }

    #[inline]
    pub const fn base_score(self) -> u32 {
        match self {
            Self::Scout => 200,
            Self::Interceptor => 300,
            Self::Spinner => 500,
            Self::TurretPod => 400,
            Self::Vanguard => 600,
            Self::Frigate => 1_200,
            Self::MidBoss | Self::RivalKarasu => 5_000,
            Self::BossEbios => 15_000,
            Self::BossButsu => 25_000,
            Self::BossStone => 50_000,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ExplosionEvent {
    pub x: i16,
    pub y: i16,
    pub polarity: Polarity,
    pub large: bool,
}

impl ExplosionEvent {
    pub const EMPTY: Self = Self {
        x: 0,
        y: 0,
        polarity: Polarity::White,
        large: false,
    };
}

/// Frame events emitted by `GameState::step` for the GBA audio & particle layer.
#[derive(Clone, Copy, Debug)]
pub struct StepEvents {
    pub switched_to: Option<Polarity>,
    pub fired_shot: bool,
    pub launched_homing: bool,
    pub absorbed_count: u8,
    pub absorb_x: i16,
    pub absorb_y: i16,
    pub enemy_hit: bool,
    pub hit_x: i16,
    pub hit_y: i16,
    pub hit_polarity: Polarity,
    pub enemy_killed: bool,
    pub chain_awarded: u16,
    pub chain_bonus: u32,
    pub max_chain_hit: bool,
    pub energy_full: bool,
    pub extend_awarded: bool,
    pub player_hit: bool,
    pub boss_warning: bool,
    pub boss_phase_break: bool,
    pub chapter_cleared: bool,
    pub game_over: bool,
    pub explosions: [ExplosionEvent; MAX_EXPLOSIONS],
    pub explosion_count: u8,
}

impl StepEvents {
    pub const fn empty() -> Self {
        Self {
            switched_to: None,
            fired_shot: false,
            launched_homing: false,
            absorbed_count: 0,
            absorb_x: 0,
            absorb_y: 0,
            enemy_hit: false,
            hit_x: 0,
            hit_y: 0,
            hit_polarity: Polarity::White,
            enemy_killed: false,
            chain_awarded: 0,
            chain_bonus: 0,
            max_chain_hit: false,
            energy_full: false,
            extend_awarded: false,
            player_hit: false,
            boss_warning: false,
            boss_phase_break: false,
            chapter_cleared: false,
            game_over: false,
            explosions: [ExplosionEvent::EMPTY; MAX_EXPLOSIONS],
            explosion_count: 0,
        }
    }

    pub fn push_explosion(&mut self, x: i32, y: i32, polarity: Polarity, large: bool) {
        let idx = self.explosion_count as usize;
        if idx < MAX_EXPLOSIONS {
            self.explosions[idx] = ExplosionEvent {
                x: x as i16,
                y: y as i16,
                polarity,
                large,
            };
            self.explosion_count += 1;
        }
    }
}
