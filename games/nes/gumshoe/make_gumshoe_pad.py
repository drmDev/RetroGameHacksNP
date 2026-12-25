"""Build the 'Controller' hack of Gumshoe (USA, Europe).nes: aim and shoot with a joypad.

Usage: python make_gumshoe_pad.py "<Gumshoe (USA, Europe).nes>" [output.nes]

ROM: NES 2.0 header, mapper 66 (GxROM): 128 KiB PRG as four 32 KiB banks switched as a whole at
$8000, 32 KiB CHR as four 8 KiB banks. File offset of CPU address a in PRG bank b =
0x10 + b*0x8000 + (a - 0x8000). Banks 0-2 run the stages (each has its own copy of the engine:
NMI $8031, main loop $8000), bank 3 the title, the intro letter and the Game Over screen
(NMI $8047). Sprites use pattern table $0000 (PPUCTRL $90: 8x8 sprites).

How the original reads the Zapper (port 2, $4017: bit 4 = trigger, bit 3 = 0 when light is seen):
  trigger  LDA $4017 / AND #$10 (bank 0 $C59F, 1 $B42D, 2 $C2A6, 3 $98F8): held 2 frames sets
           the shot flag $C5 ($C7 counts frames held; a release re-arms). Bank 3 uses it alone on
           the title, the "pull trigger" letter and the Game Over screen ($25 = $0C).
  shot     (bank 0 $C5FC; banks 1/2 at their copies) clears the OAM buffer ($D30C), puts the
           sprite-0 marker at Y $E8 X $B0, NMI palette list $23 = 1 (black background, white
           sprites), then polls light in a loop until the sprite-0 hit at line 233:
    blank  first frame, only the marker on screen: light means a lamp (cheat), the shot ends
           (bank 0 $C62E, 1 $B4BC, 2 $C335).
    steps  one frame per target, $D2 counting down: each live shootable object ($0600 table,
           12-byte entries, $64 = current) drawn as a white silhouette ($C6FB), then at $D2 = 0
           Stevenson's (a 24x48 block). Light credits the object on screen ($0602 = 2) or, for
           Stevenson, $CD (he jumps, no bullet spent) (bank 0 $C665, 1 $B4F3, 2 $C36C).
           Unlike Hogan's Alley the screen is not a frame behind the buffer: during a poll the
           OAM buffer holds exactly the white sprites on screen.
  game over (bank 3 $861A): blank frame ($8640), then palette list $1E lights the text in
           light blue ($865A); light there continues (3 lives, 50 bullets, $88A4).
  The engine's shot routine in bank 3 ($9915, polls $9987/$99BE) is never called.
Joypad 1 is read every NMI: raw byte at $72 (A B Sel St U D L R from bit 7), pressed at $70.
The game only uses Start (pause).

Patches (PRG), per bank (addresses in HOOKS below; bank 3 has only trigger, blank, game over, NMI end):
  trigger  AD 17 40 -> JSR TRIGGER: A on pad 1 pulls the trigger (and makes the pad the aiming
           device); a Zapper trigger still works and makes the Zapper the aiming device. It reads
           pad 1 itself ($4016), since bank 3 never reads it ($72 is stale there).
  blank    AD 17 40 -> JSR LIGHT_BLANK: pad shot -> no light (never a cheat).
  steps    AD 17 40 -> JSR LIGHT_HIT: pad shot -> light when the aim point lies inside a sprite
           of the OAM buffer (slots 1-63, 8x8, grown by HIT_MARGIN = 4 px on every side); otherwise it waits for the
           sprite-0 hit itself and returns no light, so each step is tested once.
  game over $865A AD 17 40 -> JSR LIGHT_ALWAYS: a pad shot always continues.
  $801E    A9 00 85 20 -> JSR FRAME_END / NOP (banks 0-2): the end of the main loop's frame
           (LDA #0 / STA $20, then wait for the NMI). Moves the crosshair with the D-pad
           (4 px/frame, 8 with B) and, during play ($24 = 0, $25 = 4) when the pad is the aiming
           device, draws a 16x16 reticle in OAM slots 0-3 so the 8-sprites-per-line limit never
           hides it. The game's sprites in those slots move to free (hidden) slots.
  NMI end  68 A8 68 -> JMP NMI_EXIT (banks 0-2 $8063, bank 3 $8076): after the DMA has shown
           the frame, puts slots 0-3 and the borrowed slots back as the game left them, then
           ends the NMI (PLA TAY PLA TAX PLA PLP RTI) itself.
  $E480    FF... (unused in every bank) -> the routines above, the same bytes in all 4 banks.
Zapper shots behave exactly as before: the light hooks read $4017 unless the pad is in use.

Patches (CHR):
  sprite tile $FF (blank in all four CHR banks, never displayed) -> one quarter of the reticle,
         drawn 4 times with flips in sprite palette 2 (the HUD's; light ring, red edges in
         stage 1, the colours vary a little by stage).

RAM ($0778-$07EF is never used by the game, only cleared): $07A0 aim X, $07A1 Y, $07A2 pad flag,
$07A3 speed, $07A4 restore pending, $07A5 init marker ($A5), $07A6 saved X, $07A7 pad 1 as
read by TRIGGER, $07B0-$07BF saved slots 0-3, $07C0-$07CF saved bytes of the borrowed slots, $07D0/$07D4/$07D8/$07DC their OAM
offsets (0 = none).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

PRG_BANK = 0x8000
CHR_BASE = 0x10 + 4 * PRG_BANK
CODE_ORG = 0xE480
CODE_END = 0xE700  # $FF filler up to $E6FF in all four banks; the reset code is at $E700

XHAIR_TILE = 0xFF
XHAIR = [  # top-left quarter of a 16x16 reticle, drawn 4 times with H/V flips; white (1)
    "....3333",  # ring and centre inside dark (3) edges. Aim point: the reticle centre.
    "..331111",
    ".3113333",
    ".313....",
    "313.....",
    "313.....",
    "313...33",
    "313...31",
]
XHAIR_PAL = 2
HIT_MARGIN = 4  # px of slack around each 8x8 target sprite for a pad shot (Zapper unchanged)

SYMBOLS = {
    'PAD': 0x72, 'J2': 0x4017, 'JOY1': 0x4016, 'PADRAW': 0x07A7, 'PPUSTATUS': 0x2002, 'OAM': 0x0200, 'FLAG20': 0x20,
    'MODE24': 0x24, 'STATE25': 0x25,
    'CX': 0x07A0, 'CY': 0x07A1, 'PADSHOT': 0x07A2, 'SPD': 0x07A3, 'PENDING': 0x07A4,
    'MAGIC': 0x07A5, 'SAVEX': 0x07A6, 'BORROW': 0x07D0, 'SAVE0': 0x07B0, 'SAVEB': 0x07C0,
    'TILE': XHAIR_TILE, 'PAL': XHAIR_PAL, 'PLAY': 0x04,
    'XMIN': 8, 'XMAX': 248, 'YMIN': 16, 'YMAX': 224, 'MARGIN': HIT_MARGIN, 'SPAN': 8 + 2 * HIT_MARGIN,
}

CODE = """
; ---- trigger: return A with bit 4 set while the trigger is pulled. Reads pad 1 itself: bank 3
; (title, letter, Game Over) never reads it, so $72 is stale there.
TRIGGER:
    STX SAVEX
    LDA #$01
    STA JOY1
    LSR A
    STA JOY1
    LDX #$08
read_pad:
    LDA JOY1            ; bit 0 = pad, bit 1 = Famicom expansion pad, as the game reads them
    AND #$03
    CMP #$01            ; C = pressed
    ROL PADRAW
    DEX
    BNE read_pad
    LDX SAVEX
    LDA PADRAW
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

; ---- light polls: bit 3 clear = light seen
LIGHT_BLANK:
    LDA PADSHOT
    BEQ real_light
    LDA #$08            ; no light
    RTS
real_light:
    LDA J2
    RTS

LIGHT_ALWAYS:
    LDA PADSHOT
    BEQ real_light
    LDA #$00            ; light
    RTS

; ---- target step: light if the aim point is inside a sprite on screen (slots 1-63)
LIGHT_HIT:
    LDA PADSHOT
    BEQ real_light
    STX SAVEX
    LDX #$04
hit_loop:
    LDA OAM,X
    CMP #$EF
    BCS hit_next        ; hidden
    LDA CY              ; rows Y+1 .. Y+8
    SEC
    SBC OAM,X
    CLC
    ADC #MARGIN-1
    CMP #SPAN
    BCS hit_next
    LDA CX
    SEC
    SBC OAM+3,X
    CLC
    ADC #MARGIN
    CMP #SPAN
    BCC hit_yes
hit_next:
    INX
    INX
    INX
    INX
    BNE hit_loop
hit_wait:               ; no hit: let this step's frame end as the original loop would
    BIT PPUSTATUS
    BVC hit_wait
    LDX SAVEX
    LDA #$08
    RTS
hit_yes:
    LDX SAVEX
    LDA #$00
    RTS

; ---- end of the main loop's frame: move and draw the crosshair, then LDA #0 / STA $20
FRAME_END:
    LDA MAGIC
    CMP #$A5
    BEQ move
    LDA #$A5
    STA MAGIC
    LDA #$80
    STA CX
    LDA #$80
    STA CY
    STA PADSHOT         ; nonzero: the pad is the aiming device, show the reticle
    LDA #$00
    STA PENDING
move:
    LDA PAD
    AND #$8F            ; A or D-pad: switch to the pad
    BEQ no_pad
    STA PADSHOT
no_pad:
    LDA #$04
    STA SPD
    BIT PAD             ; V = bit 6 = B button
    BVC slow
    ASL SPD
slow:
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
    BCC moved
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
moved:
    LDA PADSHOT         ; Zapper in use: no reticle
    BEQ frame_out
    LDA MODE24          ; demo / title
    BNE frame_out
    LDA STATE25         ; only while playing
    CMP #PLAY
    BNE frame_out
    LDA PENDING
    BNE frame_out
    JSR DRAW
frame_out:
    LDA #$00
    STA FLAG20
    RTS

; slots 0-3 -> SAVE0; each visible one also moves to a free (hidden) slot, whose old bytes
; go to SAVEB and whose offset to BORROW (both indexed by 4 * quarter; offset 0 = none)
DRAW:
    LDX #$0F
save0:
    LDA OAM,X
    STA SAVE0,X
    DEX
    BPL save0
    LDY #$FC            ; free-slot search, from slot 63 down to slot 4
    LDX #$00            ; X = 4 * quarter
borrow:
    LDA #$00
    STA BORROW,X
    LDA OAM,X
    CMP #$EF
    BCS next_quarter    ; hidden: nothing to move
find:
    CPY #$0C            ; no free slot left: the sprite is not shown this frame
    BEQ next_quarter
    LDA OAM,Y
    CMP #$EF
    BCS found
    DEY
    DEY
    DEY
    DEY
    BNE find
found:
    TYA
    STA BORROW,X
    LDA OAM,Y
    STA SAVEB,X
    LDA OAM+1,Y
    STA SAVEB+1,X
    LDA OAM+2,Y
    STA SAVEB+2,X
    LDA OAM+3,Y
    STA SAVEB+3,X
    LDA OAM,X
    STA OAM,Y
    LDA OAM+1,X
    STA OAM+1,Y
    LDA OAM+2,X
    STA OAM+2,Y
    LDA OAM+3,X
    STA OAM+3,Y
    DEY
    DEY
    DEY
    DEY
next_quarter:
    INX
    INX
    INX
    INX
    CPX #$10
    BNE borrow
    ; reticle in slots 0-3
    LDX #$00
    LDY #$00
quarter:
    LDA CY
    CLC
    ADC QDY,X
    STA OAM,Y
    LDA #TILE
    STA OAM+1,Y
    LDA QATTR,X
    STA OAM+2,Y
    LDA CX
    CLC
    ADC QDX,X
    STA OAM+3,Y
    INY
    INY
    INY
    INY
    INX
    CPX #$04
    BNE quarter
    LDA #$01
    STA PENDING
    RTS

; ---- end of the NMI, after the DMA: give the game its sprites back
NMI_EXIT:
    LDA PENDING
    BEQ nmi_out
    LDX #$0C
restore:
    LDA SAVE0,X
    STA OAM,X
    LDA SAVE0+1,X
    STA OAM+1,X
    LDA SAVE0+2,X
    STA OAM+2,X
    LDA SAVE0+3,X
    STA OAM+3,X
    LDA BORROW,X
    BEQ restored
    TAY
    LDA SAVEB,X
    STA OAM,Y
    LDA SAVEB+1,X
    STA OAM+1,Y
    LDA SAVEB+2,X
    STA OAM+2,Y
    LDA SAVEB+3,X
    STA OAM+3,Y
restored:
    DEX
    DEX
    DEX
    DEX
    BPL restore
    LDA #$00
    STA PENDING
nmi_out:
    PLA
    TAY
    PLA
    TAX
    PLA
    PLP
    RTI

QDY:                    ; sprite Y is one line above its first row
    .db $F7, $F7, $FF, $FF
QDX:
    .db $F8, $00, $F8, $00
QATTR:                  ; flipped per quarter, in front of the background
    .db PAL, PAL+$40, PAL+$80, PAL+$C0
"""

AD4017 = bytes.fromhex('AD1740')
NMI_END = bytes.fromhex('68A868')
# per PRG bank: (cpu addr, original bytes, routine)
HOOKS = {
    0: [(0xC59F, AD4017, 'TRIGGER'), (0xC62E, AD4017, 'LIGHT_BLANK'), (0xC665, AD4017, 'LIGHT_HIT'),
        (0x801E, bytes.fromhex('A9008520'), 'FRAME_END'), (0x8063, NMI_END, 'NMI_EXIT')],
    1: [(0xB42D, AD4017, 'TRIGGER'), (0xB4BC, AD4017, 'LIGHT_BLANK'), (0xB4F3, AD4017, 'LIGHT_HIT'),
        (0x801E, bytes.fromhex('A9008520'), 'FRAME_END'), (0x8063, NMI_END, 'NMI_EXIT')],
    2: [(0xC2A6, AD4017, 'TRIGGER'), (0xC335, AD4017, 'LIGHT_BLANK'), (0xC36C, AD4017, 'LIGHT_HIT'),
        (0x801E, bytes.fromhex('A9008520'), 'FRAME_END'), (0x8063, NMI_END, 'NMI_EXIT')],
    3: [(0x98F8, AD4017, 'TRIGGER'), (0x8640, AD4017, 'LIGHT_BLANK'), (0x865A, AD4017, 'LIGHT_ALWAYS'),
        (0x8076, NMI_END, 'NMI_EXIT')],
}


def prg_off(bank, addr):
    return 0x10 + bank * PRG_BANK + (addr - 0x8000)


def tile_bytes(rows):
    def plane(bit):
        return bytes(sum(1 << (7 - x) for x, c in enumerate(r) if c != '.' and int(c) & bit)
                     for r in rows)
    return plane(1) + plane(2)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Gumshoe (Controller).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != 0x10 + 0x20000 + 0x8000 or rom[:4] != b'NES\x1a' or rom[4:6] != b'\x08\x04':
        sys.exit('Expected the 163,856-byte Gumshoe (USA, Europe) iNES ROM.')

    code, sym = assemble(CODE, CODE_ORG, SYMBOLS)
    if CODE_ORG + len(code) > CODE_END:
        sys.exit(f'code too big: {len(code)} bytes')

    def hook(name):
        op = 0x4C if name == 'NMI_EXIT' else 0x20
        new = bytes([op, sym[name] & 0xFF, sym[name] >> 8])
        return new + b'\xEA' if name == 'FRAME_END' else new

    for bank, hooks in HOOKS.items():
        patches = [(a, old, hook(name)) for a, old, name in hooks]
        patches.append((CODE_ORG, b'\xFF' * len(code), code))
        for addr, old, new in patches:
            o = prg_off(bank, addr)
            if rom[o:o + len(old)] != old:
                sys.exit(f'bank {bank} ${addr:04X}: expected {old.hex(" ")}, found '
                         f'{rom[o:o + len(old)].hex(" ")} (wrong ROM revision?)')
            rom[o:o + len(new)] = new

    for chr_bank in range(4):
        t = CHR_BASE + chr_bank * 0x2000 + 16 * XHAIR_TILE
        if any(rom[t:t + 16]):
            sys.exit(f'CHR bank {chr_bank} tile ${XHAIR_TILE:02X} is not empty (wrong ROM revision?)')
        rom[t:t + 16] = tile_bytes(XHAIR)

    open(dst, 'wb').write(rom)
    print(f'{dst}: code {len(code)} bytes at ${CODE_ORG:04X}-${CODE_ORG + len(code) - 1:04X}')


if __name__ == '__main__':
    main()
