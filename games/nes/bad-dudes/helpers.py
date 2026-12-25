"""Bad Dudes: small routines of the fixed banks that the game calls all the time, rewritten (used by speedup.py). Same results.

- MULTIPLY ($C018, $F596): $0216-$0218 = A * $021C/$021D, 700 cycles for its 16 rounds. $021C is 0 almost always: 8 rounds without the
  high byte, 150 cycles. (The game's own rounds are kept for the others.) It leaves $021C = 0, $021D = the carry it was called with.
- NUMBER -> DIGITS ($D433, inside $D41D): $0216-$0218 was divided by 10 again and again, 24 rounds each time: 6000 cycles whenever the score
  changes. Now 100000, 10000, ... are taken off, 1500 cycles. $020F-$0214 = the digits from the lowest on, + $80, 0 = $8A; $0215 = how
  many; $0219 = the first. From 983040 on (more than six digits: the game writes over $0215) the game's own way.
- TIMERS ($F49C, in every picture): 25 pairs at $03E6 (state, time left), 5 at a time.
- ENEMIES ($EEA6): each of the 9 slots cost 50 cycles even when empty, and a slot in use 180 before the enemy's own code began: the program
  bank was set even if it was there already. $F0 = slot, $F1 = its offset while the enemy's code runs; Y = 2 * (type - 1), X = $F1. $03E3 =
  the slot, too, but only counted up: once an enemy's code has used it for something else, it is wrong for the enemies behind him, and a
  boss's health bar may show another one's health in that picture. Kept.
"""

ENEMIES_ORG, ENEMIES_END = 0xEEA6, 0xEEFC
ENEMIES_SRC = """
    LDX #7
    LDY #12
    JSR $F758
    LDX #0
    LDY #0
    STY $03E3
en_1:
    LDA $0327,X
    BMI en_2
en_next:
    INC $03E3               ; (not STY: see above)
    TXA
    CLC
    ADC #21
    TAX
    INY
    CPY #9
    BNE en_1
    LDA #0
    STA $F0
    STA $03E3
    STA $F1
    RTS
en_2:
    STY $F0
    STX $F1
    AND #$7F
    TAY
    JSR BANK
    JSR en_go
    LDX $F1
    LDY $F0
    JMP en_next
en_go:
    LDA $EEFD,Y             ; table $EEFE, two bytes for each type from 1 on
    PHA
    LDA $EEFC,Y
    PHA
    DEY
    DEY
    RTS
"""
BANK_ORG, BANK_END = 0xEF6C, 0xEFA7
BANK_SRC = """
    CPY #$20                ; which picture set, which program bank; -> Y = 2 * type
    BCS ba_1
    LDA $0334,X
    AND #$7F
    STA $0334,X
    LDA #9
    BNE ba_2
ba_1:
    LDA $0334,X
    ORA #$80
    STA $0334,X
    LDA #10
    CPY #$27
    BCC ba_2
    LDA #11
ba_2:
    CMP $9FFF               ; (a bank's last byte is its number)
    BEQ ba_3
    LDX #6
    STX $05C0
    SEI
    STX $8000
    STA $8001
    CLI
    NOP                     ; (BLOCKED in sprites.py)
    LDX $F1
ba_3:
    TYA
    ASL A
    TAY
    RTS
"""

MULTIPLY_ORG, MULTIPLY_END = 0xCF90, 0xCFE9                 # behind the new tiles' code (picture.py)
MULTIPLY_SRC = """
    STA $021B
    LDA $021C
    BEQ mu_1
    JMP $F599
mu_1:
    TXA
    PHA
    LDA #0
    STA $0216
    ROL A
    PHA                     ; the carry
    LDA $021D
    STA $0218
    LDX #4
    LDA #0
    LSR $0218
mu_2:
    BCC mu_3
    CLC
    ADC $021B
mu_3:
    ROR A
    ROR $0218
    BCC mu_4
    CLC
    ADC $021B
mu_4:
    ROR A
    ROR $0218
    DEX
    BNE mu_2
    STA $0217
    PLA
    STA $021D
    PLA
    TAX
    RTS
"""

DIGITS_ORG, DIGITS_END = 0xFDC2, 0xFECF                     # in the place of the old sprite builder, behind picture.py's
DIGITS_SRC = """
    LDA $0216
    CMP #$0F
    BCC di_1
    JMP LONG
di_1:
    LDX #4
di_2:
    LDA #0
    STA $0215
di_3:
    LDA $0218
    SEC
    SBC LOW,X
    TAY
    LDA $0217
    SBC MIDDLE,X
    STA $0219
    LDA $0216
    SBC HIGH,X
    BCC di_4
    STA $0216
    LDA $0219
    STA $0217
    STY $0218
    INC $0215
    BNE di_3
di_4:
    LDA $0215
    BNE di_5
    LDA #$0A
di_5:
    ORA #$80
    STA $0210,X
    DEX
    BPL di_2
    LDA $0218
    BNE di_6
    LDA #$0A
di_6:
    ORA #$80
    STA $020F
    LDX #5
di_7:
    LDA $020F,X
    CMP #$8A
    BNE di_8
    DEX
    BNE di_7
    LDA $020F
    CMP #$8A
    BNE di_8
    LDA #0
di_8:
    AND #$7F
    STA $0219
    INX
    STX $0215
    LDA #0
    STA $0216
    STA $0217
    STA $0218
    JMP $D452
LOW:
    .db $0A, $64, $E8, $10, $A0
MIDDLE:
    .db $00, $00, $03, $27, $86
HIGH:
    .db $00, $00, $00, $00, $01
"""

LONG_ORG = 0xF49F                                           # in the place of the old timers' loop
LONG_SRC = """
LONG:                       ; the game's loop at $D433 (going there would come by the new code again, with a part of the number)
    JSR $F511
    JSR $D405
    LDA $0216
    ORA $0217
    ORA $0218
    BNE LONG
    JMP $D452
"""


def timers_src():
    src = ['    LDX #0', 'ti_l:']
    for k in range(5):
        n, s, t = f'ti_{k}', 0x3E6 + 2 * k, 0x3E7 + 2 * k
        src.append(f'    LDA ${s:04X},X\n    BEQ {n}\n    LDA ${t:04X},X\n    BEQ {n}z\n    DEC ${t:04X},X\n    BNE {n}\n'
                   f'{n}z:\n    LDA #0\n    STA ${s:04X},X\n{n}:')
    return '\n'.join(src + ['    TXA\n    CLC\n    ADC #10\n    TAX\n    CPX #50\n    BNE ti_l\n    RTS'])


def build(patch, assemble):
    """patch(addr, room, old head, code)"""
    sizes = {}

    def put(name, org, end, head, src, syms=None):
        code, out = assemble(src, org, syms or {})
        if len(code) > end - org:
            raise SystemExit(f'{name}: {len(code)} bytes, room for {end - org}')
        patch(org, end - org, bytes.fromhex(head), code)
        sizes[name] = (len(code), end - org)
        return org + len(code)
    put('enemies', ENEMIES_ORG, ENEMIES_END, '20 5C EF A9 00 8D E3 03', ENEMIES_SRC, dict(BANK=BANK_ORG))
    put('enemies: bank', BANK_ORG, BANK_END, '8A 48 98 48 A6 F1 BD 27', BANK_SRC)
    put('multiply', MULTIPLY_ORG, MULTIPLY_END, 'FF FF FF FF', MULTIPLY_SRC)
    put('multiply: entry', 0xF596, 0xF599, '8D 1B 02', f'    JMP ${MULTIPLY_ORG:04X}')
    pos = put('digits', DIGITS_ORG, DIGITS_END, 'FF FF FF FF', DIGITS_SRC, dict(LONG=LONG_ORG))
    put('digits: entry', 0xD433, 0xD436, '20 11 F5', f'    JMP ${DIGITS_ORG:04X}')
    put('timers', pos, DIGITS_END, 'FF FF FF FF', timers_src())
    put('timers: entry', 0xF49C, 0xF4BA, 'A0 19 A2 00', f'    JMP ${pos:04X}\n' + LONG_SRC)
    return sizes
