//! Combat visual FX: fixed-pool snappy explosions (with staggered large bursts),
//! inward absorb sparks, impact hit glints, arcade popup badges, damped rumble shake,
//! and zero-division rolling score counter.

use polar_core::{Polarity, StepEvents, XorShift32};

use crate::tile_ids;

pub const MAX_FX_EXPLOSIONS: usize = 8;
pub const MAX_FX_SPARKS: usize = 10;

#[derive(Clone, Copy)]
pub struct ExplosionFx {
    pub active: bool,
    pub x: i16,
    pub y: i16,
    pub polarity: Polarity,
    pub delay: u8,
    pub age: u8,
    pub max_age: u8,
}

impl ExplosionFx {
    pub const EMPTY: Self = Self {
        active: false,
        x: 0,
        y: 0,
        polarity: Polarity::White,
        delay: 0,
        age: 0,
        max_age: 10,
    };

    /// Zero-division 4-frame explosion progression (`age` in `0..max_age`).
    #[inline]
    pub fn sprite_frame(&self) -> usize {
        let base = if self.polarity == Polarity::White {
            0
        } else {
            4
        };
        let q = self.max_age >> 2;
        let stage = if self.age < q {
            0
        } else if self.age < (q << 1) {
            1
        } else if self.age < (q + (q << 1)) {
            2
        } else {
            3
        };
        base + stage
    }
}

#[derive(Clone, Copy)]
pub struct SparkFx {
    pub active: bool,
    pub x_fp: i32,
    pub y_fp: i32,
    pub vx_fp: i32,
    pub vy_fp: i32,
    pub polarity: Polarity,
    pub age: u8,
    pub max_age: u8,
}

impl SparkFx {
    pub const EMPTY: Self = Self {
        active: false,
        x_fp: 0,
        y_fp: 0,
        vx_fp: 0,
        vy_fp: 0,
        polarity: Polarity::White,
        age: 0,
        max_age: 6,
    };
}

#[derive(Clone, Copy)]
pub struct PopupBadge {
    pub active: bool,
    pub frame: usize,
    pub x: i16,
    pub y_fp: i32,
    pub timer: u8,
}

impl PopupBadge {
    pub const EMPTY: Self = Self {
        active: false,
        frame: 0,
        x: 0,
        y_fp: 0,
        timer: 0,
    };
}

pub struct FxState {
    pub explosions: [ExplosionFx; MAX_FX_EXPLOSIONS],
    pub sparks: [SparkFx; MAX_FX_SPARKS],
    pub badge: PopupBadge,
    pub shake_timer: u8,
    pub shake_mag: i32,
    pub displayed_score: u32,
    pub tick: u32,
    rng: XorShift32,
}

impl FxState {
    pub fn new(seed: u32) -> Self {
        Self {
            explosions: [ExplosionFx::EMPTY; MAX_FX_EXPLOSIONS],
            sparks: [SparkFx::EMPTY; MAX_FX_SPARKS],
            badge: PopupBadge::EMPTY,
            shake_timer: 0,
            shake_mag: 0,
            displayed_score: 0,
            tick: 0,
            rng: XorShift32::new(seed ^ 0x55AA_1234),
        }
    }

    pub fn reset(&mut self, score: u32) {
        self.explosions = [ExplosionFx::EMPTY; MAX_FX_EXPLOSIONS];
        self.sparks = [SparkFx::EMPTY; MAX_FX_SPARKS];
        self.badge = PopupBadge::EMPTY;
        self.shake_timer = 0;
        self.shake_mag = 0;
        self.displayed_score = score;
    }

    fn push_explosion(&mut self, x: i16, y: i16, polarity: Polarity, delay: u8, max_age: u8) {
        for slot in self.explosions.iter_mut() {
            if !slot.active {
                *slot = ExplosionFx {
                    active: true,
                    x,
                    y,
                    polarity,
                    delay,
                    age: 0,
                    max_age,
                };
                return;
            }
        }
    }

    pub fn spawn_explosion(&mut self, x: i16, y: i16, polarity: Polarity, large: bool) {
        self.push_explosion(x, y, polarity, 0, if large { 14 } else { 10 });
        if large {
            // Staggered secondary bursts for crisp arcade cruiser/boss destruction!
            self.push_explosion(x - 9, y - 6, polarity, 3, 12);
            self.push_explosion(x + 9, y + 6, polarity, 6, 12);
        }
    }

    /// Spawns a crisp energy spark pulling inward from absorbed bullet toward the ship.
    pub fn spawn_absorb_spark(
        &mut self,
        x: i16,
        y: i16,
        target_x: i16,
        target_y: i16,
        polarity: Polarity,
    ) {
        for slot in self.sparks.iter_mut() {
            if !slot.active {
                let vx = ((target_x - x) as i32) << 5;
                let vy = ((target_y - y) as i32) << 5;
                *slot = SparkFx {
                    active: true,
                    x_fp: (x as i32) << 8,
                    y_fp: (y as i32) << 8,
                    vx_fp: vx,
                    vy_fp: vy,
                    polarity,
                    age: 0,
                    max_age: 7,
                };
                return;
            }
        }
    }

    /// Spawns a tight 5-frame impact spark on enemy hit (zero division, replaces enemy flicker!).
    pub fn spawn_hit_spark(&mut self, x: i16, y: i16, polarity: Polarity) {
        for slot in self.sparks.iter_mut() {
            if !slot.active {
                let r = self.rng.next_u32();
                let jx = ((r & 7) as i16) - 4;
                let jy = (((r >> 3) & 7) as i16) - 4;
                let vx = (((r >> 6) & 255) as i32) - 128;
                let vy = (((r >> 14) & 127) as i32) + 80;
                *slot = SparkFx {
                    active: true,
                    x_fp: ((x + jx) as i32) << 8,
                    y_fp: ((y + jy) as i32) << 8,
                    vx_fp: vx,
                    vy_fp: vy,
                    polarity,
                    age: 0,
                    max_age: 5,
                };
                return;
            }
        }
    }

    pub fn show_badge(&mut self, frame: usize, x: i16, y: i16) {
        self.badge = PopupBadge {
            active: true,
            frame,
            x: x.clamp(24, 216),
            y_fp: (y.clamp(22, 130) as i32) << 8,
            timer: 30,
        };
    }

    pub fn ingest_events(&mut self, ev: &StepEvents, player_x: i16, player_y: i16, pol: Polarity) {
        for i in 0..ev.explosion_count as usize {
            let ex = ev.explosions[i];
            self.spawn_explosion(ex.x, ex.y, ex.polarity, ex.large);
            if ex.large {
                self.trigger_shake(6, 2);
            }
        }

        if ev.absorbed_count > 0 {
            self.spawn_absorb_spark(ev.absorb_x, ev.absorb_y, player_x, player_y, pol);
        }

        if ev.enemy_hit && !ev.enemy_killed {
            self.spawn_hit_spark(ev.hit_x, ev.hit_y, ev.hit_polarity);
        }

        if ev.player_hit {
            self.trigger_shake(10, 2);
        } else if ev.launched_max_homing {
            self.trigger_shake(6, 2);
        }
        if ev.boss_phase_break {
            self.trigger_shake(9, 2);
            self.show_badge(tile_ids::BADGE_BREAK, 120, 56);
        } else if ev.extend_awarded {
            self.show_badge(tile_ids::BADGE_EXTEND, player_x, player_y - 16);
        } else if ev.energy_full {
            self.show_badge(tile_ids::BADGE_FULL, player_x, player_y - 18);
        } else if ev.max_chain_hit {
            self.show_badge(tile_ids::BADGE_MAX, player_x, player_y - 18);
        } else if ev.chain_awarded > 0 {
            self.show_badge(tile_ids::BADGE_CHAIN, player_x, player_y - 18);
        } else if ev.chapter_cleared {
            self.show_badge(tile_ids::BADGE_CLEAR, 120, 64);
        }
    }

    pub fn trigger_shake(&mut self, frames: u8, mag: i32) {
        if frames >= self.shake_timer {
            self.shake_timer = frames;
            self.shake_mag = mag;
        }
    }

    /// Damped background-only rumble offset (decays smoothly to 1 px before stopping).
    #[inline]
    pub fn shake_offset(&self) -> (i32, i32) {
        if self.shake_timer == 0 {
            return (0, 0);
        }
        let m = if self.shake_timer <= 3 {
            1
        } else {
            self.shake_mag
        };
        match self.tick & 3 {
            0 => (m, 0),
            1 => (-m, m),
            2 => (0, -m),
            _ => (m, -m),
        }
    }

    pub fn update(&mut self, target_score: u32) {
        self.tick = self.tick.wrapping_add(1);

        if self.displayed_score < target_score {
            let diff = target_score - self.displayed_score;
            let step = (diff >> 2).max(50).min(diff);
            self.displayed_score += step;
        } else {
            self.displayed_score = target_score;
        }

        if self.shake_timer > 0 {
            self.shake_timer -= 1;
        }

        for ex in self.explosions.iter_mut() {
            if !ex.active {
                continue;
            }
            if ex.delay > 0 {
                ex.delay -= 1;
            } else {
                ex.age += 1;
                if ex.age >= ex.max_age {
                    ex.active = false;
                }
            }
        }

        for sp in self.sparks.iter_mut() {
            if sp.active {
                sp.x_fp += sp.vx_fp;
                sp.y_fp += sp.vy_fp;
                sp.age += 1;
                if sp.age >= sp.max_age {
                    sp.active = false;
                }
            }
        }

        if self.badge.active {
            self.badge.y_fp -= 112;
            if self.badge.timer > 0 {
                self.badge.timer -= 1;
            } else {
                self.badge.active = false;
            }
        }
    }
}
