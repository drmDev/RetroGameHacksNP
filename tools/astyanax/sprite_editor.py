"""Pixel editor for the Astyanax hero's animation frames (Assyanax hack).

  python tools/astyanax/sprite_editor.py [original rom] [edits json] [output rom]
  defaults: games/nes/astyanax/Astyanax (U).nes, games/nes/astyanax/hero_edits.json, games/nes/astyanax/Assyanax.nes

Shows one assembled frame (see hero.py for how frames are built) enlarged:
the original on the left, the edited copy on the right, plus actual-size
previews facing right and left.

  left mouse            paint with the selected colour
  right mouse           paint transparent
  middle / Alt+left     pick the colour under the cursor
  0 1 2 3               select transparent / outline / armour / skin
  Ctrl+Z / Ctrl+Y       undo / redo
  Ctrl+S                save edits
  PageUp / PageDown     previous / next frame (a tick in the list = frame has edits)
  + / -                 zoom

Edits are kept per 8x8 CHR tile, so a tile shared by several frames changes
in all of them: shared tiles get an orange border, and the tile list names
every frame that uses each tile. Only pixels inside the frame's sprites can
be painted; the game has no sprite anywhere else.

"Save edits" writes the edits JSON (tile, file offset, original bytes,
new pixels). "Export ROM" saves, then runs the full Assyanax build
(games/nes/astyanax/make_assyanax.py) on the original ROM and writes the output ROM;
for the default output it also rewrites games/nes/astyanax/dist/Assyanax.ips.
"Run in BizHawk" exports, then opens the ROM in BizHawk.
"""
import json
import subprocess
import sys
import tkinter as tk
import zlib
from pathlib import Path
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

sys.path.insert(0, str(Path(__file__).parent))
import hero  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "games" / "nes" / "astyanax"
IPS_PATH = GAME / "dist" / "Assyanax.ips"
BIZHAWK = Path(r"C:\Games\_MISC\BizHawk\EmuHawk.exe")
PIXELS = ".#op"  # edits JSON letters for colours 0-3
HEX = ["#%02x%02x%02x" % c for c in hero.PALETTE]
EMPTY = "#2a2a2a"     # outside every sprite: cannot be painted
GRID = "#1c1c1c"
SHARED = "#ff9900"
CHANGED = "#ff3b3b"


def load_edits(path, orig):
    """{chr tile: 8x8 pixels} from an edits JSON, checked against the original ROM."""
    if not path.exists():
        return {}
    out = {}
    for t in json.loads(path.read_text(encoding="utf-8"))["tiles"]:
        n = int(t["tile"], 16)
        off = hero.tile_offset(n)
        if orig[off:off + 16] != bytes.fromhex(t["original"]):
            raise ValueError(f"{path.name}: tile {t['tile']} does not match the original ROM")
        out[n] = [[PIXELS.index(c) for c in row] for row in t["pixels"]]
    return out


def save_edits(path, orig, tiles, users):
    """Write every tile that differs from the original ROM."""
    rows = []
    for n in sorted(tiles):
        off = hero.tile_offset(n)
        if hero.encode_tile(tiles[n]) == orig[off:off + 16]:
            continue
        rows.append({
            "tile": f"{n:#05x}",
            "bank": f"{n // 64:#04x}",
            "rom_offset": f"{off:#07x}",
            "frames": users.get(n, []),
            "original": orig[off:off + 16].hex(),
            "pixels": ["".join(PIXELS[v] for v in row) for row in tiles[n]],
        })
    doc = {
        "about": "Assyanax hero sprite edits, made with tools/astyanax/sprite_editor.py and "
                 "applied by games/nes/astyanax/make_assyanax.py. tile = 8x8 CHR tile number from the "
                 "start of CHR ROM; rom_offset = its 16 bytes in the .nes file (with header); "
                 "original = those bytes in the original ROM; pixels = new rows, "
                 "'.' transparent, '#' outline, 'o' armour, 'p' skin.",
        "tiles": rows,
    }
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return len(rows)


class Editor(tk.Tk):
    def __init__(self, rom_path, edits_path, out_path):
        super().__init__()
        self.rom_path, self.edits_path, self.out_path = rom_path, edits_path, out_path
        self.orig = rom_path.read_bytes()
        if zlib.crc32(self.orig) != hero.ORIG_CRC32:
            raise SystemExit(f"{rom_path}: not Astyanax (USA) with iNES header (CRC32 {hero.ORIG_CRC32:08X})")
        self.users = hero.tile_users(self.orig)
        self.base = {n: hero.decode_tile(self.orig[hero.tile_offset(n):hero.tile_offset(n) + 16])
                     for n in self.users}
        self.tiles = {n: [row[:] for row in px] for n, px in self.base.items()}
        for n, px in load_edits(edits_path, self.orig).items():
            self.tiles[n] = px
        self.saved = self.snapshot()
        self.undo_stack, self.redo_stack, self.stroke = [], [], None
        self.colour, self.zoom = 2, 10
        self.title("Assyanax hero sprite editor")
        self.build_ui()
        self.select_frame(0)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- model ----------
    def snapshot(self):
        return {n: tuple(map(tuple, px)) for n, px in self.tiles.items()}

    def dirty(self):
        return self.snapshot() != self.saved

    def changed(self, n):
        return self.tiles[n] != self.base[n]

    # ---------- UI ----------
    def build_ui(self):
        top = ttk.Frame(self, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="Frame:").pack(side="left")
        ttk.Button(top, text="< Prev", width=7, command=lambda: self.step_frame(-1)).pack(side="left", padx=(4, 0))
        self.frame_box = ttk.Combobox(top, state="readonly", width=38)
        self.frame_box.pack(side="left", padx=2)
        self.frame_box.bind("<<ComboboxSelected>>", lambda _e: self.select_frame(self.frame_box.current()))
        ttk.Button(top, text="Next >", width=7, command=lambda: self.step_frame(1)).pack(side="left")
        ttk.Button(top, text="Zoom -", command=lambda: self.set_zoom(-2)).pack(side="left", padx=(12, 0))
        ttk.Button(top, text="Zoom +", command=lambda: self.set_zoom(2)).pack(side="left")
        self.show_grid = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Tile borders", variable=self.show_grid,
                        command=self.redraw).pack(side="left", padx=12)

        body = ttk.Frame(self, padding=6)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        views = ttk.Frame(left)
        views.pack(anchor="nw")
        for col, title in enumerate(["Original", "Modified (paint here)"]):
            ttk.Label(views, text=title, font=("Segoe UI", 10, "bold")).grid(row=0, column=col, sticky="w")
        self.c_orig = tk.Canvas(views, bg=EMPTY, highlightthickness=0)
        self.c_mod = tk.Canvas(views, bg=EMPTY, highlightthickness=0, cursor="crosshair")
        self.c_orig.grid(row=1, column=0, padx=(0, 12))
        self.c_mod.grid(row=1, column=1)
        prev = ttk.Frame(left)
        prev.pack(anchor="nw", pady=8)
        self.previews = []
        for col, title in enumerate(["Original", "Modified", "Original, facing left", "Modified, facing left"]):
            ttk.Label(prev, text=title).grid(row=0, column=col, sticky="w", padx=(0, 12))
            lab = tk.Label(prev, bg=HEX[0])
            lab.grid(row=1, column=col, sticky="nw", padx=(0, 12))
            self.previews.append(lab)

        side = ttk.Frame(body, width=470)
        side.pack(side="left", fill="y", padx=(10, 0))
        ttk.Label(side, text="Colour (keys 0-3)", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        pal = ttk.Frame(side)
        pal.pack(anchor="w", pady=(2, 8))
        self.swatches = []
        for i in range(4):
            sw = tk.Label(pal, text=f"{i} {hero.COLOUR_NAMES[i]}", bg=HEX[i], width=11, height=2,
                          fg="white" if i in (0, 1) else "black", relief="raised", bd=3)
            sw.grid(row=0, column=i, padx=2)
            sw.bind("<Button-1>", lambda _e, i=i: self.set_colour(i))
            self.swatches.append(sw)

        ttk.Label(side, text="Under the cursor", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.info = tk.Text(side, height=8, width=60, font=("Consolas", 9), bg="#f4f4f4", relief="flat")
        self.info.pack(anchor="w", pady=(2, 8))

        ttk.Label(side, text="Tiles in this frame  (orange border = shared, * = edited)",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w")
        cols = ("tile", "sprite", "offset", "edited", "also used by")
        self.tree = ttk.Treeview(side, columns=cols, show="headings", height=14)
        for c, w in zip(cols, (60, 70, 80, 50, 200)):
            self.tree.heading(c, text=c)
            self.tree.column(c, width=w, anchor="w")
        self.tree.pack(anchor="w", fill="x")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.redraw())

        btns = ttk.Frame(side)
        btns.pack(anchor="w", pady=8)
        for text, cmd in [("Undo", self.undo), ("Redo", self.redo), ("Revert frame", self.revert_frame),
                          ("Save edits", self.save), ("Export ROM", self.export),
                          ("Run in BizHawk", self.run_bizhawk)]:
            ttk.Button(btns, text=text, command=cmd).pack(side="left", padx=2)
        self.status = ttk.Label(self, relief="sunken", anchor="w", padding=4)
        self.status.pack(fill="x", side="bottom")

        self.c_mod.bind("<Button-1>", lambda e: self.press(e, self.colour))
        self.c_mod.bind("<B1-Motion>", lambda e: self.drag(e, self.colour))
        self.c_mod.bind("<Button-3>", lambda e: self.press(e, 0))
        self.c_mod.bind("<B3-Motion>", lambda e: self.drag(e, 0))
        self.c_mod.bind("<ButtonRelease-1>", self.release)
        self.c_mod.bind("<ButtonRelease-3>", self.release)
        self.c_mod.bind("<Button-2>", self.pick)
        self.c_mod.bind("<Alt-Button-1>", self.pick)
        for c in (self.c_orig, self.c_mod):
            c.bind("<Motion>", self.hover)
        for i in range(4):
            self.bind(str(i), lambda _e, i=i: self.set_colour(i))
        self.bind("<Prior>", lambda _e: self.step_frame(-1))
        self.bind("<Next>", lambda _e: self.step_frame(1))
        self.bind("<Control-z>", lambda _e: self.undo())
        self.bind("<Control-y>", lambda _e: self.redo())
        self.bind("<Control-s>", lambda _e: self.save())
        self.bind("+", lambda _e: self.set_zoom(2))
        self.bind("=", lambda _e: self.set_zoom(2))
        self.bind("-", lambda _e: self.set_zoom(-2))
        self.set_colour(2)

    def set_colour(self, i):
        self.colour = i
        for j, sw in enumerate(self.swatches):
            sw.config(relief="sunken" if j == i else "raised")

    def set_zoom(self, d):
        self.zoom = max(4, min(24, self.zoom + d))
        self.redraw()

    def step_frame(self, d):
        self.select_frame((self.frame_i + d) % len(hero.FRAMES))

    def frame_labels(self):
        """Dropdown labels; a tick marks frames with an edited tile."""
        out = []
        for e, b, name in hero.FRAMES:
            done = any(self.changed(n) for n, *_ in hero.frame_tiles(self.orig, e, b))
            out.append(f"{'✓' if done else '   '} {name}  (entry ${e:02X}, bank ${b:02X})")
        return out

    def select_frame(self, i):
        self.frame_i = i
        self.frame_box.config(values=self.frame_labels())
        self.frame_box.current(i)
        entry, bank, self.frame_name = hero.FRAMES[i]
        self.ftiles = hero.frame_tiles(self.orig, entry, bank)
        self.at = {}  # (x, y) -> (chr tile, column, row)
        for n, _spr, dx, dy in self.ftiles:
            for r in range(8):
                for c in range(8):
                    self.at[(dx + c, dy + r)] = (n, c, r)
        xs = [p[0] for p in self.at]
        ys = [p[1] for p in self.at]
        self.x0, self.y0 = min(xs) - 1, min(ys) - 1
        self.w, self.h = max(xs) - self.x0 + 2, max(ys) - self.y0 + 2
        self.zoom = max(4, min(14, (self.winfo_screenheight() - 420) // self.h))  # fit the screen
        self.fill_tree()
        self.redraw()

    def fill_tree(self):
        self.frame_box.config(values=self.frame_labels())
        self.frame_box.current(self.frame_i)
        self.tree.delete(*self.tree.get_children())
        for n, spr, dx, dy in self.ftiles:
            others = [u for u in self.users[n] if u != self.frame_name]
            half = "top" if n % 2 == 0 else "bottom"
            self.tree.insert("", "end", iid=str(n), values=(
                f"${n:03X}", f"${spr:02X} {half}", f"{hero.tile_offset(n):#07x}",
                "*" if self.changed(n) else "", ", ".join(others)))

    # ---------- drawing ----------
    def pixel(self, p, tiles):
        if p not in self.at:
            return None
        n, c, r = self.at[p]
        return tiles[n][r][c]

    def redraw(self):
        z = self.zoom
        self.items = {}  # (x, y) -> rectangle on the modified canvas
        for canvas, tiles in ((self.c_orig, self.base), (self.c_mod, self.tiles)):
            canvas.delete("all")
            canvas.config(width=self.w * z, height=self.h * z)
            for (x, y) in self.at:
                X, Y = (x - self.x0) * z, (y - self.y0) * z
                rid = canvas.create_rectangle(X, Y, X + z, Y + z, fill=HEX[self.pixel((x, y), tiles)],
                                              outline=GRID)
                if canvas is self.c_mod:
                    self.items[(x, y)] = rid
            if self.show_grid.get():
                self.draw_tile_borders(canvas)
            # feet origin marker
            canvas.create_line(-self.x0 * z - 4, -self.y0 * z, -self.x0 * z + 4, -self.y0 * z, fill="white")
        self.draw_previews()

    def draw_tile_borders(self, canvas):
        z = self.zoom
        sel = set(map(int, self.tree.selection()))
        for n, _spr, dx, dy in self.ftiles:
            X, Y = (dx - self.x0) * z, (dy - self.y0) * z
            shared = len(self.users[n]) > 1
            colour = "#00e5ff" if n in sel else (SHARED if shared else "#555555")
            canvas.create_rectangle(X, Y, X + 8 * z, Y + 8 * z, outline=colour,
                                    width=3 if (n in sel or shared) else 1)
            if canvas is self.c_mod and self.changed(n):
                canvas.create_text(X + 3, Y + 2, text="*", anchor="nw", fill=CHANGED,
                                   font=("Segoe UI", max(8, z), "bold"))

    def frame_image(self, tiles):
        im = Image.new("RGB", (self.w, self.h), hero.PALETTE[0])
        for p in self.at:
            v = self.pixel(p, tiles)
            if v:
                im.putpixel((p[0] - self.x0, p[1] - self.y0), hero.PALETTE[v])
        return im

    def draw_previews(self):
        a, b = self.frame_image(self.base), self.frame_image(self.tiles)
        flip = Image.Transpose.FLIP_LEFT_RIGHT
        self.preview_imgs = []
        for lab, im in zip(self.previews, (a, b, a.transpose(flip), b.transpose(flip))):
            ph = ImageTk.PhotoImage(im.resize((im.width * 3, im.height * 3), Image.NEAREST))
            self.preview_imgs.append(ph)
            lab.config(image=ph)

    # ---------- editing ----------
    def to_pixel(self, e):
        return (e.x // self.zoom + self.x0, e.y // self.zoom + self.y0)

    def press(self, e, v):
        self.stroke = []
        self.paint(self.to_pixel(e), v)

    def drag(self, e, v):
        if self.stroke is not None:
            self.paint(self.to_pixel(e), v)
        self.hover(e)

    def paint(self, p, v):
        if p not in self.at:
            return
        n, c, r = self.at[p]
        old = self.tiles[n][r][c]
        if old == v:
            return
        self.set_px(n, c, r, v)
        self.stroke.append((n, c, r, old, v))

    def set_px(self, n, c, r, v):
        was = self.changed(n)
        self.tiles[n][r][c] = v
        for (x, y), (m, cc, rr) in self.at.items():
            if (m, cc, rr) == (n, c, r):
                self.c_mod.itemconfig(self.items[(x, y)], fill=HEX[v])
        if was != self.changed(n):
            self.fill_tree()
            self.redraw()
        self.update_status()

    def release(self, _e):
        if self.stroke:
            self.undo_stack.append(self.stroke)
            self.redo_stack.clear()
            self.draw_previews()
            shared = {n for n, *_ in self.stroke if len(self.users[n]) > 1}
            if shared:
                names = sorted({u for n in shared for u in self.users[n]} - {self.frame_name})
                self.update_status(f"Edited shared tile(s): this also changes {', '.join(names)}")
        self.stroke = None

    def pick(self, e):
        v = self.pixel(self.to_pixel(e), self.tiles)
        if v is not None:
            self.set_colour(v)

    def undo(self):
        if self.undo_stack:
            s = self.undo_stack.pop()
            for n, c, r, old, _new in reversed(s):
                self.set_px(n, c, r, old)
            self.redo_stack.append(s)
            self.redraw()

    def redo(self):
        if self.redo_stack:
            s = self.redo_stack.pop()
            for n, c, r, _old, new in s:
                self.set_px(n, c, r, new)
            self.undo_stack.append(s)
            self.redraw()

    def revert_frame(self):
        stroke = []
        for n, *_ in self.ftiles:
            for r in range(8):
                for c in range(8):
                    if self.tiles[n][r][c] != self.base[n][r][c]:
                        stroke.append((n, c, r, self.tiles[n][r][c], self.base[n][r][c]))
                        self.tiles[n][r][c] = self.base[n][r][c]
        if stroke:
            self.undo_stack.append(stroke)
            self.redo_stack.clear()
        self.fill_tree()
        self.redraw()
        self.update_status("Reverted this frame's tiles to the original (Undo brings them back)")

    # ---------- info ----------
    def hover(self, e):
        p = self.to_pixel(e)
        self.info.delete("1.0", "end")
        if p not in self.at:
            self.info.insert("end", f"x {p[0]:+d}, y {p[1]:+d} from the feet\nno sprite here: cannot be drawn")
            return
        n, c, r = self.at[p]
        off = hero.tile_offset(n)
        v, v0 = self.tiles[n][r][c], self.base[n][r][c]
        lines = [
            f"x {p[0]:+d}, y {p[1]:+d} from the feet",
            f"colour {v} {hero.COLOUR_NAMES[v]}" + ("" if v == v0 else f"  (original {v0} {hero.COLOUR_NAMES[v0]})"),
            f"CHR tile ${n:03X} (bank ${n // 64:02X}, sprite tile ${(n % 64) | 1:02X} "
            f"{'top' if n % 2 == 0 else 'bottom'}), pixel ({c},{r})",
            f"tile bytes at file {off:#07x}-{off + 15:#07x}",
            f"this row: low plane {off + r:#07x}, high plane {off + 8 + r:#07x}, bit {7 - c}",
            f"used by: {', '.join(self.users[n])}",
        ]
        self.info.insert("end", "\n".join(lines))

    def update_status(self, msg=None):
        edited = sum(1 for n in self.tiles if self.changed(n))
        text = f"{edited} tile(s) edited in total" + ("  |  unsaved changes" if self.dirty() else "")
        self.status.config(text=f"{msg}  |  {text}" if msg else text)

    # ---------- files ----------
    def save(self):
        n = save_edits(self.edits_path, self.orig, self.tiles, self.users)
        self.saved = self.snapshot()
        self.update_status(f"Saved {n} edited tile(s) to {self.edits_path}")
        return True

    def export(self):
        self.save()
        sys.path.insert(0, str(GAME))
        import make_assyanax
        rom = bytearray(self.orig)
        try:
            summary = make_assyanax.build(rom, self.edits_path)
        except (ValueError, SystemExit) as e:
            messagebox.showerror("Export failed", str(e))
            return False
        self.out_path.write_bytes(rom)
        msg = f"{summary} -> {self.out_path.name}"
        if self.out_path == GAME / "Assyanax.nes":  # the real build: refresh the release patch too
            sys.path.insert(0, str(ROOT / "tools" / "common"))
            import ips
            patch = ips.make(self.orig, bytes(rom))
            if ips.apply(self.orig, patch) != bytes(rom):
                messagebox.showerror("Export failed", "the new .ips does not rebuild the ROM")
                return False
            IPS_PATH.write_bytes(patch)
            msg += f" and dist/{IPS_PATH.name}"
        self.update_status(msg)
        return True

    def run_bizhawk(self):
        if not self.export():
            return
        if not BIZHAWK.exists():
            messagebox.showerror("BizHawk not found", str(BIZHAWK))
            return
        subprocess.Popen([str(BIZHAWK), str(self.out_path)], cwd=BIZHAWK.parent)

    def on_close(self):
        if self.dirty():
            ans = messagebox.askyesnocancel("Unsaved edits", "Save the edits before closing?")
            if ans is None:
                return
            if ans:
                self.save()
        self.destroy()


def main():
    try:  # crisp pixels on scaled Windows displays
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        pass
    a = sys.argv[1:]
    rom = Path(a[0]) if len(a) > 0 else GAME / "Astyanax (U).nes"
    edits = Path(a[1]) if len(a) > 1 else GAME / "hero_edits.json"
    out = Path(a[2]) if len(a) > 2 else GAME / "Assyanax.nes"
    Editor(rom, edits, out).mainloop()


if __name__ == "__main__":
    main()
