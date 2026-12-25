"""Build the 'No Repeats' hack of Rock N' Roll Racing (USA).sfc (SNES, LoROM, 1 MiB, no header).

Usage: python make_rnrr_norepeats.py "<Rock N' Roll Racing (USA).sfc>" [output.sfc]

1. One division per planet.
   RAM $0299 = planet (0 Chem VI .. 5 Inferno), $029A = division (1 = Division B, raced first;
   0 = Division A, raced second). After a qualifying season the routine at $81:C940 toggles
   $029A and only increments the planet when it goes 0 -> 1. Every "this planet is finished"
   event (Braddock's line, the announcer script, the launch/planet-change sequence, and the
   end-of-game check) is gated on $029A == 0. The patch keeps $029A at 1 (Division B) forever,
   always advances the planet, and ungates those end-of-planet events so they fire after
   Division B instead of after Division A.
   - $81:C96E  advance: LDA $029A / EOR #1 / STA $029A / BEQ +  ->  LDA #1 / STA $029A / NOPs
   - $81:C6F9  qualified message: 0x40 + division  ->  always 0x40 ("SIT DOWN, STRAP IN...")
   - $81:CB25  announcer script: BNE (skip if Division B)  ->  NOP NOP
   - $81:CF64  launch sequence + final-planet check: BEQ (run if Division A)  ->  BRA
2. Shop prices halved. Prices are 4-byte little-endian BCD dollars; the shop both displays and
   charges from these tables, so halving the data halves both.
   - $81:92AE  18 entries: car prices (3 shop slots x 6 planets)
   - $81:9B96  20 entries: engine, tires, shocks, armor (3 levels each), weapon charges (6),
               drop-item charges (2)
Finally the internal SNES checksum is recomputed.

Notes:
Money is $13BB (BCD).
"""
import sys


def off(addr):
    return ((addr >> 16) & 0x7F) * 0x8000 + (addr & 0x7FFF)


CODE_PATCHES = [
    # (snes addr, original bytes, new bytes)
    (0x81C96E, "AD 9A 02 49 01 8D 9A 02 F0 0D", "A9 01 8D 9A 02 EA EA EA EA EA"),
    (0x81C6F9, "AD 9A 02 29 FF 00", "A9 00 00 29 FF 00"),
    (0x81CB25, "AD 9A 02 D0 29", "AD 9A 02 EA EA"),
    (0x81CF64, "AD 9A 02 F0 01 60", "AD 9A 02 80 01 60"),
]

PRICE_TABLES = [(0x8192AE, 18), (0x819B96, 20)]  # (snes addr, entry count)


def bcd_to_int(b):
    n = int.from_bytes(b, "little")
    return int(f"{n:x}")


def int_to_bcd(v):
    return int(str(v), 16).to_bytes(4, "little")


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else "Rock N' Roll Racing - No Repeats.sfc"
    rom = bytearray(open(src, "rb").read())
    if len(rom) != 0x100000 or rom[0x7FC0:0x7FD4] != b"ROCK N' ROLL RACING ":
        sys.exit("Expected the 1 MiB headerless Rock N' Roll Racing (USA) ROM.")

    for addr, old, new in CODE_PATCHES:
        old, new, o = bytes.fromhex(old), bytes.fromhex(new), off(addr)
        if rom[o:o + len(old)] != old:
            sys.exit(f"Unexpected bytes at ${addr:06X}: {rom[o:o + len(old)].hex(' ')}")
        rom[o:o + len(new)] = new

    for addr, count in PRICE_TABLES:
        for i in range(count):
            o = off(addr) + 4 * i
            price = bcd_to_int(rom[o:o + 4])
            if price % 2 or not 1000 <= price <= 999999:
                sys.exit(f"Unexpected price {price} at ${addr + 4 * i:06X}")
            rom[o:o + 4] = int_to_bcd(price // 2)

    rom[0x7FDC:0x7FE0] = b"\xFF\xFF\x00\x00"
    s = sum(rom) & 0xFFFF
    rom[0x7FDC:0x7FDE] = (s ^ 0xFFFF).to_bytes(2, "little")
    rom[0x7FDE:0x7FE0] = s.to_bytes(2, "little")

    open(dst, "wb").write(rom)
    print(f"Wrote {dst}")


if __name__ == "__main__":
    main()
