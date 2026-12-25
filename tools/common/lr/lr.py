"""Windowless emulator runs: a minimal libretro frontend (ctypes) for RetroArch's cores.

No window opens, so nothing takes the focus (BizHawk runs do). Use it for input / RAM /
screenshot checks; BizHawk is still needed for execution hooks (Lua onmemoryexecute).

    from lr import Core
    c = Core('snes')                          # bsnes core (no RAM access); 's9x' snes9x; 'nes' mesen;
                                              # also fceumm, nestopia, quicknes, fixnes (no RAM)
    c.load(rom_path)
    c.run(60, pad='Start')                    # frames, buttons held ('Start+Down')
    c.ram('wram') / c.ram('save')             # bytes (live view), WRAM / cartridge RAM (snes9x;
                                              # the bsnes core gives None)
    c.shot('x.png')                           # last frame
    c.save_state() -> bytes / c.load_state(b)

CLI (command file like tools/common/bizhawk/run.sh: wait N | press BTN[+BTN] N | shot name |
dump name addr len [wram|save] | save f | load f):
    python lr.py <rom> <cmds.txt> <workdir>   -> workdir/run.log, workdir/shots/
"""
import ctypes as C
import os
import struct
import sys

CORES = {'snes': r'C:\Games\_MISC\RetroArch\cores\bsnes_libretro.dll',
         's9x': r'C:\Games\_MISC\RetroArch\cores\snes9x_libretro.dll',
         'nes': r'C:\Games\_MISC\RetroArch\cores\mesen_libretro.dll',
         'fceumm': r'C:\Games\_MISC\RetroArch\cores\fceumm_libretro.dll',
         'nestopia': r'C:\Games\_MISC\RetroArch\cores\nestopia_libretro.dll',
         'quicknes': r'C:\Games\_MISC\RetroArch\cores\quicknes_libretro.dll',
         'fixnes': r'C:\Games\_MISC\RetroArch\cores\fixnes_libretro.dll'}
# RETRO_DEVICE_ID_JOYPAD_*
BTN = {'B': 0, 'Y': 1, 'Select': 2, 'Start': 3, 'Up': 4, 'Down': 5, 'Left': 6, 'Right': 7,
       'A': 8, 'X': 9, 'L': 10, 'R': 11}
MEM = {'save': 0, 'rtc': 1, 'wram': 2, 'vram': 3}

ENV_CB = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO_CB = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
AUDIO_CB = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
AUDIOB_CB = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
POLL_CB = C.CFUNCTYPE(None)
STATE_CB = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)


class GameInfo(C.Structure):
    _fields_ = [('path', C.c_char_p), ('data', C.c_void_p), ('size', C.c_size_t), ('meta', C.c_char_p)]


class MemDesc(C.Structure):
    _fields_ = [('flags', C.c_uint64), ('ptr', C.c_void_p), ('offset', C.c_size_t), ('start', C.c_size_t),
                ('select', C.c_size_t), ('disconnect', C.c_size_t), ('len', C.c_size_t), ('addrspace', C.c_char_p)]


class MemMap(C.Structure):
    _fields_ = [('descriptors', C.POINTER(MemDesc)), ('num', C.c_uint)]


class Core:
    def __init__(self, system='snes'):
        self.dll = C.CDLL(CORES[system])
        self.pixfmt = 0          # 0 = 0RGB1555, 1 = XRGB8888, 2 = RGB565
        self.frame = None
        self.maps = []
        self.buttons = 0
        self.audio = None        # set to a bytearray to collect the sound (16-bit stereo, av_info()[1] Hz)
        self.sysdir = C.c_char_p(os.path.dirname(CORES[system]).encode())
        self._cbs = [ENV_CB(self._env), VIDEO_CB(self._video), AUDIO_CB(self._audio1),
                     AUDIOB_CB(self._audion), POLL_CB(lambda: None), STATE_CB(self._state)]
        d = self.dll
        d.retro_set_environment(self._cbs[0])
        d.retro_init()           # before the other callbacks: the Mesen core crashes otherwise
        d.retro_set_video_refresh(self._cbs[1])
        d.retro_set_audio_sample(self._cbs[2])
        d.retro_set_audio_sample_batch(self._cbs[3])
        d.retro_set_input_poll(self._cbs[4])
        d.retro_set_input_state(self._cbs[5])
        d.retro_get_memory_data.restype = C.c_void_p
        d.retro_get_memory_size.restype = C.c_size_t
        d.retro_serialize_size.restype = C.c_size_t
        d.retro_load_game.restype = C.c_bool
        d.retro_serialize.restype = C.c_bool
        d.retro_unserialize.restype = C.c_bool

    # ---- callbacks
    def _env(self, cmd, data):
        cmd &= 0xFFFF
        if cmd == 10:            # SET_PIXEL_FORMAT
            self.pixfmt = C.cast(data, C.POINTER(C.c_int))[0]
            return True
        if cmd in (9, 31):       # GET_SYSTEM_DIRECTORY, GET_SAVE_DIRECTORY
            C.cast(data, C.POINTER(C.c_char_p))[0] = self.sysdir.value
            return True
        if cmd == 36:            # SET_MEMORY_MAPS
            mm = C.cast(data, C.POINTER(MemMap))[0]
            self.maps = [(mm.descriptors[i].start, mm.descriptors[i].len, mm.descriptors[i].ptr,
                          mm.descriptors[i].offset, mm.descriptors[i].select, mm.descriptors[i].addrspace)
                         for i in range(mm.num)]
            return True
        if cmd == 3:             # GET_CAN_DUPE
            C.cast(data, C.POINTER(C.c_bool))[0] = True
            return True
        return False

    def _video(self, data, w, h, pitch):
        if data:
            self.frame = (C.string_at(data, pitch * h), w, h, pitch)

    def _audio1(self, left, right):
        if self.audio is not None:
            self.audio += bytes(C.c_int16(left)) + bytes(C.c_int16(right))

    def _audion(self, data, n):
        if self.audio is not None:
            self.audio += C.string_at(data, n * 4)
        return n

    def _state(self, port, device, index, id_):
        return 1 if port == 0 and device == 1 and self.buttons >> id_ & 1 else 0

    # ---- use
    def load(self, path):
        self.rom = open(path, 'rb').read()
        self._buf = C.create_string_buffer(self.rom, len(self.rom))
        gi = GameInfo(os.path.abspath(path).encode(), C.cast(self._buf, C.c_void_p), len(self.rom), None)
        if not self.dll.retro_load_game(C.byref(gi)):
            raise SystemExit(f'core refused {path}')

    def run(self, frames=1, pad=''):
        self.buttons = 0
        for b in filter(None, pad.split('+')):
            self.buttons |= 1 << BTN[b]
        for _ in range(frames):
            self.dll.retro_run()
        self.buttons = 0

    def av_info(self):
        """(frames per second, sound samples per second), after load()."""
        b = C.create_string_buffer(40)       # 5 x u32/float geometry, pad, 2 x double
        self.dll.retro_get_system_av_info(b)
        return struct.unpack_from('dd', b, 24)

    def ram(self, kind='wram'):
        n = self.dll.retro_get_memory_size(MEM[kind])
        p = self.dll.retro_get_memory_data(MEM[kind])
        return (C.c_ubyte * n).from_address(p) if p and n else None

    def save_state(self):
        n = self.dll.retro_serialize_size()
        b = C.create_string_buffer(n)
        assert self.dll.retro_serialize(b, n)
        return b.raw

    def load_state(self, raw):
        assert self.dll.retro_unserialize(C.create_string_buffer(raw, len(raw)), len(raw))

    def shot(self, path):
        from PIL import Image
        data, w, h, pitch = self.frame
        if self.pixfmt == 1:
            im = Image.frombuffer('RGBX', (w, h), data, 'raw', 'BGRX', pitch, 1).convert('RGB')
        elif self.pixfmt == 2:
            im = Image.frombuffer('RGB', (w, h), data, 'raw', 'BGR;16', pitch, 1)
        else:
            im = Image.frombuffer('RGB', (w, h), data, 'raw', 'BGR;15', pitch, 1)
        im.save(path)


def main():
    rom, cmds, w = sys.argv[1:4]
    os.makedirs(os.path.join(w, 'shots'), exist_ok=True)
    c = Core('nes' if rom.lower().endswith('.nes') else 'snes')
    c.load(rom)
    log = open(os.path.join(w, 'run.log'), 'w')
    for line in open(cmds):
        p = line.split()
        if not p or p[0].startswith('#'):
            continue
        if p[0] == 'wait':
            c.run(int(p[1]))
        elif p[0] == 'press':
            c.run(int(p[2]), p[1])
        elif p[0] == 'shot':
            c.shot(os.path.join(w, 'shots', p[1] + '.png'))
        elif p[0] == 'dump':
            m = c.ram(p[4] if len(p) > 4 else 'wram')
            a, n = int(p[2], 16), int(p[3], 16)
            log.write(p[1] + ' ' + bytes(m[a:a + n]).hex(' ') + '\n')
        elif p[0] == 'save':
            open(os.path.join(w, p[1]), 'wb').write(c.save_state())
        elif p[0] == 'load':
            c.load_state(open(os.path.join(w, p[1]), 'rb').read())
        else:
            log.write('unknown command: ' + line)
    log.close()


if __name__ == '__main__':
    main()
