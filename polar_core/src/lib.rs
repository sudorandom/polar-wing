//! `#![no_std]`, zero-`alloc` core simulation and OmniBuf persistence engine for Polar Wing.

#![no_std]

pub mod chapters;
pub mod engine;
pub mod math;
pub mod omnibuf_codec;
pub mod save;
pub mod types;

pub use chapters::{chapter_events, Behavior, SpawnEvent};
pub use engine::{Enemy, EnemyBullet, GameState, HomingBolt, PlayerShot};
pub use math::{
    angle_diff, atan2_u8, cos256, sin256, vec_from_angle, XorShift32, FP_ONE, FP_SHIFT,
};
pub use omnibuf_codec::{
    decode_save_data, encode_save_data, encode_save_data_opts, MAX_SAVE_PACKET_LEN,
};
pub use save::{ChapterRecord, SaveData, SAVE_SCHEMA_VERSION};
pub use types::{
    rank_letter, track_name, BulletStyle, Chapter, Difficulty, EnemyKind, ExplosionEvent,
    InputState, Polarity, StepEvents, TacticalCue, BGM_TRACK_COUNT, ENERGY_PER_STOCK, MAX_BULLETS,
    MAX_ENEMIES, MAX_ENERGY, MAX_EXPLOSIONS, MAX_HOMING_BOLTS, MAX_HOMING_STOCKS, MAX_PLAYER_SHOTS,
    NUM_CHAPTERS, PLAYFIELD_H, PLAYFIELD_H_FP, PLAYFIELD_W, PLAYFIELD_W_FP,
};

#[cfg(test)]
mod tests {
    extern crate std;
    use super::*;

    #[test]
    fn trig_and_atan2_cardinal_angles() {
        assert_eq!(cos256(0), 256);
        assert_eq!(sin256(0), 0);
        assert_eq!(cos256(64), 0);
        assert_eq!(sin256(64), 256);
        assert_eq!(atan2_u8(50, 0), 0);
        assert_eq!(atan2_u8(0, 50), 64);
        assert_eq!(atan2_u8(-50, 0), 128);
        assert_eq!(atan2_u8(0, -50), 192);
    }

    #[test]
    fn polarity_absorption_charges_homing_and_opposite_hits_player() {
        let mut g = GameState::new(Chapter::Ideal, Difficulty::Normal, true, 0, 123);
        g.invuln_timer = 0;
        g.polarity = Polarity::White;

        // Place 6 White bullets right on the player -> should all absorb and grant 1 homing stock!
        for i in 0..ENERGY_PER_STOCK as usize {
            g.bullets[i] = EnemyBullet {
                active: true,
                x_fp: g.player_x_fp,
                y_fp: g.player_y_fp,
                vx_fp: 0,
                vy_fp: 0,
                polarity: Polarity::White,
                style: BulletStyle::Orb,
                age: 0,
            };
        }
        let ev = g.step(InputState::default());
        assert_eq!(ev.absorbed_count, ENERGY_PER_STOCK);
        assert_eq!(g.homing_stocks(), 1);
        assert_eq!(g.lives, 3);
        assert!(!ev.player_hit);

        // Place 1 Black bullet on the player -> lethal hit!
        g.bullets[0] = EnemyBullet {
            active: true,
            x_fp: g.player_x_fp,
            y_fp: g.player_y_fp,
            vx_fp: 0,
            vy_fp: 0,
            polarity: Polarity::Black,
            style: BulletStyle::Orb,
            age: 0,
        };
        let ev2 = g.step(InputState::default());
        assert!(ev2.player_hit);
        assert_eq!(g.lives, 2);
        assert!(g.invuln_timer > 0);
    }

    #[test]
    fn double_damage_to_opposite_polarity() {
        let mut g = GameState::new(Chapter::Ideal, Difficulty::Normal, true, 0, 77);
        g.polarity = Polarity::White;
        // Put a Black enemy and a White enemy in shot range
        g.enemies[0] = Enemy {
            active: true,
            kind: EnemyKind::Scout,
            polarity: Polarity::Black,
            x_fp: g.player_x_fp,
            y_fp: g.player_y_fp - (12 << FP_SHIFT),
            hp: 10,
            max_hp: 10,
            behavior: Behavior::StraightDown,
            ..Enemy::EMPTY
        };
        g.shots[0] = PlayerShot {
            active: true,
            x_fp: g.player_x_fp,
            y_fp: g.player_y_fp - (6 << FP_SHIFT),
            polarity: Polarity::White,
        };
        g.step(InputState::default());
        // Base damage 2 * 2x opposite = 4 damage -> HP 6
        assert_eq!(g.enemies[0].hp, 6);

        // Same polarity deals 1x damage = 2 -> HP 4
        g.enemies[0].polarity = Polarity::White;
        g.enemies[0].y_fp = g.player_y_fp - (12 << FP_SHIFT);
        g.shots[0] = PlayerShot {
            active: true,
            x_fp: g.player_x_fp,
            y_fp: g.player_y_fp - (6 << FP_SHIFT),
            polarity: Polarity::White,
        };
        g.step(InputState::default());
        assert_eq!(g.enemies[0].hp, 4);
    }

    #[test]
    fn three_of_a_kind_chain_scoring_and_reset() {
        let mut g = GameState::new(Chapter::Ideal, Difficulty::Normal, true, 0, 99);
        g.invuln_timer = 1000;

        // Kill 3 White then 3 Black -> 1 CHAIN (+100), then 2 CHAIN (+200)!
        for wave in 0..2 {
            let pol = if wave == 0 {
                Polarity::White
            } else {
                Polarity::Black
            };
            for k in 0..3 {
                g.enemies[0] = Enemy {
                    active: true,
                    kind: EnemyKind::Scout,
                    polarity: pol,
                    x_fp: g.player_x_fp,
                    y_fp: g.player_y_fp - (12 << FP_SHIFT),
                    hp: 1,
                    max_hp: 1,
                    behavior: Behavior::StraightDown,
                    ..Enemy::EMPTY
                };
                g.shots[0] = PlayerShot {
                    active: true,
                    x_fp: g.player_x_fp,
                    y_fp: g.player_y_fp - (6 << FP_SHIFT),
                    polarity: pol.flip(),
                };
                let ev = g.step(InputState::default());
                if k == 2 {
                    assert_eq!(ev.chain_awarded, (wave + 1) as u16);
                    assert_eq!(ev.chain_bonus, 100u32 << wave);
                }
            }
        }
        assert_eq!(g.chain_count, 2);
        assert_eq!(g.max_chain, 2);

        // Kill 1 White then 1 Black -> breaks chain back to 0!
        for pol in [Polarity::White, Polarity::Black] {
            g.enemies[0] = Enemy {
                active: true,
                kind: EnemyKind::Scout,
                polarity: pol,
                x_fp: g.player_x_fp,
                y_fp: g.player_y_fp - (12 << FP_SHIFT),
                hp: 1,
                max_hp: 1,
                behavior: Behavior::StraightDown,
                ..Enemy::EMPTY
            };
            g.shots[0] = PlayerShot {
                active: true,
                x_fp: g.player_x_fp,
                y_fp: g.player_y_fp - (6 << FP_SHIFT),
                polarity: pol.flip(),
            };
            g.step(InputState::default());
        }
        assert_eq!(g.chain_count, 0);
        assert_eq!(g.chain_slot_count, 1);
        assert_eq!(g.chain_slots[0], Some(Polarity::Black));
    }

    #[test]
    fn homing_laser_release_locks_and_destroys_enemy() {
        let mut g = GameState::new(Chapter::Ideal, Difficulty::Normal, true, 0, 42);
        g.energy = ENERGY_PER_STOCK * 3;
        g.polarity = Polarity::White;
        g.enemies[0] = Enemy {
            active: true,
            kind: EnemyKind::Scout,
            polarity: Polarity::Black,
            x_fp: 140 << FP_SHIFT,
            y_fp: 40 << FP_SHIFT,
            hp: 12,
            max_hp: 12,
            behavior: Behavior::HoverFan { stop_y: 40 },
            ..Enemy::EMPTY
        };

        let ev = g.step(InputState {
            release_homing: true,
            ..InputState::default()
        });
        assert!(ev.launched_homing);
        assert_eq!(g.energy, 0);

        let mut killed = false;
        for _ in 0..90 {
            let e = g.step(InputState::default());
            if e.enemy_killed {
                killed = true;
                break;
            }
        }
        assert!(killed, "homing bolts should steer into and destroy enemy");
    }

    #[test]
    fn kills_and_chains_charge_ultimate_and_full_triggers_overdrive() {
        let mut g = GameState::new(Chapter::Ideal, Difficulty::Normal, true, 0, 321);
        g.invuln_timer = 1000;
        assert_eq!(g.energy, 0);

        // Killing 3 White Scouts in a row grants +1 energy per kill + 2 chain bonus = 5 energy!
        for _ in 0..3 {
            g.enemies[0] = Enemy {
                active: true,
                kind: EnemyKind::Scout,
                polarity: Polarity::White,
                x_fp: g.player_x_fp,
                y_fp: g.player_y_fp - (12 << FP_SHIFT),
                hp: 1,
                max_hp: 1,
                behavior: Behavior::StraightDown,
                ..Enemy::EMPTY
            };
            g.shots[0] = PlayerShot {
                active: true,
                x_fp: g.player_x_fp,
                y_fp: g.player_y_fp - (6 << FP_SHIFT),
                polarity: Polarity::Black,
            };
            g.step(InputState::default());
        }
        assert_eq!(g.energy, 3 + ENERGY_PER_STOCK);

        // Top off energy to MAX_ENERGY - 1, then absorb 1 matching bullet -> triggers energy_full & MaxReady cue!
        g.energy = MAX_ENERGY - 1;
        g.polarity = Polarity::White;
        g.bullets[0] = EnemyBullet {
            active: true,
            x_fp: g.player_x_fp,
            y_fp: g.player_y_fp,
            vx_fp: 0,
            vy_fp: 0,
            polarity: Polarity::White,
            style: BulletStyle::Orb,
            age: 0,
        };
        let ev_full = g.step(InputState::default());
        assert!(ev_full.energy_full);
        assert!(g.is_energy_full());
        assert_eq!(g.cue, TacticalCue::MaxReady);

        // Firing at full charge triggers launched_max_homing and overdrive bolts!
        let ev_fire = g.step(InputState {
            release_homing: true,
            ..InputState::default()
        });
        assert!(ev_fire.launched_homing);
        assert!(ev_fire.launched_max_homing);
        assert_eq!(g.energy, 0);
        assert!(g.homing.iter().any(|h| h.active && h.overdrive));
    }

    #[test]
    fn omnibuf_save_roundtrip_and_wire_conformance() {
        let mut save = SaveData::default();
        save.record_chapter_clear(Chapter::Ideal, 48_500, 48_500, 9, 4);
        save.record_run_end(48_500, 9, 84, 142);
        save.difficulty = Difficulty::Hard as u8;
        save.bgm_track = 2;
        save.sfx_muted = true;

        let mut buf = [0u8; MAX_SAVE_PACKET_LEN];
        let len = encode_save_data(&save, &mut buf).expect("encode save");
        assert!(len > 0 && len <= MAX_SAVE_PACKET_LEN);

        // 1. Decode with our no_std decoder
        let decoded = decode_save_data(&buf[..len]).expect("decode save");
        assert_eq!(decoded, save);

        // 2. Verify wire conformance against official `omnibuf` crate!
        let meta = omnibuf::field0::read_field0_schema_meta(&buf[..len])
            .expect("official omnibuf must parse Field #0");
        assert_eq!(meta.type_name, "polar.v1.SaveData");
        let json = omnibuf::decode_blind_json(&buf[..len])
            .expect("official omnibuf blind decode must succeed");
        assert!(json.contains("\"high_score\":48500"), "json: {json}");
        assert!(json.contains("\"best_chain\":9"), "json: {json}");
        assert!(json.contains("\"sfx_muted\":true"), "json: {json}");
        assert!(json.contains("\"chapters\":["), "json: {json}");
    }

    #[test]
    fn all_three_chapters_reach_boss_and_clear() {
        for ch in [Chapter::Ideal, Chapter::Trial, Chapter::Faith] {
            let mut g = GameState::new(ch, Difficulty::Normal, true, 0, 100 + ch.as_u8() as u32);
            g.invuln_timer = 10_000;
            let mut saw_warning = false;
            let mut saw_boss = false;
            for _ in 0..2500 {
                let ev = g.step(InputState::default());
                if ev.boss_warning {
                    saw_warning = true;
                }
                if g.boss_active {
                    saw_boss = true;
                    // Defeat boss directly
                    let slot = g.boss_slot as usize;
                    g.enemies[slot].hp = 1;
                    g.shots[0] = PlayerShot {
                        active: true,
                        x_fp: g.enemies[slot].x_fp,
                        y_fp: g.enemies[slot].y_fp,
                        polarity: g.enemies[slot].polarity.flip(),
                    };
                }
                if g.chapter_cleared {
                    break;
                }
                // Clear regular enemies quickly so wave director advances smoothly
                if !g.boss_active {
                    for e in g.enemies.iter_mut() {
                        if e.active && e.age > 35 && !e.kind.is_boss() {
                            e.active = false;
                        }
                    }
                }
            }
            assert!(saw_warning, "chapter {:?} should trigger boss warning", ch);
            assert!(saw_boss, "chapter {:?} should spawn boss", ch);
            assert!(
                g.chapter_cleared,
                "chapter {:?} should clear after boss defeat",
                ch
            );
        }
    }
}
