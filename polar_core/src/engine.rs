//! Fixed-point 60 FPS Ikaruga game simulation: dual polarity, bullet absorption,
//! 3-of-a-kind chain scoring, curved homing lasers, revenge bullets, and 3-chapter bosses.

use crate::chapters::{chapter_events, Behavior, SpawnEvent};
use crate::math::{angle_diff, atan2_u8, cos256, sin256, vec_from_angle, XorShift32, FP_SHIFT};
use crate::types::{
    BulletStyle, Chapter, Difficulty, EnemyKind, InputState, Polarity, StepEvents, TacticalCue,
    ENERGY_PER_STOCK, MAX_BULLETS, MAX_ENEMIES, MAX_ENERGY, MAX_HOMING_BOLTS, MAX_PLAYER_SHOTS,
    PLAYFIELD_H_FP, PLAYFIELD_W_FP,
};

/// Player movement speeds in Q24.8 pixels/frame.
const PLAYER_SPEED_ORTHO: i32 = 590; // ~2.30 px/frame
const PLAYER_SPEED_DIAG: i32 = 418; // ~1.63 px/frame
const PLAYER_MARGIN_X: i32 = 10 << FP_SHIFT;
const PLAYER_MARGIN_TOP: i32 = 18 << FP_SHIFT;
const PLAYER_MARGIN_BOT: i32 = 12 << FP_SHIFT;
const PLAYFIELD_CENTER_X: i32 = 120;

/// Player core lethal hitbox radius (tight arcade danmaku 2.5 px core!).
const PLAYER_HIT_RADIUS_PX: i32 = 3;
/// Generous same-polarity bullet absorption radius (8 px around ship).
const PLAYER_ABSORB_RADIUS_PX: i32 = 8;

const PLAYER_SHOT_COOLDOWN: u8 = 4;
const PLAYER_SHOT_SPEED: i32 = 7 << FP_SHIFT;
const HOMING_SPEED: i32 = 1120; // ~4.38 px/frame

const INVULN_RESPAWN_FRAMES: u16 = 135;
const BOSS_WARNING_FRAMES: u16 = 100;
const CHAPTER_BANNER_FRAMES: u16 = 110;
const BOSS_TIMEOUT_FRAMES: u16 = 60 * 55; // 55-second survival fallback

const EXTEND_THRESHOLDS: [u32; 2] = [50_000, 150_000];

#[derive(Clone, Copy, Debug)]
pub struct PlayerShot {
    pub active: bool,
    pub x_fp: i32,
    pub y_fp: i32,
    pub polarity: Polarity,
}

impl PlayerShot {
    pub const EMPTY: Self = Self {
        active: false,
        x_fp: 0,
        y_fp: 0,
        polarity: Polarity::White,
    };
}

#[derive(Clone, Copy, Debug)]
pub struct HomingBolt {
    pub active: bool,
    pub x_fp: i32,
    pub y_fp: i32,
    pub vx_fp: i32,
    pub vy_fp: i32,
    pub angle: u8,
    pub polarity: Polarity,
    pub target_slot: u8,
    pub age: u8,
    pub overdrive: bool,
}

impl HomingBolt {
    pub const EMPTY: Self = Self {
        active: false,
        x_fp: 0,
        y_fp: 0,
        vx_fp: 0,
        vy_fp: 0,
        angle: 192,
        polarity: Polarity::White,
        target_slot: 0xFF,
        age: 0,
        overdrive: false,
    };
}

#[derive(Clone, Copy, Debug)]
pub struct Enemy {
    pub active: bool,
    pub kind: EnemyKind,
    pub polarity: Polarity,
    pub x_fp: i32,
    pub y_fp: i32,
    pub vx_fp: i32,
    pub vy_fp: i32,
    pub home_x_fp: i32,
    pub hp: i16,
    pub max_hp: i16,
    pub hit_flash: u8,
    pub age: u16,
    pub hover_tick: u16,
    pub fire_timer: u16,
    pub phase: u8,
    pub spin_angle: u8,
    pub behavior: Behavior,
}

impl Enemy {
    pub const EMPTY: Self = Self {
        active: false,
        kind: EnemyKind::Scout,
        polarity: Polarity::White,
        x_fp: 0,
        y_fp: 0,
        vx_fp: 0,
        vy_fp: 0,
        home_x_fp: 0,
        hp: 0,
        max_hp: 1,
        hit_flash: 0,
        age: 0,
        hover_tick: 0,
        fire_timer: 0,
        phase: 0,
        spin_angle: 0,
        behavior: Behavior::StraightDown,
    };
}

#[derive(Clone, Copy, Debug)]
pub struct EnemyBullet {
    pub active: bool,
    pub x_fp: i32,
    pub y_fp: i32,
    pub vx_fp: i32,
    pub vy_fp: i32,
    pub polarity: Polarity,
    pub style: BulletStyle,
    pub age: u16,
}

impl EnemyBullet {
    pub const EMPTY: Self = Self {
        active: false,
        x_fp: 0,
        y_fp: 0,
        vx_fp: 0,
        vy_fp: 0,
        polarity: Polarity::White,
        style: BulletStyle::Orb,
        age: 0,
    };
}

pub struct GameState {
    pub chapter: Chapter,
    pub difficulty: Difficulty,
    pub arcade_run: bool,

    // Player state
    pub player_x_fp: i32,
    pub player_y_fp: i32,
    pub player_bank: i8,
    pub polarity: Polarity,
    pub polarity_ring_timer: u8,
    pub absorb_aura_timer: u8,
    pub invuln_timer: u16,
    pub shot_cooldown: u8,
    pub lives: u8,
    pub energy: u8,
    pub homing_queue: u8,
    pub homing_queue_timer: u8,
    pub homing_queue_polarity: Polarity,
    pub homing_queue_overdrive: bool,
    pub homing_side_toggle: bool,

    // Score & iconic Ikaruga 3-of-a-kind Chain state
    pub score: u32,
    pub chapter_start_score: u32,
    pub high_score: u32,
    pub next_extend_idx: u8,
    pub chain_slots: [Option<Polarity>; 3],
    pub chain_slot_count: u8,
    pub chain_count: u16,
    pub max_chain: u16,
    pub chapter_max_chain: u16,
    pub chapter_kills: u32,
    pub chapter_absorbed: u32,
    pub chapter_deaths: u8,
    pub run_kills: u32,
    pub run_absorbed: u32,

    // Stage director & Boss state
    pub stage_frame: u16,
    pub next_event_idx: usize,
    pub scroll_y: u32,
    pub banner_timer: u16,
    pub cue: TacticalCue,
    pub cue_timer: u16,
    cue_flags: u8,
    pub boss_warning_timer: u16,
    pub boss_active: bool,
    pub boss_slot: u8,
    pub boss_hp: i16,
    pub boss_max_hp: i16,
    pub boss_timer: u16,
    pub chapter_clear_delay: u16,
    pub chapter_cleared: bool,
    pub game_over: bool,

    // Entity pools
    pub shots: [PlayerShot; MAX_PLAYER_SHOTS],
    pub homing: [HomingBolt; MAX_HOMING_BOLTS],
    pub enemies: [Enemy; MAX_ENEMIES],
    pub bullets: [EnemyBullet; MAX_BULLETS],

    pub rng: XorShift32,
}

impl GameState {
    pub fn new(
        chapter: Chapter,
        difficulty: Difficulty,
        arcade_run: bool,
        high_score: u32,
        seed: u32,
    ) -> Self {
        Self {
            chapter,
            difficulty,
            arcade_run,
            player_x_fp: PLAYFIELD_CENTER_X << FP_SHIFT,
            player_y_fp: 132 << FP_SHIFT,
            player_bank: 0,
            polarity: Polarity::White,
            polarity_ring_timer: 0,
            absorb_aura_timer: 0,
            invuln_timer: 60,
            shot_cooldown: 0,
            lives: difficulty.starting_lives(),
            energy: 0,
            homing_queue: 0,
            homing_queue_timer: 0,
            homing_queue_polarity: Polarity::White,
            homing_queue_overdrive: false,
            homing_side_toggle: false,
            score: 0,
            chapter_start_score: 0,
            high_score,
            next_extend_idx: 0,
            chain_slots: [None; 3],
            chain_slot_count: 0,
            chain_count: 0,
            max_chain: 0,
            chapter_max_chain: 0,
            chapter_kills: 0,
            chapter_absorbed: 0,
            chapter_deaths: 0,
            run_kills: 0,
            run_absorbed: 0,
            stage_frame: 0,
            next_event_idx: 0,
            scroll_y: 0,
            banner_timer: CHAPTER_BANNER_FRAMES,
            cue: TacticalCue::None,
            cue_timer: 0,
            cue_flags: 0,
            boss_warning_timer: 0,
            boss_active: false,
            boss_slot: 0xFF,
            boss_hp: 0,
            boss_max_hp: 1,
            boss_timer: 0,
            chapter_clear_delay: 0,
            chapter_cleared: false,
            game_over: false,
            shots: [PlayerShot::EMPTY; MAX_PLAYER_SHOTS],
            homing: [HomingBolt::EMPTY; MAX_HOMING_BOLTS],
            enemies: [Enemy::EMPTY; MAX_ENEMIES],
            bullets: [EnemyBullet::EMPTY; MAX_BULLETS],
            rng: XorShift32::new(seed),
        }
    }

    /// Transitions smoothly to the next chapter in an Arcade Run, preserving score, lives & energy.
    pub fn advance_to_chapter(&mut self, next_chapter: Chapter) {
        self.chapter = next_chapter;
        self.player_x_fp = PLAYFIELD_CENTER_X << FP_SHIFT;
        self.player_y_fp = 132 << FP_SHIFT;
        self.player_bank = 0;
        self.invuln_timer = 75;
        self.shot_cooldown = 0;
        self.homing_queue = 0;
        self.homing_queue_overdrive = false;
        self.chapter_start_score = self.score;
        self.chain_slots = [None; 3];
        self.chain_slot_count = 0;
        self.chain_count = 0;
        self.chapter_max_chain = 0;
        self.chapter_kills = 0;
        self.chapter_absorbed = 0;
        self.chapter_deaths = 0;
        self.stage_frame = 0;
        self.next_event_idx = 0;
        self.scroll_y = 0;
        self.banner_timer = CHAPTER_BANNER_FRAMES;
        self.cue = TacticalCue::None;
        self.cue_timer = 0;
        self.boss_warning_timer = 0;
        self.boss_active = false;
        self.boss_slot = 0xFF;
        self.boss_hp = 0;
        self.boss_max_hp = 1;
        self.boss_timer = 0;
        self.chapter_clear_delay = 0;
        self.chapter_cleared = false;
        self.shots = [PlayerShot::EMPTY; MAX_PLAYER_SHOTS];
        self.homing = [HomingBolt::EMPTY; MAX_HOMING_BOLTS];
        self.enemies = [Enemy::EMPTY; MAX_ENEMIES];
        self.bullets = [EnemyBullet::EMPTY; MAX_BULLETS];
    }

    #[inline]
    pub const fn homing_stocks(&self) -> u8 {
        self.energy / ENERGY_PER_STOCK
    }

    #[inline]
    pub const fn is_energy_full(&self) -> bool {
        self.energy >= MAX_ENERGY
    }

    fn gain_energy(&mut self, amount: u8, ev: &mut StepEvents) {
        if amount == 0 {
            return;
        }
        let was_full = self.energy >= MAX_ENERGY;
        self.energy = self.energy.saturating_add(amount).min(MAX_ENERGY);
        if !was_full && self.energy >= MAX_ENERGY {
            ev.energy_full = true;
            if !self.boss_active && self.boss_warning_timer == 0 {
                self.cue = TacticalCue::MaxReady;
                self.cue_timer = 110;
            }
        }
    }

    fn trigger_onboarding_cue(&mut self, bit: u8, cue: TacticalCue, frames: u16) {
        if (self.cue_flags & bit) == 0 {
            self.cue_flags |= bit;
            // Do not stomp an active MaxReady alert
            if self.cue != TacticalCue::MaxReady || self.cue_timer == 0 {
                self.cue = cue;
                self.cue_timer = frames;
            }
        }
    }

    #[inline]
    pub const fn chapter_score(&self) -> u32 {
        self.score.saturating_sub(self.chapter_start_score)
    }

    /// Compute chapter clear rank (`1 = C, 2 = B, 3 = A, 4 = S`).
    pub fn chapter_rank(&self) -> u8 {
        let ch_score = self.chapter_score();
        let no_miss = self.chapter_deaths == 0;
        if (ch_score >= 45_000 && self.chapter_max_chain >= 6)
            || (ch_score >= 35_000 && no_miss && self.chapter_max_chain >= 4)
        {
            4 // S
        } else if ch_score >= 28_000 || (self.chapter_max_chain >= 4 && self.chapter_deaths <= 1) {
            3 // A
        } else if ch_score >= 16_000 || self.chapter_max_chain >= 2 {
            2 // B
        } else {
            1 // C
        }
    }

    fn add_score(&mut self, pts: u32, ev: &mut StepEvents) {
        let scaled = if self.difficulty == Difficulty::Hard {
            pts + (pts >> 1)
        } else {
            pts
        };
        self.score = self.score.saturating_add(scaled);
        if self.score > self.high_score {
            self.high_score = self.score;
        }
        while (self.next_extend_idx as usize) < EXTEND_THRESHOLDS.len()
            && self.score >= EXTEND_THRESHOLDS[self.next_extend_idx as usize]
        {
            self.next_extend_idx += 1;
            if self.lives < 9 {
                self.lives += 1;
                ev.extend_awarded = true;
            }
        }
    }

    /// Step one 60Hz game frame.
    pub fn step(&mut self, input: InputState) -> StepEvents {
        let mut ev = StepEvents::empty();
        if self.game_over || self.chapter_cleared {
            return ev;
        }

        // Scroll background steadily (slightly slower during boss showdown)
        self.scroll_y = self
            .scroll_y
            .wrapping_add(if self.boss_active { 1 } else { 2 });
        if self.banner_timer > 0 {
            self.banner_timer -= 1;
        }
        if self.cue_timer > 0 {
            self.cue_timer -= 1;
            if self.cue_timer == 0 {
                self.cue = TacticalCue::None;
            }
        }
        if self.polarity_ring_timer > 0 {
            self.polarity_ring_timer -= 1;
        }
        if self.absorb_aura_timer > 0 {
            self.absorb_aura_timer -= 1;
        }
        if self.invuln_timer > 0 {
            self.invuln_timer -= 1;
        }

        // Handle post-boss celebration delay before showing Chapter Clear
        if self.chapter_clear_delay > 0 {
            self.chapter_clear_delay -= 1;
            self.update_player_movement(input);
            self.update_shots();
            self.update_homing();
            if self.chapter_clear_delay == 0 {
                let no_miss_bonus = if self.chapter_deaths == 0 { 10_000 } else { 0 };
                if no_miss_bonus > 0 {
                    self.add_score(no_miss_bonus, &mut ev);
                }
                self.chapter_cleared = true;
                ev.chapter_cleared = true;
            }
            return ev;
        }

        // 1. Player movement, polarity switch, fire & homing release
        self.update_player_movement(input);

        if input.switch_polarity {
            self.polarity = self.polarity.flip();
            self.polarity_ring_timer = 6;
            ev.switched_to = Some(self.polarity);
        }

        if self.shot_cooldown > 0 {
            self.shot_cooldown -= 1;
        }
        if input.fire && self.shot_cooldown == 0 && self.spawn_player_shot() {
            self.shot_cooldown = PLAYER_SHOT_COOLDOWN;
            ev.fired_shot = true;
        }

        if input.release_homing && self.homing_queue == 0 {
            let stocks = self.homing_stocks();
            if stocks > 0 {
                let was_max = self.energy >= MAX_ENERGY;
                self.energy = self.energy.saturating_sub(stocks * ENERGY_PER_STOCK);
                self.homing_queue = stocks;
                self.homing_queue_timer = 0;
                self.homing_queue_polarity = self.polarity;
                self.homing_queue_overdrive = was_max;
                ev.launched_homing = true;
                if was_max {
                    ev.launched_max_homing = true;
                    if self.cue == TacticalCue::MaxReady {
                        self.cue = TacticalCue::None;
                        self.cue_timer = 0;
                    }
                }
            }
        }

        if self.homing_queue > 0 {
            if self.homing_queue_timer == 0 {
                self.spawn_one_homing_bolt();
                self.homing_queue -= 1;
                self.homing_queue_timer = 1;
            } else {
                self.homing_queue_timer -= 1;
            }
        }

        // 2. Stage director (with smart fast-forward when wave is cleared early!)
        self.step_stage_director(&mut ev);

        // 3. Update player shots & curved homing lasers
        self.update_shots();
        self.update_homing();

        // 4. Update enemies & enemy firing patterns
        self.update_enemies(&mut ev);

        // 5. Update enemy bullets
        self.update_bullets();

        // 6. Collisions: player shots/homing vs enemies, bullets vs player (absorb/hit), enemy body vs player
        self.resolve_player_offense(&mut ev);
        self.resolve_player_defense(&mut ev);

        // 7. Boss status sync
        if self.boss_active {
            let slot = self.boss_slot as usize;
            if slot < MAX_ENEMIES && self.enemies[slot].active && self.enemies[slot].kind.is_boss()
            {
                self.boss_hp = self.enemies[slot].hp.max(0);
                if self.boss_timer > 0 {
                    self.boss_timer -= 1;
                } else {
                    // Authentic Ikaruga boss timeout: boss self-destructs so survival wins too!
                    let bx = self.enemies[slot].x_fp >> FP_SHIFT;
                    let by = self.enemies[slot].y_fp >> FP_SHIFT;
                    let bpol = self.enemies[slot].polarity;
                    self.enemies[slot].active = false;
                    self.clear_all_enemies_and_bullets(&mut ev);
                    ev.push_explosion(bx, by, bpol, true);
                    self.boss_active = false;
                    self.boss_hp = 0;
                    self.chapter_clear_delay = 90;
                }
            }
        }

        ev
    }

    fn update_player_movement(&mut self, input: InputState) {
        let dx = input.dx.clamp(-1, 1) as i32;
        let dy = input.dy.clamp(-1, 1) as i32;
        self.player_bank = dx as i8;
        let spd = if dx != 0 && dy != 0 {
            PLAYER_SPEED_DIAG
        } else {
            PLAYER_SPEED_ORTHO
        };
        self.player_x_fp =
            (self.player_x_fp + dx * spd).clamp(PLAYER_MARGIN_X, PLAYFIELD_W_FP - PLAYER_MARGIN_X);
        self.player_y_fp = (self.player_y_fp + dy * spd)
            .clamp(PLAYER_MARGIN_TOP, PLAYFIELD_H_FP - PLAYER_MARGIN_BOT);
    }

    fn spawn_player_shot(&mut self) -> bool {
        for s in self.shots.iter_mut() {
            if !s.active {
                *s = PlayerShot {
                    active: true,
                    x_fp: self.player_x_fp,
                    y_fp: self.player_y_fp - (6 << FP_SHIFT),
                    polarity: self.polarity,
                };
                return true;
            }
        }
        false
    }

    fn find_homing_target(&self, prefer_opposite: Polarity, offset: usize) -> u8 {
        // Single-pass zero-division target distribution (prefers opposite polarity, falls back to any).
        let mut opp = [0u8; MAX_ENEMIES];
        let mut opp_cnt = 0usize;
        let mut any = [0u8; MAX_ENEMIES];
        let mut any_cnt = 0usize;
        for (i, e) in self.enemies.iter().enumerate() {
            if e.active && e.y_fp > 0 && e.y_fp < PLAYFIELD_H_FP {
                any[any_cnt] = i as u8;
                any_cnt += 1;
                if e.polarity == prefer_opposite {
                    opp[opp_cnt] = i as u8;
                    opp_cnt += 1;
                }
            }
        }
        let (list, cnt) = if opp_cnt > 0 {
            (&opp, opp_cnt)
        } else if any_cnt > 0 {
            (&any, any_cnt)
        } else {
            return 0xFF;
        };
        let mut idx = offset;
        while idx >= cnt {
            idx -= cnt;
        }
        list[idx]
    }

    fn spawn_one_homing_bolt(&mut self) {
        let side = if self.homing_side_toggle { 1 } else { -1 };
        self.homing_side_toggle = !self.homing_side_toggle;
        // Launch dramatically sideways/rear-diagonal from wingtips, then curve forward!
        let launch_angle: u8 = if side > 0 {
            16u8.wrapping_add((self.homing_queue.wrapping_mul(7)) & 31)
        } else {
            112u8.wrapping_sub((self.homing_queue.wrapping_mul(7)) & 31)
        };
        let (vx_fp, vy_fp) = vec_from_angle(launch_angle, HOMING_SPEED);
        let target = self.find_homing_target(
            self.homing_queue_polarity.flip(),
            self.homing_queue as usize,
        );
        for b in self.homing.iter_mut() {
            if !b.active {
                let ox = self.player_x_fp + ((side * 6) << FP_SHIFT);
                let oy = self.player_y_fp + (2 << FP_SHIFT);
                *b = HomingBolt {
                    active: true,
                    x_fp: ox,
                    y_fp: oy,
                    vx_fp,
                    vy_fp,
                    angle: launch_angle,
                    polarity: self.homing_queue_polarity,
                    target_slot: target,
                    age: 0,
                    overdrive: self.homing_queue_overdrive,
                };
                return;
            }
        }
    }

    fn update_shots(&mut self) {
        for s in self.shots.iter_mut() {
            if !s.active {
                continue;
            }
            s.y_fp -= PLAYER_SHOT_SPEED;
            if s.y_fp < -(12 << FP_SHIFT) {
                s.active = false;
            }
        }
    }

    fn update_homing(&mut self) {
        for idx in 0..MAX_HOMING_BOLTS {
            if !self.homing[idx].active {
                continue;
            }
            let mut b = self.homing[idx];
            b.age = b.age.saturating_add(1);

            // Re-acquire target if dead
            let valid_target = (b.target_slot as usize) < MAX_ENEMIES
                && self.enemies[b.target_slot as usize].active;
            if !valid_target {
                b.target_slot = self.find_homing_target(b.polarity.flip(), idx);
            }

            // First 5 frames fan outward cleanly; then lock on with crisp aggressive steering!
            if b.age >= 5 {
                let desired = if (b.target_slot as usize) < MAX_ENEMIES
                    && self.enemies[b.target_slot as usize].active
                {
                    let e = &self.enemies[b.target_slot as usize];
                    atan2_u8((e.x_fp - b.x_fp) >> FP_SHIFT, (e.y_fp - b.y_fp) >> FP_SHIFT)
                } else {
                    192 // Fly straight up
                };
                let diff = angle_diff(b.angle, desired);
                let turn_rate: i8 = if b.age < 14 { 14 } else { 20 };
                let step = diff.clamp(-turn_rate, turn_rate);
                b.angle = b.angle.wrapping_add(step as u8);
            }

            let (vx, vy) = vec_from_angle(b.angle, HOMING_SPEED);
            b.vx_fp = vx;
            b.vy_fp = vy;
            b.x_fp += vx;
            b.y_fp += vy;

            if b.age > 130
                || b.x_fp < -(24 << FP_SHIFT)
                || b.x_fp > PLAYFIELD_W_FP + (24 << FP_SHIFT)
                || b.y_fp < -(24 << FP_SHIFT)
                || b.y_fp > PLAYFIELD_H_FP + (24 << FP_SHIFT)
            {
                b.active = false;
            }
            self.homing[idx] = b;
        }
    }

    fn any_enemy_active(&self) -> bool {
        self.enemies.iter().any(|e| e.active)
    }

    fn step_stage_director(&mut self, ev: &mut StepEvents) {
        if self.boss_warning_timer > 0 {
            self.boss_warning_timer -= 1;
            if self.boss_warning_timer == 0 {
                // Spawn the pending boss event right as warning finishes!
                let events = chapter_events(self.chapter);
                if self.next_event_idx < events.len() {
                    let sp = events[self.next_event_idx];
                    self.next_event_idx += 1;
                    self.spawn_enemy_from_event(sp);
                }
            }
            return;
        }

        if self.boss_active {
            return;
        }

        let events = chapter_events(self.chapter);
        // Smart pacing: if screen is totally empty and next wave is > 50 frames away, gently fast-forward!
        if self.next_event_idx < events.len() && !self.any_enemy_active() {
            let next_f = events[self.next_event_idx].frame;
            if next_f > self.stage_frame.saturating_add(45) {
                self.stage_frame = self.stage_frame.saturating_add(3);
            }
        }

        self.stage_frame = self.stage_frame.saturating_add(1);

        // Chapter 1 progressive onboarding cues timed to each newly introduced unit/concept
        if self.chapter == Chapter::Ideal && self.banner_timer == 0 && !self.boss_active {
            if self.stage_frame >= 45 {
                self.trigger_onboarding_cue(1 << 0, TacticalCue::AbsorbSame, 150);
            }
            if self.stage_frame >= 265 {
                self.trigger_onboarding_cue(1 << 1, TacticalCue::ChainTrio, 135);
            }
            if self.stage_frame >= 480 {
                self.trigger_onboarding_cue(1 << 2, TacticalCue::DodgeHulls, 145);
            }
            if self.stage_frame >= 700 {
                self.trigger_onboarding_cue(1 << 3, TacticalCue::CurtainCharge, 145);
            }
        }

        while self.next_event_idx < events.len() {
            let sp = events[self.next_event_idx];
            if sp.frame > self.stage_frame {
                break;
            }
            if sp.kind.is_boss() {
                // Wait for any straggler mid-boss / enemies to clear before boss siren!
                if self.any_enemy_active() {
                    break;
                }
                self.boss_warning_timer = BOSS_WARNING_FRAMES;
                ev.boss_warning = true;
                break;
            }
            self.next_event_idx += 1;
            self.spawn_enemy_from_event(sp);
        }
    }

    fn spawn_enemy_from_event(&mut self, sp: SpawnEvent) -> Option<u8> {
        let slot = self.enemies.iter().position(|e| !e.active)?;
        let scaled_hp = match self.difficulty {
            Difficulty::Easy => ((sp.hp as i32 * 4) / 5).max(2) as i16,
            Difficulty::Normal => sp.hp,
            Difficulty::Hard => ((sp.hp as i32 * 6) / 5).max(3) as i16,
        };
        let x_fp = (sp.x as i32) << FP_SHIFT;
        let y_fp = (sp.y as i32) << FP_SHIFT;
        self.enemies[slot] = Enemy {
            active: true,
            kind: sp.kind,
            polarity: sp.polarity,
            x_fp,
            y_fp,
            vx_fp: 0,
            vy_fp: 0,
            home_x_fp: x_fp,
            hp: scaled_hp,
            max_hp: scaled_hp,
            hit_flash: 0,
            age: 0,
            hover_tick: 0,
            fire_timer: 28,
            phase: 0,
            spin_angle: 0,
            behavior: sp.behavior,
        };

        if sp.kind.is_boss() {
            self.boss_active = true;
            self.boss_slot = slot as u8;
            self.boss_hp = scaled_hp;
            self.boss_max_hp = scaled_hp;
            self.boss_timer = BOSS_TIMEOUT_FRAMES;

            // Chapter 2 Boss BUTSU spawns 2 orbiting polarity reactor pods!
            if sp.kind == EnemyKind::BossButsu {
                self.spawn_orbit_pod(slot as u8, Polarity::White, 0, 34, 2, 34);
                self.spawn_orbit_pod(slot as u8, Polarity::Black, 128, 34, 2, 34);
            } else if sp.kind == EnemyKind::BossStone {
                // Chapter 3 Final Boss spawns 4 sacred-geometry orbiting shield petals!
                self.spawn_orbit_pod(slot as u8, Polarity::White, 0, 36, 1, 28);
                self.spawn_orbit_pod(slot as u8, Polarity::Black, 64, 36, 1, 28);
                self.spawn_orbit_pod(slot as u8, Polarity::White, 128, 36, 1, 28);
                self.spawn_orbit_pod(slot as u8, Polarity::Black, 192, 36, 1, 28);
            }
        }
        Some(slot as u8)
    }

    fn spawn_orbit_pod(
        &mut self,
        parent_slot: u8,
        polarity: Polarity,
        angle: u8,
        radius: u8,
        angular_speed: i8,
        hp: i16,
    ) {
        if let Some(slot) = self.enemies.iter().position(|e| !e.active) {
            let parent = self.enemies[parent_slot as usize];
            let ox = parent.x_fp + cos256(angle) * (radius as i32);
            let oy = parent.y_fp + sin256(angle) * (radius as i32);
            self.enemies[slot] = Enemy {
                active: true,
                kind: EnemyKind::TurretPod,
                polarity,
                x_fp: ox,
                y_fp: oy,
                vx_fp: 0,
                vy_fp: 0,
                home_x_fp: ox,
                hp,
                max_hp: hp,
                hit_flash: 0,
                age: 0,
                hover_tick: 0,
                fire_timer: 50,
                phase: 0,
                spin_angle: angle,
                behavior: Behavior::OrbitPod {
                    parent_slot,
                    angle,
                    radius,
                    angular_speed,
                },
            };
        }
    }

    fn spawn_bullet(
        &mut self,
        x_fp: i32,
        y_fp: i32,
        angle: u8,
        base_speed_fp: i32,
        polarity: Polarity,
        style: BulletStyle,
    ) {
        let speed_fp = (base_speed_fp * self.difficulty.bullet_speed_scale()) >> FP_SHIFT;
        let (vx, vy) = vec_from_angle(angle, speed_fp);
        for b in self.bullets.iter_mut() {
            if !b.active {
                *b = EnemyBullet {
                    active: true,
                    x_fp,
                    y_fp,
                    vx_fp: vx,
                    vy_fp: vy,
                    polarity,
                    style,
                    age: 0,
                };
                return;
            }
        }
    }

    fn spawn_aimed(
        &mut self,
        x_fp: i32,
        y_fp: i32,
        spread: i8,
        speed_fp: i32,
        pol: Polarity,
        style: BulletStyle,
    ) {
        let ang = atan2_u8(
            (self.player_x_fp - x_fp) >> FP_SHIFT,
            (self.player_y_fp - y_fp) >> FP_SHIFT,
        )
        .wrapping_add(spread as u8);
        self.spawn_bullet(x_fp, y_fp, ang, speed_fp, pol, style);
    }

    fn update_enemies(&mut self, ev: &mut StepEvents) {
        for i in 0..MAX_ENEMIES {
            if !self.enemies[i].active {
                continue;
            }
            let mut e = self.enemies[i];
            e.age = e.age.saturating_add(1);
            if e.hit_flash > 0 {
                e.hit_flash -= 1;
            }
            if e.fire_timer > 0 {
                e.fire_timer -= 1;
            }

            let mut despawn = false;

            match e.behavior {
                Behavior::StraightDown => {
                    e.y_fp += 320; // ~1.25 px/f
                    if e.fire_timer == 0 && e.y_fp > (20 << FP_SHIFT) && e.y_fp < (115 << FP_SHIFT)
                    {
                        self.spawn_aimed(e.x_fp, e.y_fp, 0, 390, e.polarity, BulletStyle::Orb);
                        e.fire_timer = 52;
                    }
                    if e.y_fp > PLAYFIELD_H_FP + (20 << FP_SHIFT) {
                        despawn = true;
                    }
                }
                Behavior::Swoop { dir } => {
                    // Clean accelerating arcade arc across the playfield (no jerky x-wiggle)
                    e.y_fp += 250 + ((e.age.min(80) as i32) * 3);
                    e.x_fp += (dir as i32) * 210;
                    if e.fire_timer == 0 && e.y_fp > (18 << FP_SHIFT) && e.y_fp < (110 << FP_SHIFT)
                    {
                        self.spawn_aimed(e.x_fp, e.y_fp, 0, 370, e.polarity, BulletStyle::Needle);
                        e.fire_timer = 46;
                    }
                    if e.y_fp > PLAYFIELD_H_FP + (20 << FP_SHIFT)
                        || e.x_fp < -(28 << FP_SHIFT)
                        || e.x_fp > PLAYFIELD_W_FP + (28 << FP_SHIFT)
                    {
                        despawn = true;
                    }
                }
                Behavior::SineRibbon { phase } => {
                    e.y_fp += 280;
                    let wave_ang = (e.age.wrapping_mul(4) as u8).wrapping_add(phase);
                    e.x_fp = e.home_x_fp + (sin256(wave_ang) * 28);
                    if e.fire_timer == 0 && e.y_fp > (24 << FP_SHIFT) && e.y_fp < (105 << FP_SHIFT)
                    {
                        self.spawn_aimed(e.x_fp, e.y_fp, 0, 360, e.polarity, BulletStyle::Orb);
                        e.fire_timer = 55;
                    }
                    if e.y_fp > PLAYFIELD_H_FP + (20 << FP_SHIFT) {
                        despawn = true;
                    }
                }
                Behavior::HoverFan { stop_y } => {
                    let target_y = (stop_y as i32) << FP_SHIFT;
                    if e.age < 380 {
                        if e.y_fp < target_y {
                            e.y_fp = (e.y_fp + 320).min(target_y);
                        } else {
                            e.hover_tick = e.hover_tick.wrapping_add(1);
                            e.x_fp =
                                e.home_x_fp + (sin256((e.hover_tick.wrapping_mul(2)) as u8) * 18);
                        }
                        if e.fire_timer == 0 && e.y_fp >= target_y - (8 << FP_SHIFT) {
                            for sp in [-16i8, 0, 16] {
                                self.spawn_aimed(
                                    e.x_fp,
                                    e.y_fp + (8 << FP_SHIFT),
                                    sp,
                                    350,
                                    e.polarity,
                                    BulletStyle::Orb,
                                );
                            }
                            e.fire_timer = 58;
                        }
                    } else {
                        e.y_fp -= 300;
                        if e.y_fp < -(28 << FP_SHIFT) {
                            despawn = true;
                        }
                    }
                }
                Behavior::SpinnerPinwheel { stop_y } => {
                    let target_y = (stop_y as i32) << FP_SHIFT;
                    if e.age < 360 {
                        if e.y_fp < target_y {
                            e.y_fp += 310;
                        } else if e.fire_timer == 0 {
                            for k in 0..4u8 {
                                let ang = e.spin_angle.wrapping_add(k * 64);
                                self.spawn_bullet(
                                    e.x_fp,
                                    e.y_fp,
                                    ang,
                                    310,
                                    e.polarity,
                                    BulletStyle::Orb,
                                );
                            }
                            e.spin_angle = e.spin_angle.wrapping_add(14);
                            e.fire_timer = 24;
                        }
                    } else {
                        e.y_fp += 340;
                        if e.y_fp > PLAYFIELD_H_FP + (20 << FP_SHIFT) {
                            despawn = true;
                        }
                    }
                }
                Behavior::CurtainCruiser { stop_y } => {
                    let target_y = (stop_y as i32) << FP_SHIFT;
                    if e.age < 420 {
                        if e.y_fp < target_y {
                            e.y_fp = (e.y_fp + 280).min(target_y);
                        } else {
                            e.hover_tick = e.hover_tick.wrapping_add(1);
                            e.x_fp =
                                e.home_x_fp + (sin256((e.hover_tick.wrapping_mul(2)) as u8) * 14);
                            if e.fire_timer == 0 {
                                // Iconic horizontal downward polarity curtain wall!
                                for dx_px in [-22, -11, 0, 11, 22] {
                                    self.spawn_bullet(
                                        e.x_fp + (dx_px << FP_SHIFT),
                                        e.y_fp + (10 << FP_SHIFT),
                                        64, // straight down
                                        320,
                                        e.polarity,
                                        BulletStyle::Needle,
                                    );
                                }
                                e.fire_timer = 46;
                            }
                        }
                    } else {
                        e.y_fp -= 260;
                        if e.y_fp < -(28 << FP_SHIFT) {
                            despawn = true;
                        }
                    }
                }
                Behavior::SideTurret { aim_dir } => {
                    e.y_fp += 190;
                    if e.fire_timer == 0 && e.y_fp > (16 << FP_SHIFT) && e.y_fp < (135 << FP_SHIFT)
                    {
                        let base_ang: u8 = if aim_dir > 0 { 16 } else { 112 };
                        self.spawn_bullet(
                            e.x_fp,
                            e.y_fp,
                            base_ang,
                            340,
                            e.polarity,
                            BulletStyle::Pulse,
                        );
                        e.fire_timer = 30;
                    }
                    if e.y_fp > PLAYFIELD_H_FP + (20 << FP_SHIFT) {
                        despawn = true;
                    }
                }
                Behavior::OrbitPod {
                    parent_slot,
                    mut angle,
                    radius,
                    angular_speed,
                } => {
                    let p_idx = parent_slot as usize;
                    if p_idx >= MAX_ENEMIES || !self.enemies[p_idx].active {
                        despawn = true;
                    } else {
                        angle = angle.wrapping_add(angular_speed as u8);
                        let parent = self.enemies[p_idx];
                        e.x_fp = parent.x_fp + cos256(angle) * (radius as i32);
                        e.y_fp = parent.y_fp + sin256(angle) * (radius as i32);
                        e.behavior = Behavior::OrbitPod {
                            parent_slot,
                            angle,
                            radius,
                            angular_speed,
                        };
                        if e.fire_timer == 0 && parent.y_fp > (22 << FP_SHIFT) {
                            self.spawn_bullet(
                                e.x_fp,
                                e.y_fp,
                                angle,
                                290,
                                e.polarity,
                                BulletStyle::Orb,
                            );
                            e.fire_timer = 32;
                        }
                    }
                }
                Behavior::MidBossGunship => {
                    let target_y = 40 << FP_SHIFT;
                    if e.y_fp < target_y {
                        e.y_fp = (e.y_fp + 240).min(target_y);
                    } else {
                        e.hover_tick = e.hover_tick.wrapping_add(1);
                        e.x_fp = (PLAYFIELD_CENTER_X << FP_SHIFT)
                            + (sin256((e.hover_tick.wrapping_mul(2)) as u8) * 48);
                        if e.fire_timer == 0 {
                            let burst_pol = if (e.phase & 1) == 0 {
                                Polarity::White
                            } else {
                                Polarity::Black
                            };
                            for k in 0..6u8 {
                                let ang = e.spin_angle.wrapping_add(k * 42);
                                self.spawn_bullet(
                                    e.x_fp,
                                    e.y_fp + (8 << FP_SHIFT),
                                    ang,
                                    310,
                                    burst_pol,
                                    BulletStyle::Pulse,
                                );
                            }
                            e.spin_angle = e.spin_angle.wrapping_add(11);
                            e.phase = e.phase.wrapping_add(1);
                            e.fire_timer = 34;
                        }
                    }
                }
                Behavior::RivalKarasu => {
                    let target_y = 38 << FP_SHIFT;
                    if e.hover_tick == 0 && e.y_fp < target_y {
                        e.y_fp = (e.y_fp + 300).min(target_y);
                    } else {
                        e.hover_tick = e.hover_tick.wrapping_add(1);
                        // Smooth agile horizontal figure-8 dashing starting from dead center!
                        e.x_fp = (PLAYFIELD_CENTER_X << FP_SHIFT)
                            + (sin256((e.hover_tick.wrapping_mul(2)) as u8) * 72);
                        e.y_fp = target_y + (sin256((e.hover_tick.wrapping_mul(4)) as u8) * 10);
                        // Flips its own polarity every 128 frames (bitmask, zero division!)
                        if (e.hover_tick & 127) == 127 {
                            e.polarity = e.polarity.flip();
                            for k in 0..8u8 {
                                self.spawn_bullet(
                                    e.x_fp,
                                    e.y_fp,
                                    k * 32,
                                    290,
                                    e.polarity,
                                    BulletStyle::Orb,
                                );
                            }
                        }
                        if e.fire_timer == 0 {
                            for sp in [-14i8, 0, 14] {
                                self.spawn_aimed(
                                    e.x_fp,
                                    e.y_fp + (6 << FP_SHIFT),
                                    sp,
                                    410,
                                    e.polarity,
                                    BulletStyle::Needle,
                                );
                            }
                            e.fire_timer = 30;
                        }
                    }
                }
                Behavior::BossEbios => {
                    let target_y = 42 << FP_SHIFT;
                    if e.y_fp < target_y {
                        e.y_fp = (e.y_fp + 240).min(target_y);
                    } else {
                        e.hover_tick = e.hover_tick.wrapping_add(1);
                        e.x_fp =
                            (PLAYFIELD_CENTER_X << FP_SHIFT) + (sin256(e.hover_tick as u8) * 56);
                        let half_hp = e.max_hp >> 1;
                        if e.phase == 0 && e.hp <= half_hp {
                            e.phase = 1;
                            self.clear_bullets_to_sparks(ev);
                            ev.boss_phase_break = true;
                            e.fire_timer = 30;
                        }
                        if e.phase == 0 {
                            // Phase 1: Alternating wide White fans & Black rings
                            if e.fire_timer == 0 {
                                e.polarity = e.polarity.flip();
                                if e.polarity == Polarity::White {
                                    for sp in [-36i8, -24, -12, 0, 12, 24, 36] {
                                        self.spawn_bullet(
                                            e.x_fp,
                                            e.y_fp + (12 << FP_SHIFT),
                                            64u8.wrapping_add(sp as u8),
                                            330,
                                            Polarity::White,
                                            BulletStyle::Needle,
                                        );
                                    }
                                } else {
                                    for k in 0..10u8 {
                                        let ang = e.spin_angle.wrapping_add(k * 25);
                                        self.spawn_bullet(
                                            e.x_fp,
                                            e.y_fp + (6 << FP_SHIFT),
                                            ang,
                                            295,
                                            Polarity::Black,
                                            BulletStyle::Pulse,
                                        );
                                    }
                                    e.spin_angle = e.spin_angle.wrapping_add(13);
                                }
                                e.fire_timer = 38;
                            }
                        } else {
                            // Phase 2: Dual counter-rotating spirals + polarity shift every 128 frames
                            if (e.hover_tick & 127) == 127 {
                                e.polarity = e.polarity.flip();
                            }
                            if e.fire_timer == 0 {
                                let a_w = e.spin_angle;
                                let a_b = 255u8.wrapping_sub(e.spin_angle);
                                for k in 0..3u8 {
                                    self.spawn_bullet(
                                        e.x_fp,
                                        e.y_fp + (6 << FP_SHIFT),
                                        a_w.wrapping_add(k * 85),
                                        310,
                                        Polarity::White,
                                        BulletStyle::Orb,
                                    );
                                    self.spawn_bullet(
                                        e.x_fp,
                                        e.y_fp + (6 << FP_SHIFT),
                                        a_b.wrapping_add(k * 85),
                                        310,
                                        Polarity::Black,
                                        BulletStyle::Orb,
                                    );
                                }
                                e.spin_angle = e.spin_angle.wrapping_add(14);
                                e.fire_timer = 18;
                            }
                        }
                    }
                }
                Behavior::BossButsu => {
                    let target_y = 46 << FP_SHIFT;
                    if e.y_fp < target_y {
                        e.y_fp = (e.y_fp + 220).min(target_y);
                    } else {
                        e.hover_tick = e.hover_tick.wrapping_add(1);
                        e.x_fp =
                            (PLAYFIELD_CENTER_X << FP_SHIFT) + (sin256(e.hover_tick as u8) * 46);
                        let half_hp = e.max_hp >> 1;
                        if e.phase == 0 && e.hp <= half_hp {
                            e.phase = 1;
                            self.clear_bullets_to_sparks(ev);
                            ev.boss_phase_break = true;
                            e.fire_timer = 30;
                        }
                        if e.phase == 0 {
                            if e.fire_timer == 0 {
                                let pol = if ((e.hover_tick >> 5) & 1) == 0 {
                                    Polarity::Black
                                } else {
                                    Polarity::White
                                };
                                for sp in [-28i8, -14, 0, 14, 28] {
                                    self.spawn_aimed(
                                        e.x_fp,
                                        e.y_fp + (10 << FP_SHIFT),
                                        sp,
                                        340,
                                        pol,
                                        BulletStyle::Needle,
                                    );
                                }
                                e.fire_timer = 34;
                            }
                        } else {
                            // Phase 2: Iconic concentric alternating White/Black pulse rings!
                            if e.fire_timer == 0 {
                                e.polarity = e.polarity.flip();
                                for k in 0..12u8 {
                                    let ang = e.spin_angle.wrapping_add(k * 21);
                                    self.spawn_bullet(
                                        e.x_fp,
                                        e.y_fp,
                                        ang,
                                        290,
                                        e.polarity,
                                        BulletStyle::Pulse,
                                    );
                                }
                                e.spin_angle = e.spin_angle.wrapping_add(9);
                                e.fire_timer = 32;
                            }
                        }
                    }
                }
                Behavior::BossStone => {
                    let target_y = 44 << FP_SHIFT;
                    if e.y_fp < target_y {
                        e.y_fp = (e.y_fp + 210).min(target_y);
                    } else {
                        e.hover_tick = e.hover_tick.wrapping_add(1);
                        let p2_hp = ((e.max_hp as i32 * 2) / 3) as i16;
                        let p3_hp = ((e.max_hp as i32) / 3) as i16;
                        if e.phase == 0 && e.hp <= p2_hp {
                            e.phase = 1;
                            self.clear_bullets_to_sparks(ev);
                            ev.boss_phase_break = true;
                            e.fire_timer = 32;
                        } else if e.phase == 1 && e.hp <= p3_hp {
                            e.phase = 2;
                            e.hover_tick = 0;
                            self.clear_bullets_to_sparks(ev);
                            ev.boss_phase_break = true;
                            e.fire_timer = 32;
                        }

                        match e.phase {
                            0 => {
                                // Phase 1: Sacred geometry alternating horizontal curtain lattices
                                e.x_fp = (PLAYFIELD_CENTER_X << FP_SHIFT)
                                    + (sin256(e.hover_tick as u8) * 48);
                                if e.fire_timer == 0 {
                                    e.polarity = e.polarity.flip();
                                    let pol = e.polarity;
                                    for dx_px in [-68, -34, 0, 34, 68] {
                                        self.spawn_bullet(
                                            (PLAYFIELD_CENTER_X + dx_px) << FP_SHIFT,
                                            e.y_fp + (12 << FP_SHIFT),
                                            64,
                                            320,
                                            pol,
                                            BulletStyle::Needle,
                                        );
                                    }
                                    self.spawn_aimed(
                                        e.x_fp,
                                        e.y_fp,
                                        -18,
                                        350,
                                        pol.flip(),
                                        BulletStyle::Orb,
                                    );
                                    self.spawn_aimed(
                                        e.x_fp,
                                        e.y_fp,
                                        18,
                                        350,
                                        pol.flip(),
                                        BulletStyle::Orb,
                                    );
                                    e.fire_timer = 30;
                                }
                            }
                            1 => {
                                // Phase 2: Smoothly glide to center for the 8-arm split-polarity wheel!
                                let center = PLAYFIELD_CENTER_X << FP_SHIFT;
                                let diff = center - e.x_fp;
                                e.x_fp += diff.clamp(-320, 320);
                                if e.fire_timer == 0 {
                                    for k in 0..8u8 {
                                        let ang = e.spin_angle.wrapping_add(k * 32);
                                        let pol = if k < 4 {
                                            Polarity::White
                                        } else {
                                            Polarity::Black
                                        };
                                        self.spawn_bullet(
                                            e.x_fp,
                                            e.y_fp,
                                            ang,
                                            300,
                                            pol,
                                            BulletStyle::Orb,
                                        );
                                    }
                                    e.spin_angle = e.spin_angle.wrapping_add(8);
                                    e.fire_timer = 20;
                                }
                            }
                            _ => {
                                // Phase 3 (Last Word): Alternating rapid White/Black radial novas!
                                e.x_fp = (PLAYFIELD_CENTER_X << FP_SHIFT)
                                    + (sin256((e.hover_tick.wrapping_mul(2)) as u8) * 28);
                                if e.fire_timer == 0 {
                                    e.polarity = e.polarity.flip();
                                    for k in 0..12u8 {
                                        let ang = e.spin_angle.wrapping_add(k * 21);
                                        self.spawn_bullet(
                                            e.x_fp,
                                            e.y_fp,
                                            ang,
                                            315,
                                            e.polarity,
                                            BulletStyle::Pulse,
                                        );
                                    }
                                    e.spin_angle = e.spin_angle.wrapping_add(11);
                                    e.fire_timer = 26;
                                }
                            }
                        }
                    }
                }
            }

            if despawn {
                e.active = false;
            }
            self.enemies[i] = e;
        }
    }

    fn update_bullets(&mut self) {
        for b in self.bullets.iter_mut() {
            if !b.active {
                continue;
            }
            b.x_fp += b.vx_fp;
            b.y_fp += b.vy_fp;
            b.age = b.age.saturating_add(1);
            if b.x_fp < -(12 << FP_SHIFT)
                || b.x_fp > PLAYFIELD_W_FP + (12 << FP_SHIFT)
                || b.y_fp < -(12 << FP_SHIFT)
                || b.y_fp > PLAYFIELD_H_FP + (12 << FP_SHIFT)
            {
                b.active = false;
            }
        }
    }

    fn damage_enemy(
        &mut self,
        slot: usize,
        dmg: i16,
        shot_polarity: Polarity,
        ev: &mut StepEvents,
    ) {
        if !self.enemies[slot].active {
            return;
        }
        // Core Ikaruga rule: DOUBLE damage to opposite polarity!
        let actual_dmg = if shot_polarity != self.enemies[slot].polarity {
            dmg * 2
        } else {
            dmg
        };
        self.enemies[slot].hp -= actual_dmg;
        self.enemies[slot].hit_flash = 3;
        ev.enemy_hit = true;
        ev.hit_x = (self.enemies[slot].x_fp >> FP_SHIFT) as i16;
        ev.hit_y = (self.enemies[slot].y_fp >> FP_SHIFT) as i16;
        ev.hit_polarity = shot_polarity;

        if self.enemies[slot].hp <= 0 {
            self.kill_enemy(slot, shot_polarity, ev);
        }
    }

    fn kill_enemy(&mut self, slot: usize, killed_by_polarity: Polarity, ev: &mut StepEvents) {
        let e = self.enemies[slot];
        self.enemies[slot].active = false;
        let ex_px = e.x_fp >> FP_SHIFT;
        let ey_px = e.y_fp >> FP_SHIFT;
        ev.enemy_killed = true;
        ev.push_explosion(ex_px, ey_px, e.polarity, e.kind.is_large());

        self.chapter_kills += 1;
        self.run_kills += 1;
        self.add_score(e.kind.base_score(), ev);
        // Every destroyed enemy grants a small charge surge toward the Homing Laser
        self.gain_energy(1, ev);

        // Iconic Ikaruga 3-of-a-Kind Chain System!
        if !e.kind.is_boss() {
            self.record_chain_kill(e.polarity, ev);
        }

        // Authentic Ikaruga Revenge Bullets: killing a SAME-polarity enemy releases absorbable bullets!
        let rev_count = self.difficulty.revenge_bullets();
        if rev_count > 0 && killed_by_polarity == e.polarity && !e.kind.is_boss() {
            let spread_step: i8 = 12;
            let start_off: i8 = -((rev_count as i8 - 1) * spread_step) / 2;
            for k in 0..rev_count {
                let off = start_off + (k as i8) * spread_step;
                self.spawn_aimed(e.x_fp, e.y_fp, off, 300, e.polarity, BulletStyle::Orb);
            }
        }

        // Boss defeat celebration!
        if e.kind.is_boss() {
            self.boss_active = false;
            self.boss_hp = 0;
            self.clear_all_enemies_and_bullets(ev);
            self.chapter_clear_delay = 95;
        }
    }

    /// Push destroyed enemy's polarity onto the 3-slot Chain Tracker.
    /// Completing 3 matching kills awards `100, 200, 400, 800, ..., 25600` (capped at 25600)!
    fn record_chain_kill(&mut self, pol: Polarity, ev: &mut StepEvents) {
        if self.chain_slot_count > 0 && self.chain_slots[0] != Some(pol) {
            // Mid-trio mismatch breaks the chain and starts a fresh slot 0
            self.chain_count = 0;
            self.chain_slots = [Some(pol), None, None];
            self.chain_slot_count = 1;
            return;
        }

        let idx = self.chain_slot_count as usize;
        if idx < 3 {
            self.chain_slots[idx] = Some(pol);
            self.chain_slot_count += 1;
        }

        if self.chain_slot_count == 3 {
            self.chain_count = self.chain_count.saturating_add(1);
            if self.chain_count > self.max_chain {
                self.max_chain = self.chain_count;
            }
            if self.chain_count > self.chapter_max_chain {
                self.chapter_max_chain = self.chain_count;
            }
            let shift = (self.chain_count - 1).min(8) as u32;
            let bonus = 100u32 << shift; // 100 .. 25600
            self.add_score(bonus, ev);
            // Completing a 3-of-a-kind chain grants bonus ultimate charge (+1 full stock)!
            self.gain_energy(ENERGY_PER_STOCK, ev);
            ev.chain_awarded = self.chain_count;
            ev.chain_bonus = bonus;
            if self.chain_count >= 9 {
                ev.max_chain_hit = true;
            }
            self.chain_slots = [None; 3];
            self.chain_slot_count = 0;
        }
    }

    fn clear_bullets_to_sparks(&mut self, ev: &mut StepEvents) {
        let mut cleared = 0u32;
        for b in self.bullets.iter_mut() {
            if b.active {
                b.active = false;
                cleared += 1;
            }
        }
        if cleared > 0 {
            self.add_score(cleared * 50, ev);
        }
    }

    fn clear_all_enemies_and_bullets(&mut self, ev: &mut StepEvents) {
        for e in self.enemies.iter_mut() {
            if e.active {
                let ex = e.x_fp >> FP_SHIFT;
                let ey = e.y_fp >> FP_SHIFT;
                ev.push_explosion(ex, ey, e.polarity, e.kind.is_large());
                e.active = false;
            }
        }
        self.clear_bullets_to_sparks(ev);
    }

    fn resolve_player_offense(&mut self, ev: &mut StepEvents) {
        // Primary twin lasers vs enemies
        for si in 0..MAX_PLAYER_SHOTS {
            if !self.shots[si].active {
                continue;
            }
            let sx = self.shots[si].x_fp >> FP_SHIFT;
            let sy = self.shots[si].y_fp >> FP_SHIFT;
            let spol = self.shots[si].polarity;

            for ei in 0..MAX_ENEMIES {
                if !self.enemies[ei].active {
                    continue;
                }
                let ex = self.enemies[ei].x_fp >> FP_SHIFT;
                let ey = self.enemies[ei].y_fp >> FP_SHIFT;
                let r = self.enemies[ei].kind.hitbox_radius() + 6;
                if (sx - ex).abs() <= r && (sy - ey).abs() <= r {
                    self.shots[si].active = false;
                    self.damage_enemy(ei, 2, spol, ev);
                    break;
                }
            }
        }

        // Curved homing lasers vs enemies (high burst damage!)
        for hi in 0..MAX_HOMING_BOLTS {
            if !self.homing[hi].active {
                continue;
            }
            let hx = self.homing[hi].x_fp >> FP_SHIFT;
            let hy = self.homing[hi].y_fp >> FP_SHIFT;
            let hpol = self.homing[hi].polarity;
            let dmg = if self.homing[hi].overdrive { 8 } else { 6 };

            for ei in 0..MAX_ENEMIES {
                if !self.enemies[ei].active {
                    continue;
                }
                let ex = self.enemies[ei].x_fp >> FP_SHIFT;
                let ey = self.enemies[ei].y_fp >> FP_SHIFT;
                let r = self.enemies[ei].kind.hitbox_radius() + 5;
                if (hx - ex).abs() <= r && (hy - ey).abs() <= r {
                    self.homing[hi].active = false;
                    self.damage_enemy(ei, dmg, hpol, ev);
                    break;
                }
            }
        }
    }

    fn resolve_player_defense(&mut self, ev: &mut StepEvents) {
        let px = self.player_x_fp >> FP_SHIFT;
        let py = self.player_y_fp >> FP_SHIFT;
        let mut hit = false;

        for bi in 0..MAX_BULLETS {
            if !self.bullets[bi].active {
                continue;
            }
            let bx = self.bullets[bi].x_fp >> FP_SHIFT;
            let by = self.bullets[bi].y_fp >> FP_SHIFT;
            let dx = bx - px;
            let dy = by - py;
            let dist2 = dx * dx + dy * dy;

            if self.bullets[bi].polarity == self.polarity {
                // SAME POLARITY -> ABSORB HARMLESSLY!
                if dist2 <= PLAYER_ABSORB_RADIUS_PX * PLAYER_ABSORB_RADIUS_PX {
                    self.bullets[bi].active = false;
                    self.absorb_aura_timer = 4;
                    self.gain_energy(1, ev);
                    self.chapter_absorbed += 1;
                    self.run_absorbed += 1;
                    self.add_score(100, ev);
                    ev.absorbed_count = ev.absorbed_count.saturating_add(1);
                    ev.absorb_x = bx as i16;
                    ev.absorb_y = by as i16;
                }
            } else if self.invuln_timer == 0 {
                // OPPOSITE POLARITY -> LETHAL ON TIGHT CORE!
                let lethal_r = PLAYER_HIT_RADIUS_PX + 2;
                if dist2 <= lethal_r * lethal_r {
                    self.bullets[bi].active = false;
                    hit = true;
                    break;
                }
            }
        }

        // Enemy hull collision (always lethal regardless of polarity)
        if !hit && self.invuln_timer == 0 {
            for e in self.enemies.iter() {
                if !e.active {
                    continue;
                }
                let ex = e.x_fp >> FP_SHIFT;
                let ey = e.y_fp >> FP_SHIFT;
                let r = e.kind.hitbox_radius() - 2;
                let dx = ex - px;
                let dy = ey - py;
                if dx * dx + dy * dy <= r * r {
                    hit = true;
                    break;
                }
            }
        }

        if hit {
            self.handle_player_death(ev);
        }
    }

    fn handle_player_death(&mut self, ev: &mut StepEvents) {
        let px = self.player_x_fp >> FP_SHIFT;
        let py = self.player_y_fp >> FP_SHIFT;
        ev.player_hit = true;
        ev.push_explosion(px, py, self.polarity, true);

        self.chapter_deaths = self.chapter_deaths.saturating_add(1);
        self.chain_count = 0;
        self.chain_slots = [None; 3];
        self.chain_slot_count = 0;
        self.homing_queue = 0;

        // Protective shockwave clears nearby bullets so respawn is fair
        for b in self.bullets.iter_mut() {
            if b.active {
                let dx = (b.x_fp >> FP_SHIFT) - px;
                let dy = (b.y_fp >> FP_SHIFT) - py;
                if dx * dx + dy * dy <= 60 * 60 {
                    b.active = false;
                }
            }
        }

        if self.lives > 1 {
            self.lives -= 1;
            self.invuln_timer = INVULN_RESPAWN_FRAMES;
            self.player_x_fp = PLAYFIELD_CENTER_X << FP_SHIFT;
            self.player_y_fp = 136 << FP_SHIFT;
        } else {
            self.lives = 0;
            self.game_over = true;
            ev.game_over = true;
        }
    }
}
