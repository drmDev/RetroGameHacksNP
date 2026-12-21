"""Create or apply IPS patches.

  python tools/common/ips.py make  <original> <modified> <out.ips>
  python tools/common/ips.py apply <original> <patch.ips> <out>

IPS format: b"PATCH", then records of 3-byte big-endian offset + 2-byte size + data
(size 0 = RLE record: 2-byte run length + 1 fill byte), then b"EOF".
Limits: offsets < 16 MiB, and a record may not start at 0x454F46 ("EOF").
"""
import sys

EOF_OFFSET = 0x454F46
MAX_REC = 0xFFFF
MERGE_GAP = 6  # unchanged bytes cheaper to include than to start a new 5-byte record header
RLE_MIN = 16  # a run this long is cheaper as an RLE record (8 bytes)


def make(orig, mod):
    if len(mod) < len(orig):
        raise ValueError("Modified file is shorter than the original; IPS cannot truncate.")
    if len(mod) > 0x1000000:
        raise ValueError("IPS cannot address past 16 MiB.")
    padded = orig + bytes(len(mod) - len(orig))
    # Changed spans, merged across short unchanged gaps.
    spans, i, n = [], 0, len(mod)
    while i < n:
        if padded[i] == mod[i] and i < len(orig):
            i += 1
            continue
        start = end = i
        while end < n:
            if padded[end] != mod[end] or end >= len(orig):
                end += 1
                continue
            gap = end
            while gap < n and gap - end < MERGE_GAP and padded[gap] == mod[gap] and gap < len(orig):
                gap += 1
            if gap < n and gap - end < MERGE_GAP:
                end = gap
            else:
                break
        spans.append([start, end])
        i = end
    out = bytearray(b"PATCH")
    for start, end in spans:
        if start == EOF_OFFSET:  # would read as the end marker: begin one byte earlier
            start -= 1
        pos = start
        while pos < end:
            if pos == EOF_OFFSET:
                pos -= 1
            run = 1  # long runs of one byte (e.g. a grown, zero-filled CHR) become RLE records
            while pos + run < end and run < MAX_REC and mod[pos + run] == mod[pos]:
                run += 1
            if run >= RLE_MIN:
                out += pos.to_bytes(3, "big") + b"\0\0" + run.to_bytes(2, "big") + mod[pos:pos + 1]
                pos += run
                continue
            size = 1  # literal up to the next long run
            while pos + size < end and size < MAX_REC:
                r = pos + size
                k = 1
                while k < RLE_MIN and r + k < end and mod[r + k] == mod[r]:
                    k += 1
                if k >= RLE_MIN:
                    break
                size += 1
            if pos < EOF_OFFSET < pos + size:  # a record may not start at the end marker
                size = EOF_OFFSET - pos
            out += pos.to_bytes(3, "big") + size.to_bytes(2, "big") + mod[pos:pos + size]
            pos += size
    out += b"EOF"
    return bytes(out)


def apply(orig, patch):
    if patch[:5] != b"PATCH":
        raise ValueError("Not an IPS file.")
    rom, p = bytearray(orig), 5
    while patch[p:p + 3] != b"EOF":
        off = int.from_bytes(patch[p:p + 3], "big")
        size = int.from_bytes(patch[p + 3:p + 5], "big")
        p += 5
        if size:
            data = patch[p:p + size]
            p += size
        else:
            size = int.from_bytes(patch[p:p + 2], "big")
            data = patch[p + 2:p + 3] * size
            p += 3
        if off + size > len(rom):
            rom += bytes(off + size - len(rom))
        rom[off:off + size] = data
    return bytes(rom)


if __name__ == "__main__":
    cmd, a, b, out = sys.argv[1:5]
    da, db = open(a, "rb").read(), open(b, "rb").read()
    if cmd == "make":
        ips = make(da, db)
        if apply(da, ips) != db:
            sys.exit("Self-check failed: patch does not reproduce the modified file.")
        open(out, "wb").write(ips)
        print(f"Wrote {out} ({len(ips)} bytes), verified against {b}")
    elif cmd == "apply":
        open(out, "wb").write(apply(da, db))
        print(f"Wrote {out}")
    else:
        sys.exit(__doc__)
