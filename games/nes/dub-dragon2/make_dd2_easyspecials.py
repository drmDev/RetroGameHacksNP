"""Build the 'Easy Specials' hack of Double Dragon II - The Revenge (USA) (Rev 1).nes.

Usage: python make_dd2_easyspecials.py "<Double Dragon II - The Revenge (USA) (Rev 1).nes>" [output.nes]

The hyper knee (flying knee) can be done in the first half of the crouch after a jump landing
or after getting up (4 ticks, ~8 frames), instead of only in its last 2 ticks (~4 frames).
The jumping spin kick window around the top of a jump is doubled the same way (2 -> 4 ticks).

ROM: iNES, mapper 4 (MMC3), 128 KiB PRG (16 x 8 KiB banks), 128 KiB CHR.
File offset of a byte in 8 KiB PRG bank b at CPU address a = 0x10 + b * 0x2000 + (a & 0x1FFF).

RAM (X = player 0/1; the player logic runs every other frame, so one "tick" = 2 frames):
  $43,X   state (bit 7 = already initialised). $12 = crouch: after a jump landing, and after
          getting up from a fall (state $19 lying -> $12). $3A = hyper knee.
  $55,X   state counter. In the crouch (handler $866B, PRG bank 4): set to 0 on entry, then
          INC each tick; at 8 the state goes back to 0 (standing). So the crouch lasts 8 ticks,
          with $55 = 1..7 at the input check.
  $042E,X buttons pressed this tick (bits 7/6 = the two attack buttons, A+B = $C0).
  $E2,X   held D-pad (bits 1-0 = left/right).
  $0435   difficulty (0 practice, 1 warrior, 2 supreme master).

  $0325,X vertical speed in a jump: +8 at take-off, -1 per tick, -8 when falling (signed).
  $0446,X bit 7 set: no spin kick (always the plain jump kick).

Input handlers by state: table $80A4 (PRG bank 12 at $8000), state $12 -> $8283:
  $82AD  A+B pressed and Left/Right held:
  $82B3  LDA $55,X / LDX $0435 / CMP $82C8,X / BCC $82C4 -> knee ($3A) when $55 >= table value.
  $82C8  06 06 06: the knee is only taken at $55 = 6 or 7, the last two ticks (4 frames) of
         the 8-tick crouch, for all three difficulties.

Patches (PRG bank 12):
  $82BB  90 07     -> B0 07      BCC -> BCS: no knee when $55 >= table value (was: when below).
  $82C8  06 06 06  -> 05 05 05   so the knee is taken at $55 = 1..4: the first half of the
                                 8-tick crouch, from the landing / getting up on (~8 frames).
  $8253  jump (states $06, $08): A or B pressed -> jump kick $35, or spin kick $39 when
         lo <= $0325,X <= hi (unsigned compares: hi table $827D, lo table $8280, by $0435).
  $827D  02 02 02  -> 03 03 03   hi: spin kick at speed 3..0 instead of 2..1, i.e. one more
  $8280  01 01 01  -> 00 00 00   lo: tick on each side of the original window, up to the top
                                 of the jump (4 ticks, ~8 frames instead of ~4). Negative
                                 speeds can't be reached by these unsigned compares.
The single-button move from the crouch ($82A1, state $3B, $55 <= 3) is unchanged.
"""
import sys

PRG_BANK = 12
PATCHES = [  # (cpu addr, original bytes, new bytes)
    (0x827D, "02 02 02", "03 03 03"),
    (0x8280, "01 01 01", "00 00 00"),
    (0x82BB, "90 07", "B0 07"),
    (0x82C8, "06 06 06", "05 05 05"),
]


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else "Double Dragon II - Easy Specials.nes"
    rom = bytearray(open(src, "rb").read())
    if len(rom) != 0x40010 or rom[:8] != bytes.fromhex("4E45531A08104008"):
        sys.exit("Expected Double Dragon II - The Revenge (USA) (Rev 1), 262,160 bytes (iNES).")

    for addr, old, new in PATCHES:
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        o = 0x10 + PRG_BANK * 0x2000 + (addr & 0x1FFF)
        if rom[o:o + len(old)] != old:
            sys.exit(f"Unexpected bytes at ${addr:04X} (bank {PRG_BANK}): {rom[o:o + len(old)].hex(' ')}")
        rom[o:o + len(new)] = new

    open(dst, "wb").write(rom)
    print(f"Wrote {dst}")


if __name__ == "__main__":
    main()
