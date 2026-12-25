"""Bad Dudes: the president's scene before stage 1 can be skipped (Start) or read faster (A). Used by make_baddudes_twiceasbad.py.

The scene is "stage" $02C0 = $0A, one step per frame ($A5BB in bank 6, called from $A324): $04D3 = 0 sets it up, 1 starts the timer of a
letter (slot number in $0240, 5 units), 2 waits for it and types the letter ($A633, only called here); $40 = 1 after the last one, then a pause and stage 0.
Before the first letter it waits twice (sound $13 and $AA64 each time). The original has a skip already, with Select ($0225 bit 5: presses
since the last clear), but not during these two pauses.
These are the same routines in the same place: Start (bit 4) or Select skips it, also during the pauses, and while A is held ($0221 bit 7) no pause
and no letter's timer is waited for. Without a button it takes as long as before."""
ORG, END = 0xA5BB, 0xA6B7
OLD = bytes.fromhex("""
    AD D3 04 D0 1E 20 C1 A8 A9 13 20 45 C0 20 64 AA A9 13 20 45 C0 20 64 AA EE D3 04 A9 00 8D 25 02 4C 32 A6 AD 25 02 29 20 D0 40
    AD D3 04 C9 01 D0 0E AC 40 02 A9 05 20 9F A9 EE D3 04 4C 1E A6 AD 40 02 20 0C C0 C9 FF D0 2E A9 C0 8D 20 02 20 33 A6 A9 01 8D
    D3 04 AD 20 02 29 7F 8D 20 02 AD 20 02 D0 FB A5 40 F0 10 20 64 AA A9 00 8D C0 02 8D D3 04 85 40 8D 25 02 60 A9 11 20 45 C0 A5
    39 F0 03 4C AB A6 A5 3A 0A A8 B9 B8 A6 8D 4F 02 B9 B7 A6 8D 50 02 A5 3B 18 6D 50 02 8D 50 02 90 03 EE 4F 02 A9 01 85 39 B9 C0
    A6 85 3E B9 BF A6 85 3D A4 3B B1 3D 85 3C C9 FF F0 22 C9 2C F0 1B A0 29 A9 D3 99 00 07 E6 3B A9 01 8D 1E 02 A9 3C 85 45 A9 00
    85 46 A9 80 85 4C 60 E6 3B 60 A9 00 85 4C 85 3B E6 3A A5 3A C9 04 D0 11 E6 40 A9 00 85 3A A9 00 85 39 A0 29 A9 E9 99 00 07 60""")
SRC = """
    LDA $04D3
    BNE in_run
    JSR $A8C1
    JSR in_pause
    JSR in_pause
    INC $04D3
    RTS
in_run:
    LDA $0225
    AND #$30
    BNE in_leave
    LDX $04D3
    DEX
    BNE in_poll
    LDY $0240
    LDA #5
    JSR $A99F
    INC $04D3
    BNE in_last
in_poll:
    JSR in_ready
    BCC in_x
    LDA #$C0
    STA $0220
    JSR in_type
    DEC $04D3
    LDA $0220
    AND #$7F
    STA $0220
in_sent:
    LDA $0220
    BNE in_sent
in_last:
    LDA $40
    BEQ in_x
    JSR in_wait
in_leave:
    LDA #0
    STA $02C0
    STA $04D3
    STA $40
    STA $0225
in_x:
    RTS
in_pause:
    LDA #$13
    JSR $C045
in_wait:                    ; $AA64, but for a button
    LDY $0240
    LDA #$40
    JSR $A99F
in_loop:
    LDA $0225
    AND #$30
    BNE in_x
    JSR in_ready
    BCC in_loop
    RTS
in_ready:                   ; C = 1: the timer is over, or A is held
    LDA $0221
    ASL A
    BCS in_x
    LDA $0240
    JSR $C00C
    CMP #$FF                ; (C = 1 only for $FF)
    RTS
in_type:                    ; $A633: the next letter ($3A line, $3B letter; a space takes a turn, too), or his mouth closed again ($39)
    LDA #$11
    JSR $C045
    LDA $39
    BNE in_shut
    LDA $3A
    ASL A
    TAY
    CLC
    LDA $3B
    ADC $A6B7,Y             ; where on the screen
    STA $0250
    LDA #0
    ADC $A6B8,Y
    STA $024F
    LDA #1
    STA $39
    LDA $A6C0,Y
    STA $3E
    LDA $A6BF,Y
    STA $3D
    LDY $3B
    LDA ($3D),Y
    STA $3C
    CMP #$FF
    BEQ in_line
    INC $3B
    CMP #$2C
    BEQ in_x
    LDY #$29
    LDA #$D3
    STA $0700,Y
    LDA #1
    STA $021E
    LDA #$3C
    STA $45
    LDA #0
    STA $46
    LDA #$80
    STA $4C
    RTS
in_line:
    LDA #0
    STA $4C
    STA $3B
    INC $3A
    LDA $3A
    CMP #4
    BNE in_y
    INC $40
    LDA #0
    STA $3A
in_shut:
    LDA #0
    STA $39
    LDY #$29
    LDA #$E9
    STA $0700,Y
in_y:
    RTS
"""


def build(assemble):
    code, _ = assemble(SRC, ORG, {})
    assert len(code) <= END - ORG, len(code)
    return code + b'\xEA' * (END - ORG - len(code))
