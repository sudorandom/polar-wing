//! Compile-time GBA asset imports (4bpp backgrounds, sprites, and 18157 Hz mono PCM audio).

use agb::sound::mixer::SoundData;

agb::include_background_gfx!(
    pub mod backgrounds,
    "090c18",
    BG_TILES => "assets/bg_tiles.png",
    TITLE_BG => deduplicate "assets/title_bg.png",
);

agb::include_aseprite!(
    pub mod sprites,
    16x16 "assets/spr_player.png",
    16x16 "assets/spr_shots.png",
    8x8 "assets/spr_bullets.png",
    16x16 "assets/spr_enemies_16.png",
    32x32 "assets/spr_enemies_32.png",
    16x16 "assets/spr_fx_16.png",
    32x16 "assets/spr_badges.png",
);

pub static BGM_IDEAL: SoundData = agb::include_wav!("assets/bgm_ideal.wav");
pub static BGM_TRIAL: SoundData = agb::include_wav!("assets/bgm_trial.wav");
pub static BGM_FAITH: SoundData = agb::include_wav!("assets/bgm_faith.wav");
pub static BGM_BOSS: SoundData = agb::include_wav!("assets/bgm_boss.wav");

pub static SFX_POL_WHITE: SoundData = agb::include_wav!("assets/sfx_pol_white.wav");
pub static SFX_POL_BLACK: SoundData = agb::include_wav!("assets/sfx_pol_black.wav");
pub static SFX_SHOT: SoundData = agb::include_wav!("assets/sfx_shot.wav");
pub static SFX_ABSORB: SoundData = agb::include_wav!("assets/sfx_absorb.wav");
pub static SFX_HOMING: SoundData = agb::include_wav!("assets/sfx_homing.wav");
pub static SFX_HIT: SoundData = agb::include_wav!("assets/sfx_hit.wav");
pub static SFX_EXPLODE: SoundData = agb::include_wav!("assets/sfx_explode.wav");
pub static SFX_CHAIN: SoundData = agb::include_wav!("assets/sfx_chain.wav");
pub static SFX_PLAYER_HIT: SoundData = agb::include_wav!("assets/sfx_player_hit.wav");
pub static SFX_WARNING: SoundData = agb::include_wav!("assets/sfx_warning.wav");
pub static SFX_FULL: SoundData = agb::include_wav!("assets/sfx_full.wav");
