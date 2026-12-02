#!/usr/bin/env python3
"""Verify GBA ROM cartridge header, Nintendo boot logo, complement checksum, and SRAM marker."""

import sys

EXPECTED_LOGO_PREFIX = bytes.fromhex("24ffae51699aa221")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: verify_rom_header.py <path/to/rom.gba>", file=sys.stderr)
        return 1

    path = sys.argv[1]
    with open(path, "rb") as f:
        data = f.read()

    if len(data) < 0xC0:
        raise SystemExit(f"ROM too small: {len(data)} bytes")
    if len(data) % 4 != 0:
        raise SystemExit(f"ROM size not 4-byte aligned: {len(data)} bytes")

    logo_prefix = data[0x04:0x0C]
    if logo_prefix != EXPECTED_LOGO_PREFIX:
        raise SystemExit(f"Invalid Nintendo logo prefix: {logo_prefix.hex()}")

    title = data[0xA0:0xAC].rstrip(b"\x00").decode("ascii", errors="replace")
    code = data[0xAC:0xB0].decode("ascii", errors="replace")
    maker = data[0xB0:0xB2].decode("ascii", errors="replace")
    fixed_96 = data[0xB2]
    if fixed_96 != 0x96:
        raise SystemExit(f"Invalid fixed header byte at 0xB2: 0x{fixed_96:02x}")

    stored_chk = data[0xBD]
    calc_chk = (-(sum(data[0xA0:0xBD]) + 0x19)) & 0xFF
    if stored_chk != calc_chk:
        raise SystemExit(
            f"Header checksum mismatch: stored=0x{stored_chk:02x}, computed=0x{calc_chk:02x}"
        )

    sram_idx = data.find(b"SRAM_V")
    if sram_idx < 0 or sram_idx % 4 != 0:
        raise SystemExit(f"Missing or unaligned SRAM_V marker (idx={sram_idx})")

    print(
        f"OK: {path} | {len(data)} bytes | title={title} code={code} maker={maker} "
        f"| checksum=0x{stored_chk:02x} | SRAM_V@0x{sram_idx:x}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
