rom := "polar-wing.gba"
elf := "polar_gba/target/thumbv4t-none-eabi/release/polar_gba"

# Run core tests and build the verified GBA ROM
all: test rom

# Lint proto/polar/v1/save.proto and rebuild proto/descriptor.pb with buf
proto:
    buf lint
    buf build -o proto/descriptor.pb

# Regenerate Polar Wing pixel art graphics & 18157 Hz audio assets
assets:
    python3 tools/gen_assets.py

# Check Rust formatting across polar_core and polar_gba
fmt:
    cd polar_core && cargo fmt --check
    cd polar_gba && cargo fmt --check

# Run Clippy with warnings denied across both crates
clippy:
    cd polar_core && cargo clippy --all-targets -- -D warnings
    cd polar_gba && cargo clippy --release -- -D warnings

# Run core game engine + OmniBuf wire conformance unit tests on host
test:
    cd polar_core && cargo test

# Build release GBA ELF binary
build:
    cd polar_gba && cargo build --release

# Package and verify release GBA ROM (polar-wing.gba)
rom: build
    agb-gbafix {{elf}} -p -t POLARWING -c APWG -m 01 -o {{rom}}
    python3 tools/verify_rom_header.py {{rom}}

# Build ROM and launch in mGBA
run: rom
    /Applications/mGBA.app/Contents/MacOS/mGBA {{rom}}

# Inspect a GBA .sav file as JSON via the omnibuf CLI
inspect-save sav="polar-wing.sav":
    python3 tools/inspect_save.py {{sav}}

# Clean build artifacts and generated ROMs
clean:
    cd polar_core && cargo clean
    cd polar_gba && cargo clean
    rm -f {{rom}} ikaruga-gba.gba
