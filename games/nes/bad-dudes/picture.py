"""Bad Dudes: what the picture's NMI does ($CA73), rewritten where the game had to wait for it (used by speedup.py).

NEW TILES OF THE LEVEL ($4C bit 0; $CDD5 -> $CEBF columns, $CF74 rows). The level code puts two columns or two rows of tiles into $0421 on and
their attributes into $0244 on, sets the bit, and waits for it to be clear before it builds the next ones (bank 7 $A945, $AF82, $B299 ...).
The game sent them in up to four portions, one for each picture. When the players change floors (stages 4, 6 and 7), the level code redraws a
whole screen that way, one step of the game for each two rows: the game ran at 40 % of its speed for a second. Here all of it goes in one
picture: the sprites and 64 tiles and 8 attributes take 1500 of the 2270 cycles that there are.
- $04E0 bit 7: rows (64 tiles from $19/$1A on; attributes to $34/$35 if $36), else columns ($3C tiles to $19/$1A, the others up to $3F
  to the next column; attributes if $04E0 bit 6: up to number $3A, to $3D/$3E, 8 apart).
- $1B = which portion comes next and $0243 = where it begins are obeyed (a savestate of the old version may be in the middle) and left as
  after the last portion.
"""

RUN_ORG = 0xFD01                                             # in the place of the old sprite builder ($FCE8-$FECE, see sprites.py)
OLD_BUILDER, OLD_BUILDER_END = 0xFCE8, 0xFECF

ENTRY_ORG, ENTRY_END = 0xCDD5, 0xCDEE
ENTRY_SRC = """
    LDA $6E
    BIT $04E0
    BMI en_r
    ORA #4                  ; downwards
    STA $2000
    JMP COLS
en_r:
    AND #$FB
    STA $2000
    JMP ROWS
"""

SEND_ORG, SEND_END = 0xCEBF, 0xCFE9
SEND_SRC = """
COLS:
    LDA $1B
    BNE co_att
co_l:
    LDA $19
    STA $2006
    LDA $1A
    STA $2006
    LDY $3C                 ; up to $3C (the first column) or $3F
    CPY $0243
    BEQ co_2
    BCS co_1
co_2:
    LDY $3F
co_1:
    TYA
    SEC
    SBC $0243
    STY $0243
    JSR SEND
    LDY $0243
    CPY $3F
    BEQ co_t
    INC $1A
    BNE co_l
co_t:
    LDA #0                  ; the tiles are done
    STA $0243
    BIT $04E0
    BVC done
    LDY #0
    BEQ co_a
co_att:
    LDY #0                  ; (portion 1 begins with the first attribute, 2 where 1 has ended)
    CMP #1
    BEQ co_a
    LDY $0243
co_a:
    LDX $3E
    CLC
co_al:
    LDA $3D
    STA $2006
    STX $2006
    LDA $0244,Y
    STA $2007
    TXA
    ADC #8
    TAX
    INY
    CPY $3A
    BCC co_al
    STX $3E
no40:
    LDA $04E0
    AND #$BF
    STA $04E0
done:
    LDA #0
    STA $1B
    STA $0243
    LDA $4C
    AND #$FE
    STA $4C
    RTS

ROWS:
    LDA $1B
    BNE ro_att
    LDA $19
    STA $2006
    LDA $1A
    STA $2006
    LDY $0243
    BNE ro_2
    CLC
    ADC #$20
    STA $1A
    LDY #$20
    TYA
    JSR SEND                ; (the second row follows the first)
ro_2:
    LDY #$40
    LDA #$20
    JSR SEND
    LDA $36
    BEQ done
ro_att:
    LDA $34
    STA $2006
    LDA $35
    STA $2006
    LDY #0
ro_l:
    LDA $0244,Y
    STA $2007
    INY
    CPY #8
    BNE ro_l
    LDA #0
    STA $36
    BEQ no40

SEND:                       ; A tiles (1 to 32) up to number Y (without it)
    ASL A
    STA $1B                 ; (0 again at the end)
    ASL A
    ADC $1B
    STA $1B
    LDA #>RUN
    PHA
    LDA #<RUN+191
    SEC
    SBC $1B
    PHA
    RTS
"""


def run_src():
    """32 tiles, entered so that as many as wanted are left"""
    return '\n'.join(f'    LDA ${0x421 - 32 + i:04X},Y\n    STA $2007' for i in range(32)) + '\n    RTS'


def build(patch, assemble):
    """patch(addr, end, old head (hex), code)"""
    sizes = {}
    run, _ = assemble(run_src(), RUN_ORG, {})
    assert len(run) == 193 and RUN_ORG & 0xFF == 1
    code, syms = assemble(SEND_SRC, SEND_ORG, dict(RUN=RUN_ORG))
    entry, _ = assemble(ENTRY_SRC, ENTRY_ORG, dict(COLS=syms['COLS'], ROWS=syms['ROWS']))
    for name, org, end, head, data in (
            ('new tiles', SEND_ORG, SEND_END, 'A5 1B 0A A8 B9 CD CE 48', code),
            ('new tiles: entry', ENTRY_ORG, ENTRY_END, 'AD E0 04 30 0A A5 6E 09 04', entry),
            ('new tiles: run', OLD_BUILDER, OLD_BUILDER_END, 'AD 00 05 EE 00 05 29 07', b'\xFF' * (RUN_ORG - OLD_BUILDER) + run)):
        if len(data) > end - org:
            raise SystemExit(f'{name}: {len(data)} bytes, room for {end - org}')
        patch(org, end - org, bytes.fromhex(head), data)
        sizes[name] = (len(data), end - org)
    return sizes
