//! Polar Wing: 2D Dual-Polarity Vertical Shoot-'Em-Up for Game Boy Advance.

#![no_std]
#![no_main]

mod assets;
mod audio;
mod fx;
mod render;
mod storage;
mod tile_ids;

use agb::input::{Button, ButtonController, Tri};
use agb::Gba;
use polar_core::{Chapter, Difficulty, GameState, InputState, Polarity, SaveData, FP_SHIFT};

use crate::assets::backgrounds;
use crate::audio::{AudioPlayer, Sfx};
use crate::fx::FxState;
use crate::render::{Renderer, ScreenMode};
use crate::storage::Storage;

#[inline]
fn tri_to_i8(t: Tri) -> i8 {
    match t {
        Tri::Negative => -1,
        Tri::Zero => 0,
        Tri::Positive => 1,
    }
}

#[agb::entry]
fn main(mut gba: Gba) -> ! {
    // 1. Initialize 32KiB SRAM persistence and load saved high scores / ranks / settings.
    let mut storage = Storage::init(&mut gba.save);
    let mut save_data: SaveData = storage.load();

    // 2. Initialize graphics and load combined 4bpp palettes.
    let mut gfx = gba.graphics.get();
    gfx.set_background_palettes(backgrounds::PALETTES);
    let mut renderer = Renderer::new();

    // 3. Initialize 18157 Hz 4-track shmup audio mixer.
    let mut audio = AudioPlayer::new(
        &mut gba.mixer,
        save_data.bgm_track,
        save_data.bgm_muted,
        save_data.sfx_muted,
    );

    // 4. Input controller and game state machine.
    let mut input = ButtonController::new();
    let mut frame_counter: u32 = 1;
    let mut mode = ScreenMode::Title;
    let mut menu_idx: usize = 0;
    let mut pause_idx: usize = 0;
    let mut chosen_chapter = Chapter::Ideal;
    let mut controls_open = false;
    let mut final_victory = false;

    let mut game = GameState::new(
        Chapter::Ideal,
        Difficulty::from_u8(save_data.difficulty),
        true,
        save_data.high_score,
        0x1357_9BDF,
    );
    let mut fx = FxState::new(0x2468_ACE1);

    renderer.draw_title_static();
    renderer.draw_title_menu(&save_data, menu_idx, chosen_chapter, 0);

    loop {
        frame_counter = frame_counter.wrapping_add(1);
        input.update();

        match mode {
            ScreenMode::Title => {
                fx.tick = fx.tick.wrapping_add(1);
                if controls_open {
                    if input.is_just_pressed(Button::A)
                        || input.is_just_pressed(Button::B)
                        || input.is_just_pressed(Button::Start)
                    {
                        controls_open = false;
                        renderer.clear_overlay();
                        audio.play_sfx(Sfx::PolWhite);
                    }
                } else {
                    const ITEM_COUNT: usize = 5;
                    if input.is_just_pressed(Button::Up) {
                        menu_idx = (menu_idx + ITEM_COUNT - 1) % ITEM_COUNT;
                        audio.play_sfx(Sfx::Absorb);
                    } else if input.is_just_pressed(Button::Down) {
                        menu_idx = (menu_idx + 1) % ITEM_COUNT;
                        audio.play_sfx(Sfx::Absorb);
                    }

                    let lr = if input.is_just_pressed(Button::Left) {
                        -1i8
                    } else if input.is_just_pressed(Button::Right) {
                        1i8
                    } else {
                        0i8
                    };

                    if lr != 0 {
                        match menu_idx {
                            1 => {
                                let next =
                                    ((chosen_chapter.as_u8() as i8) + lr).rem_euclid(3) as u8;
                                chosen_chapter = Chapter::from_u8(next);
                                audio.play_sfx(Sfx::PolWhite);
                            }
                            2 => {
                                let next = ((save_data.difficulty as i8) + lr).rem_euclid(3) as u8;
                                save_data.difficulty = next;
                                storage.save(&save_data);
                                audio.play_sfx(Sfx::PolBlack);
                            }
                            3 => {
                                let (t, muted) = audio.step_menu_bgm(lr);
                                save_data.bgm_track = t;
                                save_data.bgm_muted = muted;
                                storage.save(&save_data);
                                audio.play_sfx(Sfx::PolWhite);
                            }
                            _ => {}
                        }
                    } else if input.is_just_pressed(Button::Select) {
                        let (t, muted) = audio.step_menu_bgm(1);
                        save_data.bgm_track = t;
                        save_data.bgm_muted = muted;
                        storage.save(&save_data);
                        audio.play_sfx(Sfx::PolWhite);
                    } else if input.is_just_pressed(Button::A)
                        || input.is_just_pressed(Button::Start)
                    {
                        let seed = frame_counter.wrapping_mul(0x9E37_79B9) ^ save_data.total_runs;
                        match menu_idx {
                            0 | 1 => {
                                let start_ch = if menu_idx == 0 {
                                    Chapter::Ideal
                                } else {
                                    chosen_chapter
                                };
                                let arcade = menu_idx == 0;
                                game = GameState::new(
                                    start_ch,
                                    Difficulty::from_u8(save_data.difficulty),
                                    arcade,
                                    save_data.high_score,
                                    seed,
                                );
                                fx.reset(0);
                                final_victory = false;
                                mode = ScreenMode::Playing;
                                audio.set_context_track(start_ch.as_u8());
                                save_data.bgm_track = audio.current_track;
                                audio.resume_bgm();
                                audio.play_sfx(Sfx::Homing);
                                renderer.draw_chapter_static(start_ch);
                                renderer.draw_play_dynamic(&game, &save_data, &fx);
                            }
                            2 => {
                                save_data.difficulty = (save_data.difficulty + 1) % 3;
                                storage.save(&save_data);
                                audio.play_sfx(Sfx::PolBlack);
                            }
                            3 => {
                                let (t, muted) = audio.step_menu_bgm(1);
                                save_data.bgm_track = t;
                                save_data.bgm_muted = muted;
                                storage.save(&save_data);
                                audio.play_sfx(Sfx::PolWhite);
                            }
                            _ => {
                                controls_open = true;
                                audio.play_sfx(Sfx::PolWhite);
                                renderer.draw_controls_overlay();
                            }
                        }
                    }

                    if mode == ScreenMode::Title {
                        renderer.draw_title_menu(&save_data, menu_idx, chosen_chapter, fx.tick);
                    }
                }
            }

            ScreenMode::Playing => {
                if input.is_just_pressed(Button::Start) {
                    mode = ScreenMode::Paused;
                    pause_idx = 0;
                    audio.pause_bgm();
                    audio.play_sfx(Sfx::PolBlack);
                    renderer.draw_pause_overlay(&save_data, pause_idx, fx.tick);
                } else {
                    if input.is_just_pressed(Button::Select) {
                        let (t, muted) = audio.next_live_track();
                        save_data.bgm_track = t;
                        save_data.bgm_muted = muted;
                        storage.save(&save_data);
                        audio.play_sfx(Sfx::PolWhite);
                    }

                    let step_in = InputState {
                        dx: tri_to_i8(input.x_tri()),
                        dy: tri_to_i8(input.y_tri()),
                        fire: input.is_pressed(Button::A),
                        switch_polarity: input.is_just_pressed(Button::B)
                            || input.is_just_pressed(Button::L),
                        release_homing: input.is_just_pressed(Button::R),
                    };

                    let ev = game.step(step_in);
                    let px = (game.player_x_fp >> FP_SHIFT) as i16;
                    let py = (game.player_y_fp >> FP_SHIFT) as i16;
                    fx.ingest_events(&ev, px, py, game.polarity);
                    fx.update(game.score);

                    // Play prioritized combat SFX
                    if let Some(pol) = ev.switched_to {
                        audio.play_sfx(if pol == Polarity::White {
                            Sfx::PolWhite
                        } else {
                            Sfx::PolBlack
                        });
                    }
                    if ev.launched_homing {
                        audio.play_sfx(Sfx::Homing);
                    } else if ev.absorbed_count > 0 {
                        audio.play_sfx(Sfx::Absorb);
                    } else if ev.fired_shot {
                        audio.play_sfx(Sfx::Shot);
                    } else if ev.enemy_hit {
                        audio.play_sfx(Sfx::Hit);
                    }

                    if ev.boss_warning {
                        audio.play_sfx(Sfx::Warning);
                        audio.set_context_track(3); // Switch to intense APEX boss theme!
                        save_data.bgm_track = audio.current_track;
                    } else if ev.player_hit {
                        audio.play_sfx(Sfx::PlayerHit);
                    } else if ev.energy_full {
                        audio.play_sfx(Sfx::ChargeFull);
                    } else if ev.chain_awarded > 0 {
                        audio.play_sfx(Sfx::Chain);
                    } else if ev.enemy_killed || ev.boss_phase_break {
                        audio.play_sfx(Sfx::Explode);
                    }

                    renderer.draw_play_dynamic(&game, &save_data, &fx);

                    if ev.chapter_cleared {
                        let rank = game.chapter_rank();
                        save_data.record_chapter_clear(
                            game.chapter,
                            game.chapter_score(),
                            game.score,
                            game.chapter_max_chain,
                            rank,
                        );
                        final_victory = !game.arcade_run || game.chapter.next().is_none();
                        if final_victory {
                            save_data.record_run_end(
                                game.score,
                                game.max_chain,
                                game.run_kills,
                                game.run_absorbed,
                            );
                        }
                        storage.save(&save_data);
                        mode = ScreenMode::ChapterClear;
                        renderer.draw_chapter_clear_overlay(&game, final_victory);
                    } else if ev.game_over {
                        let is_new_best = game.score > save_data.high_score;
                        save_data.record_run_end(
                            game.score,
                            game.max_chain,
                            game.run_kills,
                            game.run_absorbed,
                        );
                        storage.save(&save_data);
                        mode = ScreenMode::GameOver;
                        renderer.draw_game_over_overlay(&game, is_new_best);
                    }
                }
            }

            ScreenMode::Paused => {
                fx.tick = fx.tick.wrapping_add(1);
                const PAUSE_ITEMS: usize = 5;
                if input.is_just_pressed(Button::B) || input.is_just_pressed(Button::Start) {
                    mode = ScreenMode::Playing;
                    renderer.clear_overlay();
                    audio.resume_bgm();
                    audio.play_sfx(Sfx::PolWhite);
                } else {
                    if input.is_just_pressed(Button::Up) {
                        pause_idx = (pause_idx + PAUSE_ITEMS - 1) % PAUSE_ITEMS;
                        audio.play_sfx(Sfx::Absorb);
                    } else if input.is_just_pressed(Button::Down) {
                        pause_idx = (pause_idx + 1) % PAUSE_ITEMS;
                        audio.play_sfx(Sfx::Absorb);
                    }

                    let lr = if input.is_just_pressed(Button::Left) {
                        -1i8
                    } else if input.is_just_pressed(Button::Right) {
                        1i8
                    } else {
                        0i8
                    };

                    if lr != 0 {
                        if pause_idx == 1 {
                            let (t, muted) = audio.step_menu_bgm(lr);
                            save_data.bgm_track = t;
                            save_data.bgm_muted = muted;
                            storage.save(&save_data);
                            audio.pause_bgm();
                            audio.play_sfx(Sfx::PolWhite);
                        } else if pause_idx == 2 {
                            save_data.sfx_muted = !save_data.sfx_muted;
                            audio.set_sfx_muted(save_data.sfx_muted);
                            storage.save(&save_data);
                            audio.play_sfx(Sfx::PolWhite);
                        }
                    } else if input.is_just_pressed(Button::A) {
                        match pause_idx {
                            0 => {
                                mode = ScreenMode::Playing;
                                renderer.clear_overlay();
                                audio.resume_bgm();
                                audio.play_sfx(Sfx::PolWhite);
                            }
                            1 => {
                                let (t, muted) = audio.step_menu_bgm(1);
                                save_data.bgm_track = t;
                                save_data.bgm_muted = muted;
                                storage.save(&save_data);
                                audio.pause_bgm();
                                audio.play_sfx(Sfx::PolWhite);
                            }
                            2 => {
                                save_data.sfx_muted = !save_data.sfx_muted;
                                audio.set_sfx_muted(save_data.sfx_muted);
                                storage.save(&save_data);
                                audio.play_sfx(Sfx::PolWhite);
                            }
                            3 => {
                                let seed = frame_counter.wrapping_mul(0x9E37_79B9);
                                let ch = game.chapter;
                                let arcade = game.arcade_run;
                                game = GameState::new(
                                    ch,
                                    Difficulty::from_u8(save_data.difficulty),
                                    arcade,
                                    save_data.high_score,
                                    seed,
                                );
                                fx.reset(0);
                                mode = ScreenMode::Playing;
                                audio.set_context_track(ch.as_u8());
                                save_data.bgm_track = audio.current_track;
                                audio.resume_bgm();
                                audio.play_sfx(Sfx::Homing);
                                renderer.draw_chapter_static(ch);
                                renderer.draw_play_dynamic(&game, &save_data, &fx);
                            }
                            _ => {
                                mode = ScreenMode::Title;
                                menu_idx = 0;
                                renderer.draw_title_static();
                                renderer.draw_title_menu(
                                    &save_data,
                                    menu_idx,
                                    chosen_chapter,
                                    fx.tick,
                                );
                                audio.resume_bgm();
                                audio.play_sfx(Sfx::PolBlack);
                            }
                        }
                    }

                    if mode == ScreenMode::Paused {
                        renderer.draw_pause_overlay(&save_data, pause_idx, fx.tick);
                    }
                }
            }

            ScreenMode::ChapterClear => {
                fx.tick = fx.tick.wrapping_add(1);
                if input.is_just_pressed(Button::A) || input.is_just_pressed(Button::Start) {
                    if !final_victory {
                        if let Some(next_ch) = game.chapter.next() {
                            game.advance_to_chapter(next_ch);
                            fx.reset(game.score);
                            mode = ScreenMode::Playing;
                            audio.set_context_track(next_ch.as_u8());
                            save_data.bgm_track = audio.current_track;
                            audio.resume_bgm();
                            audio.play_sfx(Sfx::Homing);
                            renderer.draw_chapter_static(next_ch);
                            renderer.draw_play_dynamic(&game, &save_data, &fx);
                        }
                    } else {
                        mode = ScreenMode::Title;
                        menu_idx = 0;
                        renderer.draw_title_static();
                        renderer.draw_title_menu(&save_data, menu_idx, chosen_chapter, fx.tick);
                        audio.play_sfx(Sfx::PolWhite);
                    }
                }
            }

            ScreenMode::GameOver => {
                fx.tick = fx.tick.wrapping_add(1);
                if input.is_just_pressed(Button::A) || input.is_just_pressed(Button::Start) {
                    let seed = frame_counter.wrapping_mul(0x9E37_79B9);
                    let ch = if game.arcade_run {
                        Chapter::Ideal
                    } else {
                        game.chapter
                    };
                    game = GameState::new(
                        ch,
                        Difficulty::from_u8(save_data.difficulty),
                        game.arcade_run,
                        save_data.high_score,
                        seed,
                    );
                    fx.reset(0);
                    mode = ScreenMode::Playing;
                    audio.set_context_track(ch.as_u8());
                    save_data.bgm_track = audio.current_track;
                    audio.resume_bgm();
                    audio.play_sfx(Sfx::Homing);
                    renderer.draw_chapter_static(ch);
                    renderer.draw_play_dynamic(&game, &save_data, &fx);
                } else if input.is_just_pressed(Button::B) {
                    mode = ScreenMode::Title;
                    menu_idx = 0;
                    renderer.draw_title_static();
                    renderer.draw_title_menu(&save_data, menu_idx, chosen_chapter, fx.tick);
                    audio.play_sfx(Sfx::PolBlack);
                }
            }
        }

        // VBlank sync & hardware commit
        let mut frame = gfx.frame();
        renderer.show(&mut frame, mode, &game, &fx);
        audio.frame();
        frame.commit();
    }
}
