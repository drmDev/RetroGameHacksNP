"""Build 'Cabal - Enhanced' (Better Aiming + AI Partner + Stage Select) and everything in dist/.

Usage: python make_cabal_enhanced.py "<Cabal (USA).nes>"

Writes next to the original: Cabal (Enhanced).nes and one ROM per optional hack, and to dist/:
Cabal - Enhanced.ips and optional/Cabal - <hack>.ips. The three optional patches change different
bytes (or the same bytes to the same values: the size in the header and the bank-switch page of the
added banks), so they work alone or together; every combination in every order is checked here.
"""
import itertools
import os
import sys

import make_cabal_aim
import make_cabal_partner
import make_cabal_stageselect
from cabal_rom import ips, load, save, sparse_ips

HACKS = {'Better Aiming': make_cabal_aim, 'AI Partner': make_cabal_partner, 'Stage Select': make_cabal_stageselect}


def main():
    src = sys.argv[1]
    folder = os.path.dirname(src) or '.'
    dist = os.path.join(folder, 'dist')
    os.makedirs(os.path.join(dist, 'optional'), exist_ok=True)
    original = bytes(load(src))

    def build(names):
        rom = bytearray(original)
        for name in names:
            HACKS[name].patch(rom)
        return bytes(rom)

    patches = {}
    for name in HACKS:
        rom = build([name])
        save(os.path.join(folder, f'Cabal ({name}).nes'), rom)
        patches[name] = sparse_ips(original, rom)
        open(os.path.join(dist, 'optional', f'Cabal - {name}.ips'), 'wb').write(patches[name])
    enhanced = build(HACKS)
    save(os.path.join(folder, 'Cabal (Enhanced).nes'), enhanced)
    open(os.path.join(dist, 'Cabal - Enhanced.ips'), 'wb').write(sparse_ips(original, enhanced))

    checked = 0
    for n in (1, 2, 3):
        for order in itertools.permutations(HACKS, n):
            rom = original
            for name in order:
                rom = ips.apply(rom, patches[name])
            if rom != build([name for name in HACKS if name in order]):
                sys.exit(f'patches applied as {" -> ".join(order)} give a different ROM')
            for name in order:  # applying one twice changes nothing
                assert ips.apply(rom, patches[name]) == rom
            checked += 1
    print(f'{checked} patch orders checked')


if __name__ == '__main__':
    main()
