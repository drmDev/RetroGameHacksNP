"""Patch a played SA-1 build (same code layout as its savestates) with an SA-1 PC sampler:
the S-CPU NMI exit sends the SA-1 an NMI every frame; the handler records PC/PB/S/stack in I-RAM $31E0."""
import sys; sys.path.insert(0, 'tools/common')
from asm65816 import assemble
src, dst = sys.argv[1], sys.argv[2]
d = bytearray(open(src, 'rb').read())
def off(a): return ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)
def put(a, old, new):
    o = off(a)
    if old is not None: assert d[o:o+len(old)] == bytes(old), (hex(a), d[o:o+len(old)].hex())
    d[o:o+len(new)] = new
code = '''
idle:   INC $3130
        PHP
        SEP #$20
        LDA #$5C
        STA $003014
        LDA #$40
        STA $003015
        LDA #$F1
        STA $003016
        LDA #$A0
        STA $003017
        LDA #$10
        STA $00220A
        PLP
        RTS
'''
put(0xA0F100, b'\xff' * 4, assemble('.a16\n.i16\n' + code, 0xA0F100)[0])
nmi = '''
        PHP
        REP #$30
        PHA
        LDA $0031E0
        INC
        STA $0031E0
        LDA $06,S
        STA $0031E2
        LDA $08,S
        STA $0031E4
        TSC
        CLC
        ADC #$0008
        STA $0031E6
        LDA $09,S
        STA $0031E8
        LDA $0B,S
        STA $0031EA
        LDA $0D,S
        STA $0031EC
        LDA $0F,S
        STA $0031EE
        SEP #$20
        LDA #$10
        STA $00220B
        REP #$20
        PLA
        PLP
        RTI
'''
put(0xA0F140, b'\xff' * 4, assemble('.a16\n.i16\n' + nmi, 0xA0F140)[0])
out = '''
        LDA #$14
        STA $002205
        LDA #$30
        STA $002206
        LDA #$10
        STA $002200
        RTL
'''
put(0xA0F1C0, b'\xff' * 4, assemble('.a8\n.i16\n' + out, 0xA0F1C0)[0])
put(0xA08426, b'\xEE\x30\x31', b'\x20\x00\xF1')
put(0xA0944B, bytes.fromhex('a9008f002200'), bytes.fromhex('22c0f1a0eaea'))
open(dst, 'wb').write(d)
