"""python tools/common/test_asm68k.py  - asm68k.py against capstone (pip install capstone)."""
import re
import capstone
from asm68k import AsmError, assemble

SRC = """move.w $1f22(a4), d0|move.b #$c, d0|move.l #$12345678, -(a7)|movea.l (a7)+, a1|move.w d0, $1a(a4, d5.w)|move.w $ff000a.l, d1
moveq #$7f, d3|moveq #-1, d3|lea.l $4(a4), a6|lea.l (a4, d5.w), a6|jsr $20314.l|jmp (a0)|rts|nop|ext.l d3|swap d2|neg.w d1|not.w d1|clr.l (a2)+|tst.b (a0)
addq.w #$8, $40(a6)|subq.l #$1, d0|addi.w #$7a, $4(a0)|add.w #$7a, d5|sub.w d1, (a2)|sub.w (a2), d1|cmp.w $50(a6), d0|cmpi.w #$2, $1f22(a4)|cmpa.l #$ff0000, a0
adda.w #$7a, a5|and.w d0, d1|ori.w #$1000, $e(a4)|eor.w d0, d1|or.b (a0)+, d1|lsr.w #$8, d0|asl.l d1, d2|ror.b #$1, d7|btst.b #$3, $2(a0)|btst.l d1, d0|bset.b #$7, (a1)
mulu.w d1, d2|divs.w (a0), d3|movem.l d0-d7/a0-a6, -(a7)|movem.l (a7)+, d0-d7/a0-a6|movem.w d1/d3-d4, $10(a0)|st.b (a0)|sne.b d1|cmp.b d0, d1|move.w (a1, d2.l), (a3)"""


def norm(t):
    t = re.sub(r'\s+', '', t.lower())
    return t.replace('btst.l', 'btst').replace('btst.b', 'btst').replace('bset.b', 'bset').replace('bset.l', 'bset')


ALIAS = {'add.w#$7a,d5': 'addi.w#$7a,d5', 'moveq#-1,d3': 'moveq#$ff,d3'}
md = capstone.Cs(capstone.CS_ARCH_M68K, capstone.CS_MODE_M68K_000)
for t in re.split(r'[|\n]', SRC):
    code, _ = assemble(t, 0x1000)
    i = next(md.disasm(code, 0x1000), None)
    got = f'{i.mnemonic} {i.op_str}' if i else 'nothing'
    assert i and i.size == len(code), (t, code.hex(), got)
    w = norm(t)
    assert norm(got) in (w, ALIAS.get(w), w.replace('add.w#', 'addi.w#')), (t, code.hex(), got)

code, lab = assemble("a: bra b\n nop\nb: beq.s a\n dbra d1, a\n lea t(pc), a0\n move.w t(pc,d0.w), d1\nt: dc.w a, -1\n dc.b \"HI\", 0\n even", 0x2000)
assert code.hex() == '60000004' '4e71' '67f8' '51c9fff6' '41fa0006' '323b0002' '2000ffff' '48490000', code.hex()
assert lab['t'] == 0x2014
for bad in ('move.w #$12345, d0', 'addq.w #9, d0', 'move.w nowhere, d0', 'foo d0', 'move.b d0, a1', 'lea d0, a1', 'moveq #200, d0'):
    try:
        assemble(bad, 0)
    except AsmError:
        continue
    raise SystemExit(f'accepted: {bad}')
print('asm68k: all tests pass')
