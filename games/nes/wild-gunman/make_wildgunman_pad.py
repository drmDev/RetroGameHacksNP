"""Build the 'Controller' hack of Wild Gunman (Japan, USA) (En).nes: play with a joypad.

Usage: python make_wildgunman_pad.py "<Wild Gunman (Japan, USA) (En).nes>" [output.nes]

Same engine family as Duck Hunt and Hogan's Alley, different hit detection.
ROM: iNES, mapper 0 (NROM-128), vertical mirroring, 16 KiB PRG mirrored at $8000/$C000, 8 KiB CHR.
File offset of CPU address a = 0x10 + (a - 0xC000).

How the original reads the Zapper (port 2, $4017: bit 4 = trigger, bit 3 = 0 when light is seen):
  $D01C  trigger: LDA $4017 / AND #$10, debounced into $A0/$A1/$B9; a pull then release sets the
         shot flag $A2. Called every frame before the shot routine: title $C13D (shot routine
         entry $D054), Games A/B $C92C ($D04B), Game C $DA8C ($D04B).
  $D04B  shot: $B0 = number of extra steps and $23 = first step from the table $DEB6 at $3E
         ($3E = 0 Game A and title, 2 Game B, 5 Game C), scroll X $0A = $FF, which shows the
         second nametable ($2400): a "flash screen" of solid tiles whose attributes split it
         into zones. Each step's VRAM list (pointer table $C731, entry $23-1) blacks out the
         background palettes except the colour(s) of one zone, which turn white:
           Game A  step 3: palettes 0 and 1 colour 3 = the whole screen (any shot at the
                   screen hits once "FIRE!" is up);
           Game B  steps 4, 5: palette 0 colour 3 (left half), then palette 1 (right half);
           Game C  steps $0B-$0F: one window or the door each (palettes 0-3 colour 1, palette 0
                   colour 2).
         The outlaws are sprites, and sprites are off during the flash.
  $D08D  first poll, display off (the frame after $C5DF): light here means the gun points at a
         lamp; the shot misses.
  $D0BA  next polls, one frame per step, background only. The screen shows step
         $DEB6[$3E + 1 + $1C]; light credits zone $1C. On the title screen ($30 != 0) light
         starts the game ($05FF = 1); no light cycles the game selection ($05FF = 2).
Joypad 1 is read in the NMI ($C265): raw byte at $16 (A B Sel St U D L R from bit 7). The game
only uses Start and Select.

Controls: A fires. Games A and C: the D-pad moves a crosshair (B held: faster). Game B: the two
outlaws take all 64 sprite slots ($A5 swaps the two 32-slot halves), 8 per line where they
stand side by side, so there is no crosshair: Left/Right picks the outlaw (the aim point jumps
to the middle of the left or right half; the last direction pressed counts, left by default).

Patches (PRG):
  $D01C  AD 17 40        -> 20 lo hi    JSR TRIGGER: A on pad 1 pulls the trigger (and makes the
                                        pad the aiming device); a Zapper trigger still works.
  $D08D  AD 17 40        -> 20 lo hi    JSR LIGHT_BLANK: pad shot -> no light (never a cheat).
         The display is off for this whole frame, so on its first call (just after the NMI)
         the hook reads VRAM through $2006/$2007: the flash-screen tile and attribute under the
         aim point at the current scroll ($08, $0A, $0B), then that pixel's pattern bits. It
         keeps palette*4 + colour (0 = backdrop) and puts $2000/$2005 back from $08/$0A/$0B.
  $D0BA  AD 17 40        -> 20 lo hi    JSR LIGHT_BOX: pad shot -> light when that palette colour
                                        is white in the step on screen (always on the title).
                                        The lit sets (LIT_LO/LIT_HI) are worked out below from
                                        the ROM's own step lists.
  $C071  20 B3 C0        -> 20 lo hi    JSR FRAME: the main loop's call of the state dispatcher
                                        ($C0B3, table $C114 by state $33), then XHAIR.
         Reads the D-pad and draws the crosshair: one sprite, tile $FD (the game's own 8x8 "+"
         sparkle), sprite palette 1, in OAM slot 0 so it is in front and never dropped. Slot 0's
         sprite is shown in a hidden slot meanwhile. Not drawn in the demo ($30 != 0), in Game
         B, nor after a Zapper shot until the D-pad or A is used.
  $C0A6  A0 01 84 22     -> 20 lo hi EA JSR NMI_RESTORE (ends with the replaced LDY #$01 / STY $22),
         at the end of the NMI, after the DMA: puts slot 0 and the borrowed slot back, so the
         game's own sprite list is untouched outside the DMA.
  $F041  FF... (unused)  -> the routines above.
  $FF00  FF... (unused)  -> DRAW, NMI_RESTORE and the tables.
Zapper shots behave exactly as before: the light hooks read $4017 unless the pad is in use.

Patches (CHR):
  sprite tile $FD: the "+" had arms of 4 px left/up but 3 px right/down of its centre (4, 4),
         so it looked off-centre as a crosshair; its left and top tip pixels are cleared
         (XHAIR_OLD -> XHAIR_NEW). Any other use of the tile by the game loses those 2 pixels.

RAM (page $07 is never touched by the game, nor cleared at reset): $07D0-$07D9 lookup scratch,
$07E0 saved slot 0 (4 bytes), $07E4 saved borrowed slot (4), $07E8 borrowed slot offset
(0 = none), $07E9 swap pending, $07F0 aim X, $07F1 Y, $07F2 pad flag, $07F3 speed,
$07F4 flash pixel (palette*4 + colour), $07F5 lookup done, $07FF init marker ($A5).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

CODE_ORG = 0xF041
CODE_END = 0xF300  # $F041-$F2FF is $FF filler
CODE2_ORG = 0xFF00
CODE2_END = 0xFFF4  # $FF00-$FFF3 is $FF filler; $FFF4 is a JMP table

STEP_TABLE = 0xDEB6     # per mode ($3E): number of extra steps, then the step ids
STEP_MODES = (0, 2, 5)  # $3E for title/Game A, Game B, Game C
VRAM_LISTS = 0xC731     # step id n -> list pointer at +2*(n-1)
EXPECTED_LIT = {3: {3, 7}, 4: {3}, 5: {7}, 0x0B: {1}, 0x0C: {5}, 0x0D: {9}, 0x0E: {13}, 0x0F: {2}}
WHITE = (0x20, 0x30)

CHR_BASE = 0x10 + 0x4000
XHAIR_TILE = 0xFD
XHAIR_OLD = [  # the game's "+" sparkle: arms of 4 px left/up but 3 px right/down of (4, 4)
    "....2...",
    "....2...",
    "...323..",
    "..32223.",
    "22222222",
    "..32223.",
    "...323..",
    "....2...",
]
XHAIR_NEW = [  # left and top tips trimmed: symmetric 7x7 around the aim pixel (4, 4)
    "........",
    "....2...",
    "...323..",
    "..32223.",
    ".2222222",
    "..32223.",
    "...323..",
    "....2...",
]

SYMBOLS = {
    'PAD': 0x16, 'J2': 0x4017, 'OAM': 0x0200, 'PPUCTRL': 0x08, 'SCX': 0x0A, 'SCY': 0x0B,
    'MODE': 0x3F, 'STEPOFS': 0x3E, 'STEPNO': 0x1C, 'DEMO': 0x30, 'STEPS': STEP_TABLE,
    'DISPATCH': 0xC0B3,
    'NTS': 0x07D0, 'WX': 0x07D1, 'WY': 0x07D2, 'TILE': 0x07D3, 'TMP': 0x07D4, 'TMP2': 0x07D5,
    'ATTR': 0x07D6, 'PALX': 0x07D7, 'PLO': 0x07D8, 'PHI': 0x07D9,
    'SAVE0': 0x07E0, 'SAVEH': 0x07E4, 'HIDX': 0x07E8, 'SWAPPED': 0x07E9,
    'CX': 0x07F0, 'CY': 0x07F1, 'PADSHOT': 0x07F2, 'SPD': 0x07F3, 'PIX': 0x07F4,
    'LOOKED': 0x07F5, 'MAGIC': 0x07FF,
    'XTILE': 0xFD, 'XATTR': 0x01,
    'XMIN': 8, 'XMAX': 248, 'YMIN': 16, 'YMAX': 216,
    'BLEFT': 0x50, 'BRIGHT': 0xB0, 'BAIMY': 0x80,
}

CODE = """
; ---- trigger (every frame, before the shot routine): A with bit 4 set while pulled
TRIGGER:
    LDA #$00
    STA LOOKED          ; a new shot looks the flash pixel up again
    LDA PAD
    BPL zapper          ; bit 7 = A button
    LDA #$10
    STA PADSHOT
    RTS
zapper:
    LDA J2
    AND #$10
    BEQ trig_out
    LDA #$00
    STA PADSHOT
    LDA #$10
trig_out:
    RTS

; ---- first poll, display off for the whole frame: bit 3 clear would mean light seen
LIGHT_BLANK:
    LDA PADSHOT
    BNE pad_blank
real_light:
    LDA J2
    RTS
pad_blank:
    LDA LOOKED
    BNE no_light
    INC LOOKED          ; first call comes right after the NMI: VRAM is ours
    JSR LOOKUP
no_light:
    LDA #$08
    RTS

; ---- step polls: light when the flash pixel's colour is white in the step on screen
LIGHT_BOX:
    LDA PADSHOT
    BEQ real_light
    LDA DEMO            ; title screen: any shot counts (starts the game)
    BNE lit
    LDA STEPOFS
    SEC                 ; step id = STEPS[$3E + 1 + $1C]
    ADC STEPNO
    TAY
    LDA STEPS,Y
    AND #$0F
    TAY
    LDA PIX
    CMP #$08
    BCS pix_hi
    TAX
    LDA LIT_LO,Y
    AND BITS,X
    BEQ no_light
    BNE lit
pix_hi:
    AND #$07
    TAX
    LDA LIT_HI,Y
    AND BITS,X
    BEQ no_light
lit:
    LDA #$00
    RTS

; ---- per-frame aim update and crosshair
FRAME:
    JSR DISPATCH
XHAIR:
    LDA MAGIC
    CMP #$A5
    BEQ xh_move
    LDA #$A5
    STA MAGIC
    LDA #$80
    STA CX
    LDA #$78
    STA CY
    STA PADSHOT         ; nonzero: the pad is the aiming device
xh_move:
    LDA DEMO
    BNE xh_out
    LDA PAD
    AND #$8F            ; A or D-pad: switch to the pad
    BEQ xh_nopad
    STA PADSHOT
xh_nopad:
    LDA MODE
    CMP #$01
    BNE xh_aim
    LDA #BAIMY          ; Game B: Left/Right pick the outlaw, no crosshair
    STA CY
    LDA CX
    CMP #BRIGHT
    BEQ b_side
    LDA #BLEFT
    STA CX
b_side:
    LDA PAD
    LSR A               ; Right
    BCC b_noright
    LDX #BRIGHT
    STX CX
b_noright:
    LSR A               ; Left
    BCC xh_out
    LDX #BLEFT
    STX CX
xh_out:
    RTS
xh_aim:
    LDA #$04
    STA SPD
    BIT PAD             ; V = bit 6 = B button
    BVC xh_slow
    ASL SPD
xh_slow:
    LDA PAD
    LSR A               ; Right
    BCC no_right
    PHA
    LDA CX
    CLC
    ADC SPD
    BCS clamp_right
    CMP #XMAX+1
    BCC set_right
clamp_right:
    LDA #XMAX
set_right:
    STA CX
    PLA
no_right:
    LSR A               ; Left
    BCC no_left
    PHA
    LDA CX
    SEC
    SBC SPD
    BCC clamp_left
    CMP #XMIN
    BCS set_left
clamp_left:
    LDA #XMIN
set_left:
    STA CX
    PLA
no_left:
    LSR A               ; Down
    BCC no_down
    PHA
    LDA CY
    CLC
    ADC SPD
    BCS clamp_down
    CMP #YMAX+1
    BCC set_down
clamp_down:
    LDA #YMAX
set_down:
    STA CY
    PLA
no_down:
    LSR A               ; Up
    BCC xh_draw
    LDA CY
    SEC
    SBC SPD
    BCC clamp_up
    CMP #YMIN
    BCS set_up
clamp_up:
    LDA #YMIN
set_up:
    STA CY
xh_draw:
    LDA PADSHOT         ; last used the Zapper: no crosshair
    BEQ xh_out
    JMP DRAW

; ---- PIX = palette*4 + colour of the screen pixel at (CX, CY), read from VRAM
LOOKUP:
    LDA PPUCTRL
    AND #$03
    STA NTS
    LDA CX
    CLC
    ADC SCX
    STA WX
    BCC wx_ok
    LDA NTS
    EOR #$01
    STA NTS
wx_ok:
    LDA CY
    CLC
    ADC SCY
    BCS wy_wrap
    CMP #240
    BCC wy_ok
    SBC #240            ; carry is set
    BCS wy_flip
wy_wrap:
    ADC #$0F            ; carry is set: sum - 256 + 16
wy_flip:
    TAX
    LDA NTS
    EOR #$02
    STA NTS
    TXA
wy_ok:
    STA WY
    LDA NTS
    ASL A
    ASL A
    STA NTS             ; nametable n -> address high bits n*4
    BIT $2002           ; reset the address latch
    ; tile at $2000 + n*$400 + (WY/8)*32 + WX/8
    LDA WY
    ASL A
    ASL A
    AND #$E0
    STA TMP
    LDA WX
    LSR A
    LSR A
    LSR A
    ORA TMP
    TAX
    LDA WY
    LSR A
    LSR A
    LSR A
    LSR A
    LSR A
    LSR A
    ORA NTS
    ORA #$20
    JSR VREAD
    STA TILE
    ; attribute at $23C0 + n*$400 + (WY/32)*8 + WX/32
    LDA WY
    LSR A
    LSR A
    AND #$38
    STA TMP
    LDA WX
    LSR A
    LSR A
    LSR A
    LSR A
    LSR A
    ORA TMP
    ORA #$C0
    TAX
    LDA NTS
    ORA #$23
    JSR VREAD
    STA ATTR
    LDA WY              ; shift = 4 for the lower 16 lines + 2 for the right 16 columns
    AND #$10
    LSR A
    LSR A
    STA TMP
    LDA WX
    AND #$10
    LSR A
    LSR A
    LSR A
    ORA TMP
    TAX
    LDA ATTR
    CPX #$00
    BEQ attr_done
attr_shift:
    LSR A
    DEX
    BNE attr_shift
attr_done:
    AND #$03
    ASL A
    ASL A
    STA PALX
    ; pattern bytes at table ($08 bit 4) + tile*16 + WY%8, +8
    LDA PPUCTRL
    AND #$10
    STA TMP2
    LDA TILE
    LSR A
    LSR A
    LSR A
    LSR A
    ORA TMP2
    STA TMP2
    LDA TILE
    ASL A
    ASL A
    ASL A
    ASL A
    STA TMP
    LDA WY
    AND #$07
    ORA TMP
    STA TMP
    TAX
    LDA TMP2
    JSR VREAD
    STA PLO
    LDA TMP
    ORA #$08
    TAX
    LDA TMP2
    JSR VREAD
    STA PHI
    LDA WX              ; bring pixel WX%8 to bit 7
    AND #$07
    TAX
    BEQ px_bits
px_shift:
    ASL PLO
    ASL PHI
    DEX
    BNE px_shift
px_bits:
    LDA #$00
    ASL PHI
    ROL A
    ASL PLO
    ROL A
    BEQ px_store        ; colour 0: the backdrop, $3F00
    ORA PALX
px_store:
    STA PIX
    BIT $2002           ; put the scroll back for the next frame
    LDA PPUCTRL
    STA $2000
    LDA SCX
    STA $2005
    LDA SCY
    STA $2005
    RTS

VREAD:                  ; A = address high, X = low; returns the byte (after the dummy read)
    STA $2006
    STX $2006
    LDA $2007
    LDA $2007
    RTS

"""

CODE2 = """
; ---- crosshair sprite (from XHAIR), in OAM slot 0
DRAW:
    LDX #$03            ; keep slot 0; NMI_RESTORE puts it back
save0:
    LDA OAM,X
    STA SAVE0,X
    DEX
    BPL save0
    LDX #$04            ; show it in the first hidden slot meanwhile
find:
    LDA OAM,X
    CMP #$EF
    BCS found
    INX
    INX
    INX
    INX
    BNE find            ; none left: X = 0, slot 0's sprite skips a frame
found:
    STX HIDX
    TXA
    BEQ put
    LDY #$00
borrow:
    LDA OAM,X
    STA SAVEH,Y
    LDA SAVE0,Y
    STA OAM,X
    INX
    INY
    CPY #$04
    BNE borrow
put:
    LDA CY              ; tile $FD: centre at pixel (4, 4); sprite Y is one line above
    SEC
    SBC #$05
    STA OAM
    LDA #XTILE
    STA OAM+1
    LDA #XATTR
    STA OAM+2
    LDA CX
    SEC
    SBC #$04
    STA OAM+3
    LDA #$01
    STA SWAPPED         ; last: an NMI in the middle of this restores nothing
    RTS

; ---- end of NMI, after the OAM DMA. Replaces LDY #$01 / STY $22 at $C0A6.
NMI_RESTORE:
    LDA SWAPPED
    BEQ restored
    LDA #$00
    STA SWAPPED
    LDX HIDX
    BEQ restore0
    LDY #$00
unborrow:
    LDA SAVEH,Y
    STA OAM,X
    INX
    INY
    CPY #$04
    BNE unborrow
restore0:
    LDX #$03
restore0_loop:
    LDA SAVE0,X
    STA OAM,X
    DEX
    BPL restore0_loop
restored:
    LDY #$01
    STY $22
    RTS

"""

BITS = """
BITS:
    .db $01, $02, $04, $08, $10, $20, $40, $80
"""


def prg_off(addr):
    return 0x10 + (addr - 0xC000)


def lit_sets(rom):
    """Step id -> set of palette*4+colour that its VRAM list turns white."""
    def byte(a):
        return rom[prg_off(a)]

    steps = set()
    for m in STEP_MODES:
        steps.update(byte(STEP_TABLE + m + 1 + i) for i in range(byte(STEP_TABLE + m) + 1))
    lit = {}
    for s in sorted(steps):
        p = byte(VRAM_LISTS + 2 * (s - 1)) | byte(VRAM_LISTS + 2 * (s - 1) + 1) << 8
        pal = {}
        while byte(p):
            addr = byte(p) << 8 | byte(p + 1)
            cnt = byte(p + 2)
            n = cnt & 0x3F or 0x40
            step = 32 if cnt & 0x80 else 1
            if cnt & 0x40:
                vals, p = [byte(p + 3)] * n, p + 4
            else:
                vals, p = [byte(p + 3 + i) for i in range(n)], p + 3 + n
            for i, v in enumerate(vals):
                a = addr + i * step
                if 0x3F00 <= a < 0x4000:
                    a &= 0x1F
                    if a & 0x13 == 0x10:  # $3F10/14/18/1C mirror $3F00/04/08/0C
                        a &= 0x0F
                    pal[a] = v
        lit[s] = {a for a, v in pal.items() if a < 0x10 and v in WHITE}
    return lit


def tile_bytes(rows):
    def plane(bit):
        return bytes(sum(1 << (7 - x) for x, c in enumerate(r) if c != '.' and int(c) & bit)
                     for r in rows)
    return plane(1) + plane(2)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Wild Gunman (Controller).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != 0x10 + 0x4000 + 0x2000 or rom[:4] != b'NES\x1a' or rom[4:6] != b'\x01\x01':
        sys.exit('Expected the 24,592-byte Wild Gunman (Japan, USA) (En) iNES ROM.')

    lit = lit_sets(rom)
    if lit != EXPECTED_LIT:
        sys.exit(f'unexpected flash steps {lit} (wrong ROM revision?)')
    lo = [sum(1 << c for c in lit.get(s, ()) if c < 8) for s in range(16)]
    hi = [sum(1 << (c - 8) for c in lit.get(s, ()) if c >= 8) for s in range(16)]
    asm2 = CODE2 + BITS + 'LIT_LO:\n    .db ' + ', '.join(f'${b:02X}' for b in lo) + \
        '\nLIT_HI:\n    .db ' + ', '.join(f'${b:02X}' for b in hi) + '\n'

    code2, sym2 = assemble(asm2, CODE2_ORG, dict(SYMBOLS))
    if CODE2_ORG + len(code2) > CODE2_END:
        sys.exit(f'block 2 too big: {len(code2)} bytes')
    code, sym = assemble(CODE, CODE_ORG, sym2)
    if CODE_ORG + len(code) > CODE_END:
        sys.exit(f'code too big: {len(code)} bytes')

    def jsr(name):
        return bytes([0x20, sym[name] & 0xFF, sym[name] >> 8])

    patches = [
        # (cpu addr, original, new)
        (0xD01C, bytes.fromhex('AD1740'), jsr('TRIGGER')),
        (0xD08D, bytes.fromhex('AD1740'), jsr('LIGHT_BLANK')),
        (0xD0BA, bytes.fromhex('AD1740'), jsr('LIGHT_BOX')),
        (0xC071, bytes.fromhex('20B3C0'), jsr('FRAME')),
        (0xC0A6, bytes.fromhex('A0018422'), jsr('NMI_RESTORE') + b'\xEA'),
        (CODE_ORG, b'\xFF' * len(code), code),
        (CODE2_ORG, b'\xFF' * len(code2), code2),
    ]
    for addr, old, new in patches:
        o = prg_off(addr)
        if rom[o:o + len(old)] != old:
            sys.exit(f'${addr:04X}: expected {old.hex(" ")}, found {rom[o:o + len(old)].hex(" ")}'
                     ' (wrong ROM revision?)')
        rom[o:o + len(new)] = new

    t = CHR_BASE + 16 * XHAIR_TILE
    if rom[t:t + 16] != tile_bytes(XHAIR_OLD):
        sys.exit(f'CHR tile ${XHAIR_TILE:02X} differs (wrong ROM revision?)')
    rom[t:t + 16] = tile_bytes(XHAIR_NEW)

    open(dst, 'wb').write(rom)
    print(f'{dst}: code {len(code)} bytes at ${CODE_ORG:04X}-${CODE_ORG + len(code) - 1:04X}, '
          f'{len(code2)} at ${CODE2_ORG:04X}-${CODE2_ORG + len(code2) - 1:04X}')


if __name__ == '__main__':
    main()
