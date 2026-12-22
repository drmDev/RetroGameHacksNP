"""List the instructions whose absolute operand addresses WRAM $0000-$1FFF (phase C of the
Super Star Wars SA-1 RAM relocation: those operands move to $6000-$7FFF, the BW-RAM window).

usage: python lowsites.py <rom> codemap.tsv out.txt
Takes code-map rows of class abs or jmpind with region WL (absolute operand < $2000 under a
system data bank; JMP/JSR/JML through RAM vectors), plus JSR/JMP (abs,X) with an operand
< $2000 (their table is read from the program bank, so it is RAM too). Code reached only by
guessed jump-table entries (source G) is left out and listed separately: it may be data.
Each line: pc and the instruction's original bytes (checked again by the build script).
"""
import re
import sys

rom = open(sys.argv[1], 'rb').read()
rows = [l.rstrip('\n').split('\t') for l in open(sys.argv[2]).readlines()[1:]]
out, guessed = [], []
for r in rows:
    pc, offs, b, text, src, cls, reg = r[0], int(r[1], 16), bytes.fromhex(r[2].replace(' ', '')), r[3], r[7], r[8], r[9]
    take = cls in ('abs', 'jmpind') and reg == 'WL'
    if re.match(r'(JMP|JSR) \(\$[0-9A-F]{4},X\)', text) and int(text[6:10], 16) < 0x2000:
        take = True
    if not take:
        continue
    if src != "G" and (len(b) != 3 or int.from_bytes(b[1:], "little") >= 0x2000):
        raise SystemExit(f'{pc}: unexpected {text} {b.hex()}')
    assert rom[offs:offs + 3] == b, pc
    line = f'{pc} {b.hex(" ").upper()}  {text}'
    lst = guessed if src == 'G' else out
    if line not in lst:     # one instruction decoded with two width pairs: one site
        lst.append(line)
with open(sys.argv[3], 'w') as f:
    f.write('# Super Star Wars SA-1 port, RAM relocation phase C: instructions with an absolute\n'
            '# operand in WRAM $0000-$1FFF (+$6000 -> BW-RAM window). Made by\n'
            '# tools/ssw/trace/lowsites.py from the code map; pc, original bytes, text.\n')
    f.write('\n'.join(out) + '\n')
    f.write('# not patched (code reached only through guessed jump-table entries, may be data):\n')
    f.write('\n'.join('#' + g for g in guessed) + '\n')
print(len(out), 'sites,', len(guessed), 'guessed left out')
