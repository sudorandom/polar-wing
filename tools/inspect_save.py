#!/usr/bin/env python3
"""Extract the active OmniBuf save packet from a Polar Wing `.sav` (agb_save SRAM)
file and decode it via the `omnibuf` CLI (both blind and schema-aware via buf descriptor).
"""

import os
import struct
import subprocess
import sys
import zlib

BLOCK_SIZE = 128
BLOCK_HEADER_SIZE = 8
BLOCK_TYPE_GLOBAL = 1
BLOCK_TYPE_SLOT = 2
BLOCK_TYPE_DATA = 3
SLOT_STATE_VALID = 1


def read_varint_leb128(data: bytes, pos: int) -> tuple[int, int]:
    """Decode postcard's unsigned LEB128 byte-slice length prefix."""
    val = 0
    shift = 0
    while pos < len(data):
        b = data[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            return val, pos
        shift += 7
    raise ValueError("Truncated postcard length varint")


def extract_omnibuf_packet(sav_bytes: bytes) -> bytes:
    if len(sav_bytes) < BLOCK_SIZE * 2:
        raise ValueError(f"Save file too small ({len(sav_bytes)} bytes)")

    num_blocks = len(sav_bytes) // BLOCK_SIZE

    def block(idx: int) -> bytes:
        return sav_bytes[idx * BLOCK_SIZE : (idx + 1) * BLOCK_SIZE]

    g = block(0)
    _, g_type = struct.unpack_from("<HH", g, 0)
    if g_type != BLOCK_TYPE_GLOBAL or g[8:12] != b"agbS":
        raise ValueError("Not an agb_save SRAM image (missing agbS global header)")

    magic = g[14:46].rstrip(b"\x00").decode("ascii", errors="replace")
    print(f"SRAM container: agb_save | magic={magic}", file=sys.stderr)

    best_slot = None
    for idx in range(1, num_blocks):
        b = block(idx)
        _, b_type = struct.unpack_from("<HH", b, 0)
        if b_type != BLOCK_TYPE_SLOT:
            continue
        state, logical_id, first_data, _first_meta, _res, gen, crc32_stored, length = (
            struct.unpack_from("<BBHHHIII", b, 8)
        )
        if state == SLOT_STATE_VALID and logical_id == 0:
            if best_slot is None or gen > best_slot[0]:
                best_slot = (gen, first_data, crc32_stored, length)

    if best_slot is None:
        raise ValueError("No valid save slot 0 found in SRAM image")

    gen, cur_block, crc32_stored, length = best_slot
    payload = bytearray()
    visited = set()
    while cur_block != 0 and len(payload) < length:
        if cur_block in visited or cur_block >= num_blocks:
            raise ValueError(f"Corrupt block chain at block {cur_block}")
        visited.add(cur_block)
        b = block(cur_block)
        _, b_type, next_block = struct.unpack_from("<HHH", b, 0)
        if b_type != BLOCK_TYPE_DATA:
            raise ValueError(f"Expected DATA block at {cur_block}, got type {b_type}")
        payload.extend(b[BLOCK_HEADER_SIZE:])
        cur_block = next_block

    raw_slot = bytes(payload[:length])
    crc32_calc = zlib.crc32(raw_slot) & 0xFFFFFFFF
    if crc32_calc != crc32_stored:
        raise ValueError(
            f"Slot CRC32 mismatch: stored=0x{crc32_stored:08x}, calc=0x{crc32_calc:08x}"
        )

    pkt_len, offset = read_varint_leb128(raw_slot, 0)
    omnibuf_pkt = raw_slot[offset : offset + pkt_len]
    if len(omnibuf_pkt) != pkt_len:
        raise ValueError("Truncated OmniBuf packet inside slot")

    print(
        f"Slot 0 (gen={gen}, crc32=0x{crc32_stored:08x}): extracted {len(omnibuf_pkt)}B OmniBuf packet",
        file=sys.stderr,
    )
    return omnibuf_pkt


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: inspect_save.py <path/to/polar-wing.sav> [jq-filter]", file=sys.stderr)
        return 1

    sav_path = sys.argv[1]
    jq_filter = sys.argv[2] if len(sys.argv) > 2 else None

    with open(sav_path, "rb") as f:
        sav_bytes = f.read()

    pkt = extract_omnibuf_packet(sav_bytes)

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    desc_path = os.path.join(repo_root, "proto", "descriptor.pb")

    cmd = ["omnibuf", "decode"]
    if os.path.exists(desc_path):
        cmd += ["-s", desc_path, "-t", "polar.v1.SaveData"]
    if jq_filter:
        cmd += ["-q", jq_filter]

    proc = subprocess.run(cmd, input=pkt, check=True)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
