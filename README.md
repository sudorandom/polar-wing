# Polar Wing (Game Boy Advance)

<p align="center">
  <img src="docs/cartridge.png" alt="Polar Wing Game Boy Advance Cartridge" width="560" />
</p>

A 2D dual-polarity vertical shoot-'em-up built in Rust with `agb` for Game Boy Advance emulators and real GBA hardware.

## Download

- **[Download `polar-wing.gba` (Latest Release)](https://github.com/sudorandom/polar-wing/releases/latest/download/polar-wing.gba)** ([SHA-256](https://github.com/sudorandom/polar-wing/releases/latest/download/polar-wing.gba.sha256))
- [View release notes and all releases](https://github.com/sudorandom/polar-wing/releases/latest)

Load `polar-wing.gba` in any GBA emulator (mGBA, RetroArch, OpenEmu, Delta) or copy it to a flashcart or handheld.

## Screenshots

| Title Screen | White Polarity & Chaining |
| :---: | :---: |
| ![Polar Wing Title Screen](docs/screenshots/title.png) | ![Polar Wing Gameplay](docs/screenshots/gameplay.png) |

| Black Polarity & Frigate Crossfire | Pause & BGM Switcher |
| :---: | :---: |
| ![Polar Wing Polarity Combat](docs/screenshots/polarity_fx.png) | ![Polar Wing Pause Menu](docs/screenshots/pause.png) |

## Gameplay & Features

- **Full-Width 240x160 Playfield + Slim Top HUD**: Gameplay spans all 30 horizontal tiles (`240x152` open playfield) beneath a minimal 1-row (8 px) top bar showing ships, score, 3-slot chain tracker, polarity emblem, and laser charge bar. Boss HP appears cleanly on row 2 only during boss fights.
- **Instant Polarity Switching**: Press `B` or `L` to flip between **White (Light)** and **Black (Shadow)**. Same-polarity bullets absorb harmlessly into your energy gauge (+100 pts each). Opposite-polarity bullets are lethal against the tight 3 px center core. Twin lasers and homing bolts deal 2x damage to opposite-polarity enemies.
- **3-of-a-Kind Chain System**: Destroy three enemies of the same polarity in a row (`W-W-W` or `B-B-B`) to advance the chain multiplier (`100`, `200`, `400`, `800`, up to `25,600` per trio). Every wave spawns in choreographed triplets and alternating lanes.
- **Curved 2D Homing Lasers & Clear Charge Cues**: Every 4 absorbed bullets fill one homing stock (up to 12). Once charged, the top gauge turns gold, flashes `R!` (`RMAX` at full charge), and twin glowing energy orbs appear on your fighter's wings (orbiting your ship at max charge). Press `R` to unleash a staggered barrage that fans outward and steers into locked targets using Q24.8 fixed-point trigonometry.
- **Pure 2D Parallax Chapters & Bosses**: Three chapters (`CH1 IDEAL`, `CH2 TRIAL`, `CH3 FAITH`) scroll two independent 32x32 hardware tilemaps (deep sky/foundry/starfield plus foreground girders/bulkheads/monoliths) with zero 3D perspective gimmicks. Each chapter ends with a multi-phase boss (`AETHER`, `VORTEX`, and `MONOLITH`) and an `S`/`A`/`B`/`C` rank screen.
- **Difficulty Modes**: `EASY` removes revenge bullets and grants 5 ships. `NORMAL` adds absorbable same-polarity revenge bullets and 3 ships (extends at 50k and 150k). `HARD` increases bullet speed, fuller revenge bursts, and a 1.5x score multiplier.
- **4-Track 18157 Hz Soundtrack & Combat SFX**: Four original looping shmup tracks (`IDEAL`, `TRIAL`, `FAITH`, `APEX`) plus 10 combat SFX across non-overlapping mixer channels. Press `SELECT` during play to cycle tracks live.
- **OmniBuf + Protobuf Saves in 32KiB SRAM**: Persistent high scores, per-chapter best ranks, lifetime stats, difficulty, and audio settings live in `proto/polar/v1/save.proto` (linted via `buf`) and encode as self-describing OmniBuf v1 packets inside `agb::save::SaveSlotManager`.

## Controls

| Button | Action |
|---|---|
| `D-Pad` | 8-way ship movement |
| `Hold A` | Fire twin polarity lasers |
| `B` or `L` | Switch polarity (`WHITE` / `BLACK`) |
| `R` | Release Homing Laser barrage |
| `SELECT` | Live-switch BGM track (`IDEAL`, `TRIAL`, `FAITH`, `APEX`) |
| `START` | Pause mission (Resume, BGM, SFX, Restart, Title) |

## Building & Running

Prerequisites: [`mise`](https://mise.jdx.dev/) (installs Rust `nightly-2026-07-25` with `rust-src`/`rustfmt`/`clippy`, `just`, `buf`, and `agb-gbafix` from `mise.toml`), Python 3, `omnibuf` (for save inspection), and `mGBA`.

```sh
# Install pinned build tools via mise
mise install

# Lint proto/polar/v1/save.proto and rebuild proto/descriptor.pb
just proto

# Run core simulation + OmniBuf wire conformance tests on host
just test

# Regenerate 4bpp pixel art & 18157 Hz audio assets
just assets

# Check formatting and Clippy across both crates
just fmt
just clippy

# Build and verify release GBA ROM (polar-wing.gba)
just rom

# Launch in mGBA
just run

# Inspect a GBA .sav file as JSON via the omnibuf CLI
just inspect-save polar-wing.sav
```

## Flashing to Real Hardware

`polar-wing.gba` includes a valid Nintendo logo header, computed header checksum (`agb-gbafix`), and an embedded `SRAM_Vnnn` marker so flashcarts (EverDrive GBA Mini, EZ-Flash Omega DE) and emulators (mGBA, RetroArch, OpenEmu, Delta) automatically configure 32KiB SRAM saving.

## Project Layout

- `polar_core/`: Zero-`alloc` `#![no_std]` simulation crate (Q24.8 fixed-point trig/steering, polarity & 3-chain scoring, homing lasers, 3 choreographed chapters + 3 multi-phase bosses, OmniBuf v1 codec, and unit tests).
- `polar_gba/`: GBA runtime built on `agb 0.25` (4-layer scrolling parallax + HUD renderer, 128-OAM budgeted sprite pipeline, 18157 Hz audio mixer, particle/shake/badge FX, and 32KiB SRAM persistence).
- `tools/gen_assets.py`: Dependency-free Python 3 generator for all 4bpp PNG assets and 18157 Hz WAV audio.
- `proto/polar/v1/save.proto`: Protobuf schema for cartridge SRAM persistence.
