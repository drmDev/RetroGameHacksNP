"""Write the SITES file for ptrs.lua from codemap.tsv: every indirect-addressing instruction,
block move and RAM-vector jump.  usage: python ptrsites.py codemap.tsv sites.txt"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'common'))
from d65 import T  # noqa: E402
MODES = {'idp', 'idy', 'idx', 'idl', 'idly', 'sry', 'ind', 'ial', 'bm'}
seen = set()
with open(sys.argv[2], 'w') as o:
    for line in open(sys.argv[1]).readlines()[1:]:
        p = line.split('\t')
        b = bytes.fromhex(p[2].replace(' ', ''))
        name, mode = T[b[0]]
        if mode in MODES and (p[0], mode) not in seen:
            seen.add((p[0], mode))
            o.write(f'{p[0]} {mode} {int.from_bytes(b[1:], "little"):X}\n')
print(len(seen), 'sites')
