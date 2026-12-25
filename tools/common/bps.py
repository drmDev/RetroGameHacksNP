"""Create or apply BPS patches.

  python tools/common/bps.py make  <original> <modified> <out.bps>
  python tools/common/bps.py apply <original> <patch.bps> <out>

Use BPS instead of IPS when a hack moves data in the file (e.g. a NES ROM whose PRG
grew, which shifts all of CHR): BPS copies moved blocks from the player's ROM, while
an IPS patch would have to contain them. BPS also refuses the wrong ROM (CRC32).

BPS format: b"BPS1", source size, target size, metadata size (variable-length
numbers), metadata, then actions, each a number (length - 1) << 2 | kind:
  0 SourceRead  copy from the original at the same offset as the output
  1 TargetRead  literal bytes, stored in the patch
  2 SourceCopy  copy from the original, at a signed offset from the last SourceCopy's end
  3 TargetCopy  the same from the output written so far (may overlap: runs)
and last the CRC32 of the source, the target and the patch itself (little-endian).

Growing a NES ROM's PRG breaks bank numbers that relied on mirroring (often the sound driver's, and muted runs
don't show it): log every bank write of the original first (tools/tmnt3/banks.lua) and compare the sound chip
writes of both ROMs (tools/tmnt3/perf/sound.py).
"""
import sys
import zlib

BLOCK = 8       # the original is indexed in blocks of this size
MIN_COPY = 8    # shorter copies than this cost about as much as literal bytes
MIN_READ = 4    # SourceRead has no offset, so it pays off sooner


def number(n):
    out = bytearray()
    while True:
        x, n = n & 0x7F, n >> 7
        if n == 0:
            out.append(x | 0x80)
            return bytes(out)
        out.append(x)
        n -= 1


def signed(n):
    return number(abs(n) << 1 | (n < 0))


def common(a, i, b, j):
    """Length of the common run of a[i:] and b[j:]."""
    n, end, step = 0, min(len(a) - i, len(b) - j), 16
    while n < end:
        k = min(step, end - n)
        if a[i + n:i + n + k] == b[j + n:j + n + k]:
            n += k
            step *= 2
        elif k == 1:
            break
        else:
            step = k // 2
    return n


def make(orig, mod):
    index = {}
    for i in range(0, len(orig) - BLOCK + 1, BLOCK):
        index.setdefault(orig[i:i + BLOCK], i)
    out = bytearray(b"BPS1" + number(len(orig)) + number(len(mod)) + number(0))
    pos = lit = 0         # output position; start of the pending literal bytes
    src_end = dst_end = 0  # where the last SourceCopy / TargetCopy stopped
    shift = 0             # original - output offset of the last SourceCopy
    seen = {}             # output blocks written so far
    indexed = 0

    def flush():
        if pos > lit:
            out.extend(number((pos - lit - 1) << 2 | 1) + mod[lit:pos])

    while pos < len(mod):
        while indexed + BLOCK <= pos:
            seen[mod[indexed:indexed + BLOCK]] = indexed
            indexed += BLOCK
        best, kind, at = 0, 1, 0
        if pos < len(orig):
            n = common(orig, pos, mod, pos)
            if n >= MIN_READ:
                best, kind = n, 0
        key = mod[pos:pos + BLOCK]
        for k, i in ((2, pos + shift), (2, index.get(key, -1)),
                     (3, pos - 1), (3, seen.get(key, -1))):
            if i < 0:
                continue
            n = common(orig if k == 2 else mod, i, mod, pos)
            if n >= MIN_COPY and n > best + (4 if kind == 0 else 0):
                best, kind, at = n, k, i
        if kind == 1:
            pos += 1
            continue
        if kind == 2:  # the index is sparse: the match may have begun in the literal
            while pos > lit and at > 0 and orig[at - 1] == mod[pos - 1]:
                pos, at, best = pos - 1, at - 1, best + 1
        flush()
        out += number((best - 1) << 2 | kind)
        if kind == 2:
            out += signed(at - src_end)
            src_end, shift = at + best, at - pos
        elif kind == 3:
            out += signed(at - dst_end)
            dst_end = at + best
        pos += best
        lit = pos
    flush()
    for data in (orig, mod):
        out += zlib.crc32(data).to_bytes(4, "little")
    out += zlib.crc32(out).to_bytes(4, "little")
    return bytes(out)


def parse(patch):
    """Yield (source size, target size), then (kind, length, offset or bytes)."""
    if patch[:4] != b"BPS1" or len(patch) < 19:
        raise ValueError("Not a BPS file.")
    if zlib.crc32(patch[:-4]) != int.from_bytes(patch[-4:], "little"):
        raise ValueError("The BPS file is corrupt (its own CRC32 does not match).")
    p, end = 4, len(patch) - 12

    def num():
        nonlocal p
        n, scale = 0, 1
        while True:
            x = patch[p]
            p += 1
            n += (x & 0x7F) * scale
            if x & 0x80:
                return n
            scale <<= 7
            n += scale

    sizes = num(), num()
    meta = num()  # reading the number moves p
    p += meta
    yield sizes
    while p < end:
        a = num()
        kind, n, arg = a & 3, (a >> 2) + 1, None
        if kind == 1:
            arg = patch[p:p + n]
            p += n
        elif kind > 1:
            d = num()
            arg = -(d >> 1) if d & 1 else d >> 1
        yield kind, n, arg


def apply(orig, patch):
    actions = parse(patch)
    src_size, dst_size = next(actions)
    want = int.from_bytes(patch[-12:-8], "little")
    if len(orig) != src_size or zlib.crc32(orig) != want:
        raise ValueError(f"Wrong original: the patch needs {src_size} bytes, CRC32 {want:08X}.")
    out, src, dst = bytearray(), 0, 0
    for kind, n, arg in actions:
        if kind == 0:
            out += orig[len(out):len(out) + n]
        elif kind == 1:
            out += arg
        elif kind == 2:
            src += arg
            out += orig[src:src + n]
            src += n
        else:
            dst += arg
            for _ in range(n):  # byte by byte: the copy may overlap what it writes
                out.append(out[dst])
                dst += 1
    if len(out) != dst_size or zlib.crc32(out) != int.from_bytes(patch[-8:-4], "little"):
        raise ValueError("The patched file's CRC32 does not match.")
    return bytes(out)


def literal_bytes(patch):
    """How many bytes of the output are stored in the patch itself."""
    actions = parse(patch)
    next(actions)
    return sum(n for kind, n, _ in actions if kind == 1)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    cmd, a, b, out = sys.argv[1:5]
    da, db = open(a, "rb").read(), open(b, "rb").read()
    if cmd == "make":
        bps = make(da, db)
        if apply(da, bps) != db:
            sys.exit("Self-check failed: patch does not reproduce the modified file.")
        open(out, "wb").write(bps)
        print(f"Wrote {out} ({len(bps)} bytes, {literal_bytes(bps)} stored as is, the rest copied from the original), "
              f"verified against {b}")
    elif cmd == "apply":
        open(out, "wb").write(apply(da, db))
        print(f"Wrote {out}")
    else:
        sys.exit(__doc__)
