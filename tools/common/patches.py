"""The patch files in a hack's dist/ folder, .ips or .bps (used by release.py, screenshots.py)."""
import bps
import ips

FORMATS = {".ips": ips, ".bps": bps}


def find(folder):
    """The patches directly in folder."""
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in FORMATS)


def apply(orig, path):
    """The original ROM's bytes with the patch file applied (ValueError if it can't be)."""
    return FORMATS[path.suffix.lower()].apply(orig, path.read_bytes())
