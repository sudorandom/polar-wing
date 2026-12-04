//! 4-track 18157 Hz mono shmup soundtrack and non-clipping 4-channel combat SFX mixer.

use agb::fixnum::num;
use agb::sound::mixer::{ChannelId, Frequency, Mixer, MixerController, SoundChannel, SoundData};
use polar_core::BGM_TRACK_COUNT;

use crate::assets;

fn track_data(track: u8) -> SoundData {
    match track % BGM_TRACK_COUNT {
        0 => assets::BGM_IDEAL,
        1 => assets::BGM_TRIAL,
        2 => assets::BGM_FAITH,
        _ => assets::BGM_BOSS,
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Sfx {
    PolWhite,
    PolBlack,
    Shot,
    Absorb,
    Homing,
    Hit,
    Explode,
    Chain,
    PlayerHit,
    Warning,
    ChargeFull,
}

pub struct AudioPlayer<'gba> {
    mixer: Mixer<'gba>,
    bgm_channel: Option<ChannelId>,
    shot_channel: Option<ChannelId>,
    fx_channel: Option<ChannelId>,
    event_channel: Option<ChannelId>,
    pub current_track: u8,
    pub bgm_muted: bool,
    pub sfx_muted: bool,
    shot_cd: u8,
    absorb_cd: u8,
    hit_cd: u8,
}

impl<'gba> AudioPlayer<'gba> {
    pub fn new(
        controller: &'gba mut MixerController,
        track: u8,
        bgm_muted: bool,
        sfx_muted: bool,
    ) -> Self {
        let mixer = controller.mixer(Frequency::Hz18157);
        let mut player = Self {
            mixer,
            bgm_channel: None,
            shot_channel: None,
            fx_channel: None,
            event_channel: None,
            current_track: track % BGM_TRACK_COUNT,
            bgm_muted,
            sfx_muted,
            shot_cd: 0,
            absorb_cd: 0,
            hit_cd: 0,
        };
        if !bgm_muted {
            player.start_current_track();
        }
        player
    }

    fn stop_channel(&mut self, slot: &mut Option<ChannelId>) {
        if let Some(id) = slot.take() {
            if let Some(ch) = self.mixer.channel(&id) {
                ch.stop();
            }
        }
    }

    fn start_current_track(&mut self) {
        if self.bgm_muted {
            return;
        }
        let mut bgm = self.bgm_channel.take();
        self.stop_channel(&mut bgm);
        let mut ch = SoundChannel::new_high_priority(track_data(self.current_track));
        ch.should_loop().volume(num!(0.28));
        self.bgm_channel = self.mixer.play_sound(ch);
    }

    pub fn pause_bgm(&mut self) {
        let mut bgm = self.bgm_channel.take();
        self.stop_channel(&mut bgm);
    }

    pub fn resume_bgm(&mut self) {
        if !self.bgm_muted && self.bgm_channel.is_none() {
            self.start_current_track();
        }
    }

    pub fn select_track(&mut self, track: u8) {
        let next = track % BGM_TRACK_COUNT;
        let changed = next != self.current_track || self.bgm_muted || self.bgm_channel.is_none();
        self.current_track = next;
        self.bgm_muted = false;
        if changed {
            self.start_current_track();
        }
    }

    /// Switches BGM to a stage/boss track without unmuting if the player muted music.
    pub fn set_context_track(&mut self, track: u8) {
        let next = track % BGM_TRACK_COUNT;
        if self.current_track != next {
            self.current_track = next;
            if !self.bgm_muted {
                self.start_current_track();
            }
        }
    }

    pub fn set_bgm_muted(&mut self, muted: bool) {
        self.bgm_muted = muted;
        if muted {
            self.pause_bgm();
        } else {
            self.start_current_track();
        }
    }

    /// Steps through `[IDEAL, TRIAL, FAITH, APEX, OFF]`.
    pub fn step_menu_bgm(&mut self, dir: i8) -> (u8, bool) {
        let total = (BGM_TRACK_COUNT as i8) + 1;
        let cur = if self.bgm_muted {
            BGM_TRACK_COUNT as i8
        } else {
            self.current_track as i8
        };
        let next = (cur + dir).rem_euclid(total);
        if next == BGM_TRACK_COUNT as i8 {
            self.set_bgm_muted(true);
        } else {
            self.select_track(next as u8);
        }
        (self.current_track, self.bgm_muted)
    }

    pub fn next_live_track(&mut self) -> (u8, bool) {
        if self.bgm_muted {
            self.select_track(self.current_track);
        } else {
            self.select_track((self.current_track + 1) % BGM_TRACK_COUNT);
        }
        (self.current_track, self.bgm_muted)
    }

    pub fn set_sfx_muted(&mut self, muted: bool) {
        self.sfx_muted = muted;
    }

    pub fn play_sfx(&mut self, sfx: Sfx) {
        if self.sfx_muted {
            return;
        }
        match sfx {
            Sfx::Shot => {
                if self.shot_cd > 0 {
                    return;
                }
                self.shot_cd = 4;
                let mut prev = self.shot_channel.take();
                self.stop_channel(&mut prev);
                let mut ch = SoundChannel::new(assets::SFX_SHOT);
                ch.volume(num!(0.14));
                self.shot_channel = self.mixer.play_sound(ch);
            }
            Sfx::Absorb => {
                if self.absorb_cd > 0 {
                    return;
                }
                self.absorb_cd = 3;
                let mut prev = self.fx_channel.take();
                self.stop_channel(&mut prev);
                let mut ch = SoundChannel::new(assets::SFX_ABSORB);
                ch.volume(num!(0.34));
                self.fx_channel = self.mixer.play_sound(ch);
            }
            Sfx::Hit => {
                if self.hit_cd > 0 {
                    return;
                }
                self.hit_cd = 6;
                let mut prev = self.shot_channel.take();
                self.stop_channel(&mut prev);
                let mut ch = SoundChannel::new(assets::SFX_HIT);
                ch.volume(num!(0.20));
                self.shot_channel = self.mixer.play_sound(ch);
            }
            Sfx::PolWhite | Sfx::PolBlack | Sfx::Homing => {
                let (data, vol) = match sfx {
                    Sfx::PolWhite => (assets::SFX_POL_WHITE, num!(0.40)),
                    Sfx::PolBlack => (assets::SFX_POL_BLACK, num!(0.40)),
                    _ => (assets::SFX_HOMING, num!(0.46)),
                };
                let mut prev = self.fx_channel.take();
                self.stop_channel(&mut prev);
                let mut ch = SoundChannel::new(data);
                ch.volume(vol);
                self.fx_channel = self.mixer.play_sound(ch);
            }
            Sfx::Explode | Sfx::Chain | Sfx::PlayerHit | Sfx::Warning | Sfx::ChargeFull => {
                let (data, vol) = match sfx {
                    Sfx::Explode => (assets::SFX_EXPLODE, num!(0.44)),
                    Sfx::Chain => (assets::SFX_CHAIN, num!(0.48)),
                    Sfx::PlayerHit => (assets::SFX_PLAYER_HIT, num!(0.54)),
                    Sfx::ChargeFull => (assets::SFX_FULL, num!(0.50)),
                    _ => (assets::SFX_WARNING, num!(0.50)),
                };
                let mut prev = self.event_channel.take();
                self.stop_channel(&mut prev);
                let mut ch = SoundChannel::new(data);
                ch.volume(vol);
                self.event_channel = self.mixer.play_sound(ch);
            }
        }
    }

    pub fn frame(&mut self) {
        self.shot_cd = self.shot_cd.saturating_sub(1);
        self.absorb_cd = self.absorb_cd.saturating_sub(1);
        self.hit_cd = self.hit_cd.saturating_sub(1);
        self.mixer.frame();
    }
}
