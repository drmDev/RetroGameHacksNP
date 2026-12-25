//! NES core for performance work: 6502 (per-cycle bus), dot-based PPU, DMC cycle stealing, two pads; cartridges: NROM (0), MMC1 (1), UxROM (2),
//! CNROM (3), MMC3 with A12-clocked IRQ (4), AxROM (7), GxROM (66). No sound output, but every write to the sound chip can be logged. The
//! timing copies NesHawk (BizHawk 2.9.1) step by step, so that BizHawk recordings replay (the RAM hashes in the recordings are the test: `verify`).
//! A dot is what NesHawk calls runppu(): `dot_pre` is everything before the CPU's turn in it, `dot_post` everything after.
use std::sync::Arc;

pub struct Rom {
    pub prg: Vec<u8>,
    pub chr: Vec<u8>, // empty: the cartridge has RAM for the tiles
    pub mapper: u8,
    pub vertical: bool, // how the two screens are mirrored, unless the mapper sets it
}

impl Rom {
    pub fn load(path: &str) -> Rom {
        let d = std::fs::read(path).unwrap_or_else(|e| panic!("{}: {}", path, e));
        assert!(d.starts_with(b"NES\x1A"), "{}: no iNES header", path);
        let mapper = d[6] >> 4 | d[7] & 0xF0;
        assert!([0, 1, 2, 3, 4, 7, 66].contains(&mapper), "{}: mapper {} is not in nes.rs yet (map, map_write)", path, mapper);
        let (p, c) = (d[4] as usize * 0x4000, d[5] as usize * 0x2000);
        let o = if d[6] & 4 != 0 { 16 + 512 } else { 16 };
        Rom { prg: d[o..o + p].to_vec(), chr: d[o + p..o + p + c].to_vec(), mapper, vertical: d[6] & 1 != 0 }
    }
}

const DMC_RATE: [u16; 16] = [428, 380, 340, 320, 286, 254, 226, 214, 190, 160, 142, 128, 106, 84, 72, 54];

#[derive(Clone)]
pub struct Nes {
    pub rom: Arc<Rom>,
    // cpu
    pub a: u8,
    pub x: u8,
    pub y: u8,
    pub s: u8,
    pub pc: u16,
    pub rn: u8, // bit 7 = N
    pub rz: u8, // 0 = Z set
    pub fc: u8,
    pub fv: u8,
    pub fi: u8,
    pub fi_now: u8, // the I flag as the interrupt check sees it (CLI, SEI and PLP work one instruction later)
    pub fd: u8,
    pub cyc: u64,
    pub branch_hack: bool, // after a taken branch in the same page interrupts wait one instruction
    pub no_poll: bool,     // the first instruction of an interrupt handler is not interrupted
    pub need_nmi: bool,
    pub nmi_pend: u8, // NMI switched on inside vblank: the CPU sees it two cycles later
    pub nmi_dest: bool,
    pub illegal: u32, // undocumented instructions that nobody uses on purpose
    pub brk: u32,
    pub ram: [u8; 0x800],
    pub ram_at: [u8; 0x800], // RAM at the exact end of the last frame, if `snap`
    pub snap: bool,
    pub wram: [u8; 0x2000],
    pub wram_used: bool,
    // time stands still: a savestate inside an instruction (skip_cycles, lead) or freeze = only the CPU runs
    pub special: bool,
    pub freeze: bool,
    pub skip_cycles: u32,
    pub lead: u8,
    // mapper
    pub cmd: u8,       // MMC3: $8000; MMC1: writes to the shift register so far, and its bits in regs[7]; others: not used
    pub regs: [u8; 8], // MMC3: R0-R7; MMC1: regs[0-3] = $8000, $A000, $C000, $E000; others: regs[0] = the last value written
    pub mirror: u8,    // 0 vertical, 1 horizontal, 2 and 3 one screen
    pub cram: Vec<u8>, // RAM for the tiles, if the cartridge has it
    mmc1_at: u64,      // MMC1 ignores the second one of two writes in a row
    pub prg_map: [usize; 4],
    pub chr_map: [usize; 8],
    pub irq_latch: u8,
    pub irq_cnt: u8,
    pub irq_reload: bool,
    pub irq_en: bool,
    pub irq: bool,
    pub a12: bool,
    pub sep: u8,
    pub irqcd: u8,
    pub just: u8, // $C001 written: 2 this dot, 1 the next
    // ppu
    pub ctrl: u8,
    pub mask: u8,
    pub on: u8, // $2001 as the picture unit sees it, two dots later
    pub inst2001: u8,
    pub status: u8,
    pub vbl_pend: bool,
    pub oam_addr: u8,
    pub v: u16,
    pub t: u16,
    pub fx: u8,
    pub w: bool,
    pub vbuf: u8,
    pub open: u8,
    pub scan: u16, // 0-239 picture, 241 vblank, 261 pre-render
    pub dot: u16,
    pub idle: bool, // short pre-render line in this frame
    pub even_odd: bool,
    pub inst2006: u8,
    pub frame: u64,
    left: u32, // CPU cycles that may pass before anything else needs a look; `span` = what it was: cyc, due and dmc_timer lag behind
    span: u32,
    due: u32, // dots that have passed but are not worked off yet
    ev: u32,  // when this many are due the CPU could notice something (0: work off every dot, for pictures)
    pub ciram: [u8; 0x800],
    pub pal: [u8; 32],
    pub oam: [u8; 256],
    pub oam_page: u8, // where the sprite list was last sent from
    ntb: u8,
    atb: u8,
    lob: u8,
    hib: u8,
    paddr: u16,
    shlo: u16,
    shhi: u16,
    atlo: u16,
    athi: u16,
    spr: [u8; 256],
    spr_any: bool,
    pub sline: [[u8; 6]; 8], // y-row, tile, attr, x, lo, hi
    pub scount: usize,
    junk: bool,
    pub render: bool,
    look: bool, // no picture is wanted, but sprite 0 is in this line and may hit the background
    pub fb: Vec<u16>, // colour, $2001's emphasis and grey bits above it
    // bus
    pub rdy: bool,
    pub rdy_freeze: bool,
    pub busy: bool, // something is left to do at the end of the cycle
    pub oam_on: bool,
    pub oam_dead: u8,
    pub oam_i: u16,
    pub oam_a: u16,
    pub oam_b: u8,
    pub realign: bool,
    pub reread: bool,
    pub rr: [u8; 6], // reads repeated because of a sample fetch: $2002, $2007, $4016, $4017, other pad at $4016, at $4017
    // dmc
    pub dmc_rate: u16,
    pub dmc_timer: u16,
    pub dmc_loop: bool,
    pub dmc_ua: u16,
    pub dmc_ul: u16,
    pub dmc_addr: u16,
    pub dmc_len: u16,
    pub dmc_buf: u8,
    pub dmc_full: bool,
    pub dmc_bits: u8,
    pub dmc_silent: bool,
    pub dmc_stolen: u64,
    pub dmc_cd: i8,
    pub dmc_chk: i8,
    pub dmc_exec: bool,
    pub dmc_delay: u8,
    pub dmc_cfw: bool,
    pub dmc_g1: bool,
    pub dmc_g2: bool,
    pub dmc_g2_end: bool,
    pub dmc_off: bool,
    pub dmc_recd: u8,
    apu_pend: u16,
    apu_val: u8,
    // pads
    pub pads: [u8; 2], // A B Select Start Up Down Left Right = bit 0..7
    pub strobe: bool,
    pub padi: [u8; 2],
    // logs
    pub log_apu: bool,
    pub apu: Vec<(u16, u8)>,
    pub log_ppu: bool,
    pub ppuw: Vec<(u16, u8)>,
    pub log_w: bool,
    pub wlog: Vec<(u16, u16)>, // (pc, address) of RAM writes
    pub ipc: u16,              // address of the current instruction
    pub min_s: u8,             // the lowest stack pointer after a push
    pub took: u8,              // the last step was an interrupt's: 1 NMI, 2 IRQ (whoever looks at it sets it back)
    pub done: u64,             // frame.rs: when the CPU began to wait
}

impl Nes {
    pub fn new(rom: Arc<Rom>) -> Nes {
        let (rom_mapper, vertical, cram) = (rom.mapper, rom.vertical, if rom.chr.is_empty() { vec![0; 0x2000] } else { vec![] });
        let mut n = Nes {
            rom,
            a: 0,
            x: 0,
            y: 0,
            s: 0xFD,
            pc: 0,
            rn: 0,
            rz: 1,
            fc: 0,
            fv: 0,
            fi: 1,
            fi_now: 1,
            fd: 0,
            cyc: 0,
            branch_hack: false,
            no_poll: false,
            need_nmi: false,
            nmi_pend: 0,
            nmi_dest: false,
            illegal: 0,
            brk: 0,
            ram: [0; 0x800],
            ram_at: [0; 0x800],
            snap: false,
            wram: [0; 0x2000],
            wram_used: false,
            special: false,
            freeze: false,
            skip_cycles: 0,
            lead: 0,
            cmd: 0,
            regs: if rom_mapper == 4 { [0, 2, 4, 5, 6, 7, 0, 1] } else { [0; 8] },
            mirror: !vertical as u8,
            cram,
            mmc1_at: 0,
            prg_map: [0; 4],
            chr_map: [0; 8],
            irq_latch: 0,
            irq_cnt: 0,
            irq_reload: false,
            irq_en: false,
            irq: false,
            a12: false,
            sep: 0,
            irqcd: 0,
            just: 0,
            ctrl: 0,
            mask: 0,
            on: 0,
            inst2001: 0,
            status: 0,
            vbl_pend: false,
            oam_addr: 0,
            v: 0,
            t: 0,
            fx: 0,
            w: false,
            vbuf: 0,
            open: 0,
            scan: 241,
            dot: 0,
            idle: false,
            even_odd: false,
            inst2006: 0,
            frame: 0,
            left: 0,
            span: 0,
            due: 0,
            ev: 0,
            ciram: [0; 0x800],
            pal: [0; 32],
            oam: [0; 256],
            oam_page: 2,
            ntb: 0,
            atb: 0,
            lob: 0,
            hib: 0,
            paddr: 0,
            shlo: 0,
            shhi: 0,
            atlo: 0,
            athi: 0,
            spr: [0; 256],
            spr_any: false,
            sline: [[0xFF; 6]; 8],
            scount: 0,
            junk: false,
            render: true,
            look: false,
            fb: vec![0; 256 * 240],
            rdy: true,
            rdy_freeze: false,
            busy: false,
            oam_on: false,
            oam_dead: 0,
            oam_i: 0,
            oam_a: 0,
            oam_b: 0,
            realign: false,
            reread: false,
            rr: [0; 6],
            dmc_rate: 428,
            dmc_timer: 428,
            dmc_loop: false,
            dmc_ua: 0xC000,
            dmc_ul: 1,
            dmc_addr: 0xC000,
            dmc_len: 0,
            dmc_buf: 0,
            dmc_full: false,
            dmc_bits: 7,
            dmc_silent: true,
            dmc_stolen: 0,
            dmc_cd: -1,
            dmc_chk: 2,
            dmc_exec: false,
            dmc_delay: 0,
            dmc_cfw: false,
            dmc_g1: false,
            dmc_g2: false,
            dmc_g2_end: false,
            dmc_off: false,
            dmc_recd: 0,
            apu_pend: 0,
            apu_val: 0,
            pads: [0; 2],
            strobe: false,
            padi: [0; 2],
            log_apu: false,
            apu: Vec::new(),
            log_ppu: false,
            ppuw: Vec::new(),
            log_w: false,
            wlog: Vec::new(),
            ipc: 0,
            min_s: 0xFF,
            took: 0,
            done: 0,
        };
        for i in 0..0x800 {
            n.ram[i] = if i & 4 != 0 { 0xFF } else { 0 };
        }
        n.map();
        n
    }

    /// as NesHawk is after power-on, when the CPU has spent its 7 cycles on the reset
    pub fn power_on(rom: Arc<Rom>) -> Nes {
        let mut n = Nes::new(rom);
        (n.scan, n.dot, n.idle) = (0, 4, true); // (the first frame has no vblank before the picture)
        (n.lead, n.special) = (3, true);
        (n.dmc_timer, n.dmc_chk) = (1020, 0);
        n.padi = [9; 2]; // (only zeros until the game asks for the buttons)
        n.pal = *b"\x09\x01\x00\x01\x00\x02\x02\x0D\x08\x10\x08\x24\x00\x00\x04\x2C\x09\x01\x34\x03\x00\x04\x00\x14\x08\x3A\x00\x02\x00\x20\x2C\x08";
        for _ in 0..7 {
            n.rd(0);
        }
        n.pc = n.peek(0xFFFC) as u16 | (n.peek(0xFFFD) as u16) << 8;
        n
    }

    /// only the CPU runs, everything else stands still (tests of the logic without lateness)
    pub fn set_freeze(&mut self, f: bool) {
        self.freeze = f;
        self.special = f || self.skip_cycles > 0 || self.lead > 0;
    }

    /// which 8 KiB of PRG are at $8000, $A000, $C000, $E000 and which KiB of CHR at each KiB of the picture unit's
    pub fn map(&mut self) {
        let pm = self.rom.prg.len() / 0x2000 - 1;
        let cm = (self.rom.chr.len().max(0x2000)) / 0x400 - 1;
        let r = |i: usize| self.regs[i] as usize;
        let last = pm & !1; // the last 16 KiB
        let p16 = |lo: usize, hi: usize| [lo * 2, lo * 2 + 1, hi, hi + 1];
        let p32 = |n: usize| [n * 4, n * 4 + 1, n * 4 + 2, n * 4 + 3];
        let c8 = |n: usize| std::array::from_fn(|i| n * 8 + i);
        let (p, c): ([usize; 4], [usize; 8]) = match self.rom.mapper {
            1 => {
                if r(0) == 0 && self.cmd == 0 && r(3) == 0 {
                    self.regs[0] = 0x0C; // as after power-on: the last bank is fixed
                }
                let (k, n) = (self.regs[0], self.regs[3] as usize & 15);
                self.mirror = [2, 3, 0, 1][k as usize & 3];
                let p = match k >> 2 & 3 {
                    2 => p16(0, n * 2),
                    3 => p16(n, last),
                    _ => p32(n >> 1),
                };
                let (x, y) = (self.regs[1] as usize, self.regs[2] as usize);
                (p, if k & 16 == 0 { c8(x >> 1) } else { std::array::from_fn(|i| if i < 4 { x * 4 + i } else { y * 4 + i - 4 }) })
            }
            2 => (p16(r(0), last), c8(0)),
            3 => (p32(0), c8(r(0) & 3)),
            4 => {
                let p = if self.cmd & 0x40 == 0 { [r(6), r(7), pm - 1, pm] } else { [pm - 1, r(7), r(6), pm] };
                let c = [r(0) & 0xFE, r(0) | 1, r(1) & 0xFE, r(1) | 1, r(2), r(3), r(4), r(5)];
                (p, std::array::from_fn(|i| c[if self.cmd & 0x80 != 0 { i ^ 4 } else { i }]))
            }
            7 => {
                self.mirror = 2 + (self.regs[0] >> 4 & 1);
                (p32(self.regs[0] as usize & 15), c8(0))
            }
            66 => (p32(r(0) >> 4 & 3), c8(r(0) & 3)),
            _ => (p32(0), c8(0)),
        };
        self.prg_map = p.map(|x| (x & pm) * 0x2000);
        self.chr_map = c.map(|x| (x & cm) * 0x400);
    }

    fn map_write(&mut self, a: u16, v: u8) {
        match self.rom.mapper {
            4 => match a & 0xE001 {
                0x8000 => self.cmd = v,
                0x8001 => self.regs[self.cmd as usize & 7] = v,
                0xA000 => self.mirror = v & 1,
                0xA001 => {}
                r => {
                    self.sync();
                    match r {
                        0xC000 => self.irq_latch = v,
                        0xC001 => self.just = 2,
                        0xE000 => (self.irq_en, self.irq) = (false, false),
                        _ => self.irq_en = true,
                    }
                    self.schedule();
                    return;
                }
            },
            1 => {
                let now = self.now();
                let twice = now - self.mmc1_at < 2;
                self.mmc1_at = now;
                if twice {
                    return;
                }
                if v & 0x80 != 0 {
                    self.regs[0] |= 0x0C;
                    (self.cmd, self.regs[7]) = (0, 0);
                } else {
                    self.regs[7] |= (v & 1) << self.cmd;
                    self.cmd += 1;
                    if self.cmd < 5 {
                        return;
                    }
                    self.regs[(a >> 13) as usize & 3] = self.regs[7];
                    (self.cmd, self.regs[7]) = (0, 0);
                }
            }
            0 => return,
            7 => self.regs[0] = v,
            _ => self.regs[0] = v & self.peek(a), // the ROM is on the bus too
        }
        if self.rom.mapper != 4 {
            self.sync();
        }
        self.map();
    }

    /// 8 KiB bank number that is mapped at an address (without the mirrored upper bits)
    #[inline(always)]
    pub fn bank_at(&self, a: u16) -> usize {
        if a < 0x8000 {
            return if a >= 0x6000 { 0xFE } else { 0xFF };
        }
        self.prg_map[(a >> 13) as usize & 3] >> 13
    }

    /// read without side effects
    #[inline(always)]
    pub fn peek(&self, a: u16) -> u8 {
        if a >= 0x8000 {
            self.rom.prg[self.prg_map[(a >> 13) as usize & 3] + (a & 0x1FFF) as usize]
        } else if a < 0x2000 {
            self.ram[a as usize & 0x7FF]
        } else if a >= 0x6000 {
            self.wram[a as usize & 0x1FFF]
        } else {
            0
        }
    }

    // ------------------------------------------------------------------ ppu
    #[inline(always)]
    fn nt_index(&self, a: u16) -> usize {
        let a = a as usize & 0xFFF;
        match self.mirror {
            0 => a & 0x7FF,
            1 => (a >> 1 & 0x400) | (a & 0x3FF),
            m => (m as usize - 2) << 10 | a & 0x3FF,
        }
    }

    #[inline(always)]
    fn chr(&self, a: u16) -> u8 {
        let a = a as usize & 0x1FFF;
        let i = self.chr_map[a >> 10] + (a & 0x3FF);
        if self.rom.chr.is_empty() {
            self.cram[i]
        } else {
            self.rom.chr[i]
        }
    }

    fn vread(&self, a: u16) -> u8 {
        let a = a & 0x3FFF;
        if a < 0x2000 {
            self.chr(a)
        } else {
            self.ciram[self.nt_index(a)]
        }
    }

    /// the mapper sees the PPU address (not inside the palette)
    #[inline(always)]
    fn set_a12(&mut self, hi: bool) {
        if hi && !self.a12 {
            if self.sep == 0 {
                self.irqcd = 5;
            }
            self.sep = 15;
        }
        self.a12 = hi;
    }

    /// address on the bus outside the picture
    fn bus_v(&mut self) {
        let a = self.v & 0x3FFF;
        if a < 0x3F00 {
            self.set_a12(a & 0x1000 != 0);
        }
    }

    fn clock_irq(&mut self) {
        if self.irq_reload || self.irq_cnt == 0 {
            self.irq_cnt = self.irq_latch;
        } else {
            self.irq_cnt -= 1;
        }
        if self.irq_cnt == 0 && self.irq_en {
            self.irq = true;
        }
        self.irq_reload = false;
    }

    #[inline(always)]
    fn drawing(&self) -> bool {
        self.on != 0 && (self.scan < 240 || self.scan == 261)
    }

    #[inline(always)]
    fn dot_pre(&mut self) {
        let c = self.dot;
        if self.scan < 240 || self.scan == 261 {
            if self.on != 0 {
                self.render_dot(c);
            } else {
                self.blank_dot(c);
            }
        } else if self.scan == 241 {
            if c < 6 {
                self.nmi_dot(c);
            }
        } else if c == 340 {
            if self.scan == 260 {
                self.idle = !self.idle;
                self.status &= 0x9F;
            } else if self.scan == 240 {
                self.vbl_pend = true;
            }
        }
        if self.inst2006 | self.inst2001 != 0 {
            self.install();
        }
        self.dot = c + 1;
    }

    #[inline(always)]
    fn dot_post(&mut self) {
        if self.sep > 0 {
            self.sep -= 1;
        }
        if self.irqcd > 0 {
            self.irqcd -= 1;
            if self.irqcd == 0 {
                self.clock_irq();
            }
        }
        if self.just != 0 {
            if self.just & 1 != 0 {
                self.irq_cnt = 0;
            }
            self.just >>= 1;
        }
        let e = self.dot;
        if e & 7 == 0 && (self.scan < 240 || self.scan == 261) {
            if e <= 256 || e == 328 || e == 336 {
                if self.on != 0 {
                    if self.v & 0x1F == 0x1F {
                        self.v = (self.v & !0x1F) ^ 0x400;
                    } else {
                        self.v += 1;
                    }
                    if e == 256 {
                        self.inc_vert();
                    }
                }
            } else if e == 320 {
                self.build_spr();
            }
            if e >= 256 {
                self.junk = self.on == 0;
            }
        } else if e >= 340 {
            self.line_end(e);
        }
    }

    fn line_end(&mut self, e: u16) {
        if e == 340 {
            if self.scan == 261 && self.idle && self.even_odd {
                self.dot = 0;
                self.scan = 0;
            }
            return;
        }
        self.dot = 0;
        self.scan += 1;
        match self.scan {
            262 => self.scan = 0,
            261 => self.status &= 0x7F,
            241 => {
                if self.vbl_pend {
                    self.vbl_pend = false;
                    self.status |= 0x80;
                }
                self.frame += 1;
                if self.snap {
                    self.ram_at = self.ram;
                }
            }
            _ => {}
        }
    }

    /// works off the dots that are due
    #[inline(never)]
    fn sync(&mut self) {
        self.settle();
        let mut n = self.due;
        self.due = 0;
        while n > 0 {
            let k = if self.render { 0 } else { self.quiet(n) };
            if k > 0 {
                n -= k;
            } else {
                self.dot_post();
                self.dot_pre();
                n -= 1;
            }
        }
        self.schedule();
    }

    /// Skips up to n dots in which nothing happens but counting and returns how many. A step is dot_post of the last dot and
    /// dot_pre of the next one (`dot`).
    #[inline(always)]
    fn quiet(&mut self, n: u32) -> u32 {
        if self.inst2001 | self.inst2006 | self.just != 0 || self.look {
            return 0;
        }
        let e = self.dot as u32;
        let mut n = n;
        if self.irqcd > 0 {
            n = n.min(self.irqcd as u32 - 1);
            if n == 0 {
                return 0;
            }
        }
        let vis = self.scan < 240 || self.scan == 261;
        if self.on == 0 || !vis {
            let lim = if vis {
                if e <= 255 {
                    255
                } else {
                    338
                }
            } else if self.scan == 241 && e < 6 {
                return 0;
            } else {
                339
            };
            if e > lim || vis && e == 256 {
                return 0;
            }
            return self.count(n.min(lim - e + 1));
        }
        let r = e & 7;
        if e < 256 || (e > 320 && e < 336) {
            let lim = if e < 256 { 255 } else { 335 };
            let mut k = n.min(lim - e + 1);
            if self.ctrl & 0x10 == 0 {
                if self.a12 {
                    return 0;
                }
                self.count(k);
            } else {
                // the tile fetches raise A12 every 8 dots; only the first of a row of them can clock the counter
                let c1 = if r <= 4 { e + 4 - r } else { e + 12 - r };
                if e + k > c1 && (self.sep as u32) <= c1 - e + 1 {
                    k = c1 - e;
                    if k == 0 {
                        return 0;
                    }
                }
                let x = e + k - 1;
                self.count(k);
                if x >= c1 {
                    self.sep = (15 - (x + 4 & 7)) as u8;
                    self.a12 = x & 7 >= 4;
                } else if x >> 3 != (e - 1) >> 3 {
                    self.a12 = false;
                }
            }
            let i = ((e + k - 1) >> 3) - ((e - 1) >> 3);
            let h = (self.v as u32 & 0x1F) + i;
            self.v = (self.v & !0x1F) ^ ((h as u16 & 0x20) << 5) | (h as u16 & 0x1F);
            return k;
        }
        if e > 256 && e < 320 {
            if r == 0 || r == 4 || e == 257 || e == 305 || (r < 4 && self.a12) {
                return 0;
            }
            return self.count(n.min(if r < 4 { 4 - r } else { 8 - r }));
        }
        if e == 337 || e == 338 {
            return self.count(n.min(339 - e));
        }
        0
    }

    #[inline(always)]
    fn count(&mut self, k: u32) -> u32 {
        self.dot += k as u16;
        self.sep = (self.sep as u32).saturating_sub(k) as u8;
        if self.irqcd > 0 {
            self.irqcd -= k as u8;
        }
        k
    }

    /// sets `ev`: dots until the CPU could notice something, rather too few than too many
    fn schedule(&mut self) {
        if self.render {
            self.ev = 0;
            return;
        }
        let (s, e) = (self.scan as u32, self.dot as u32);
        // the end of the frame, the NMI
        let mut ev = if s <= 240 {
            (240 - s) * 341 + 342 - e
        } else if s == 241 && e < 6 {
            6 - e
        } else {
            (261 - s) * 341 + 240 * 341 + 300
        };
        // the scanline IRQ: clocks are at least 15 dots apart, and one takes 5 dots
        if self.irq_en && !self.irq {
            let clocks = if self.irq_cnt == 0 || self.irq_reload || self.just != 0 { 1 + self.irq_latch as u32 } else { self.irq_cnt as u32 };
            let mut d = if self.irqcd > 0 { self.irqcd as u32 } else { 6 };
            if clocks > 1 {
                d += (clocks - 2) * 15 + 6;
            }
            if s > 240 && s < 261 && self.irqcd == 0 {
                d += (260 - s) * 341 + 341 - e;
            }
            ev = ev.min(d);
        }
        self.ev = ev.max(1);
    }

    #[inline(never)]
    fn nmi_dot(&mut self, c: u16) {
        let g = self.ctrl & self.status & 0x80 != 0;
        match c {
            0 => self.nmi_dest = g,
            1 | 2 => self.nmi_dest &= g,
            5 => {
                if self.nmi_dest {
                    self.need_nmi = true;
                    self.nmi_dest = false;
                }
            }
            _ => {}
        }
    }

    #[inline(never)]
    fn install(&mut self) {
        if self.inst2006 > 0 {
            self.inst2006 -= 1;
            if self.inst2006 == 0 {
                self.v = self.t;
                if !self.drawing() {
                    self.bus_v();
                }
            }
        }
        if self.inst2001 > 0 {
            self.inst2001 -= 1;
            if self.inst2001 == 0 {
                let n = self.mask & 0x18;
                if n == 0 && self.on != 0 && self.scan < 240 && self.dot >= 63 && self.dot < 256 {
                    self.oam_addr = self.oam_addr.wrapping_add(1);
                }
                self.on = n;
            }
        }
    }

    #[inline(never)]
    fn blank_dot(&mut self, c: u16) {
        if self.scan < 240 {
            if c < 256 {
                if self.render {
                    let p = if self.v & 0x3F00 == 0x3F00 { self.pal[pali(self.v)] } else { self.pal[0] };
                    self.fb[self.scan as usize * 256 + c as usize] = p as u16 | (self.mask as u16 & 0xE1) << 6;
                }
            } else if c == 256 {
                self.eval();
            }
        }
        if c == 339 {
            self.even_odd = false;
        }
    }

    #[inline(always)]
    fn render_dot(&mut self, c: u16) {
        if c < 256 || (c >= 320 && c < 336) {
            if !self.render && !self.look {
                // no picture wanted: only the mapper's view of the address bus
                match c & 7 {
                    0 => self.set_a12(false),
                    4 => self.set_a12(self.ctrl & 0x10 != 0),
                    _ => {}
                }
                return;
            }
            if c < 256 && self.scan < 240 {
                self.pixel(c as usize);
            }
            self.shlo <<= 1;
            self.shhi <<= 1;
            self.atlo <<= 1;
            self.athi <<= 1;
            match c & 7 {
                0 => {
                    self.set_a12(false);
                    self.ntb = self.ciram[self.nt_index(self.v & 0xFFF)];
                }
                2 => {
                    self.set_a12(false);
                    let a = 0x3C0 | (self.v & 0xC00) | (self.v >> 4 & 0x38) | (self.v >> 2 & 7);
                    let b = self.ciram[self.nt_index(a)];
                    self.atb = b >> ((self.v >> 4 & 4) | (self.v & 2)) & 3;
                }
                4 => {
                    self.paddr = (self.ctrl as u16 & 0x10) << 8 | (self.ntb as u16) << 4 | (self.v >> 12 & 7);
                    self.set_a12(self.paddr & 0x1000 != 0);
                    self.lob = self.chr(self.paddr);
                }
                6 => {
                    self.set_a12(self.paddr & 0x1000 != 0);
                    self.hib = self.chr(self.paddr | 8);
                }
                7 => {
                    self.shlo |= self.lob as u16;
                    self.shhi |= self.hib as u16;
                    if self.atb & 1 != 0 {
                        self.atlo |= 0xFF;
                    }
                    if self.atb & 2 != 0 {
                        self.athi |= 0xFF;
                    }
                }
                _ => {}
            }
        } else if c < 320 {
            self.sprite_dot(c);
        } else if c == 339 {
            self.even_odd = true;
        }
    }

    #[inline(never)]
    fn sprite_dot(&mut self, c: u16) {
        if c == 256 {
            if self.scan < 240 {
                self.eval();
            }
            self.oam_addr = 0;
        }
        let i = (c as usize - 256) >> 3;
        match c & 7 {
            0 => {
                let s = self.sline[i];
                let big = self.ctrl & 0x20 != 0;
                let mut row = s[0] as u16;
                if s[2] & 0x80 != 0 {
                    row ^= if big { 15 } else { 7 };
                }
                self.paddr = if big {
                    (s[1] as u16 & 1) << 12 | (s[1] as u16 & 0xFE) << 4 | (row & 8) << 1 | (row & 7)
                } else {
                    (self.ctrl as u16 & 8) << 9 | (s[1] as u16) << 4 | (row & 7)
                };
                self.set_a12(false);
            }
            1 => {
                if self.scan < 240 {
                    if c == 257 {
                        self.v = (self.v & !0x41F) | (self.t & 0x41F);
                    }
                } else if c == 305 {
                    self.v = self.t;
                }
            }
            2 => self.set_a12(false),
            4 => {
                if !self.junk {
                    self.set_a12(self.paddr & 0x1000 != 0);
                    self.sline[i][4] = self.chr(self.paddr);
                }
            }
            6 => {
                if !self.junk {
                    self.set_a12(self.paddr & 0x1000 != 0);
                    self.sline[i][5] = self.chr(self.paddr | 8);
                }
            }
            _ => {}
        }
    }

    fn inc_vert(&mut self) {
        if self.v & 0x7000 != 0x7000 {
            self.v += 0x1000;
        } else {
            self.v &= !0x7000;
            let mut y = self.v >> 5 & 31;
            if y == 29 {
                y = 0;
                self.v ^= 0x800;
            } else if y == 31 {
                y = 0;
            } else {
                y += 1;
            }
            self.v = (self.v & !0x3E0) | y << 5;
        }
    }

    /// the sprites of the next line; an empty slot fetches tile $FF. The pre-render line repeats the fetches of line 239.
    fn eval(&mut self) {
        self.scount = 0;
        self.sline = [[0, 0xFF, 0x7F, 0xFF, 0, 0]; 8];
        let h = if self.ctrl & 0x20 != 0 { 16 } else { 8 };
        let sl = self.scan as i32;
        let mut m = 0; // after the 8th sprite the picture unit looks at the wrong bytes: one further with each sprite
        for i in 0..64 {
            let y = self.oam[i * 4 + m] as i32;
            if sl >= y && sl < y + h {
                if self.scount == 8 {
                    if self.on != 0 {
                        self.status |= 0x20;
                    }
                    break;
                }
                let k = self.scount;
                self.sline[k] = [(sl - y) as u8, self.oam[i * 4 + 1], self.oam[i * 4 + 2] & 0xE3 | if i == 0 { 0x10 } else { 0 }, self.oam[i * 4 + 3], 0, 0];
                self.scount += 1;
            } else if self.scount == 8 {
                m = m + 1 & 3;
            }
        }
        self.look = !self.render && self.scount > 0 && self.sline[0][2] & 0x10 != 0 && self.status & 0x40 == 0;
    }

    fn build_spr(&mut self) {
        if self.spr_any {
            self.spr = [0; 256];
            self.spr_any = false;
        }
        if self.scan >= 239 {
            return;
        }
        for k in (0..self.scount).rev() {
            let s = self.sline[k];
            let (mut lo, mut hi) = (s[4], s[5]);
            if s[2] & 0x40 != 0 {
                lo = lo.reverse_bits();
                hi = hi.reverse_bits();
            }
            for b in 0..8usize {
                let c = (lo >> (7 - b) & 1) | (hi >> (7 - b) & 1) << 1;
                let x = s[3] as usize + b;
                if c != 0 && x < 256 {
                    self.spr[x] = 0x10 | (s[2] & 3) << 2 | c | (s[2] & 0x20) | (s[2] & 0x10) << 2;
                    self.spr_any = true;
                }
            }
        }
    }

    #[inline(always)]
    fn pixel(&mut self, x: usize) {
        let mut bg = 0u8;
        if self.on & 8 != 0 && (x >= 8 || self.mask & 2 != 0) {
            let b = 15 - self.fx as u32;
            let c = (self.shlo >> b & 1) | (self.shhi >> b & 1) << 1;
            if c != 0 {
                bg = (c | (self.atlo >> b & 1) << 2 | (self.athi >> b & 1) << 3) as u8;
            }
        }
        let mut p = bg;
        if self.on & 0x10 != 0 && (x >= 8 || self.mask & 4 != 0) {
            let s = self.spr[x];
            if s != 0 {
                if s & 0x40 != 0 && bg != 0 && x != 255 && self.on & 8 != 0 {
                    self.status |= 0x40;
                }
                if bg == 0 || s & 0x20 == 0 {
                    p = s & 0x1F;
                }
            }
        }
        if self.render {
            let c = if p & 3 == 0 { self.pal[0] } else { self.pal[p as usize] };
            self.fb[self.scan as usize * 256 + x] = c as u16 | (self.mask as u16 & 0xE1) << 6;
        }
    }

    fn reg_read(&mut self, a: u16) -> u8 {
        self.sync();
        let r = self.reg_read2(a);
        self.schedule();
        r
    }

    fn reg_read2(&mut self, a: u16) -> u8 {
        match a & 7 {
            2 => {
                if self.freeze {
                    // loops that wait for the picture (vblank or sprite 0, set or clear) all come to their end
                    self.status ^= 0xE0;
                }
                let mut r = self.status & 0xE0 | self.open & 0x1F;
                if !self.freeze {
                    self.status &= 0x7F;
                }
                self.vbl_pend = false;
                self.w = false;
                if self.rr[0] > 0 {
                    r &= 0x7F;
                }
                self.open = r;
                r
            }
            4 => self.oam[self.oam_addr as usize],
            7 => {
                let mut r = 0;
                for _ in 0..if self.rr[1] > 0 { 3 } else { 1 } {
                    let a = self.v & 0x3FFF;
                    r = self.vbuf;
                    self.vbuf = self.vread(a);
                    if a >= 0x3F00 {
                        r = self.pal[pali(a)];
                    }
                    self.v_inc();
                    self.open = r;
                }
                r
            }
            _ => self.open,
        }
    }

    fn v_inc(&mut self) {
        if self.drawing() {
            self.inc_vert();
        } else {
            self.v = self.v.wrapping_add(if self.ctrl & 4 != 0 { 32 } else { 1 }) & 0x7FFF;
            self.bus_v();
        }
    }

    fn reg_write(&mut self, a: u16, v: u8) {
        self.sync();
        self.reg_write2(a, v);
        self.schedule();
    }

    fn reg_write2(&mut self, a: u16, v: u8) {
        self.open = v;
        if self.log_ppu && a & 7 != 7 {
            self.ppuw.push((0x2000 | (a & 7), v));
        }
        match a & 7 {
            0 => {
                if v & !self.ctrl & self.status & 0x80 != 0 {
                    self.nmi_pend = 2;
                }
                self.ctrl = v;
                self.t = (self.t & !0xC00) | (v as u16 & 3) << 10;
            }
            1 => {
                self.mask = v;
                self.inst2001 = 2;
            }
            3 => self.oam_addr = v,
            4 => {
                self.oam[self.oam_addr as usize] = v;
                self.oam_addr = self.oam_addr.wrapping_add(1);
            }
            5 => {
                if !self.w {
                    self.t = (self.t & !0x1F) | (v >> 3) as u16;
                    self.fx = v & 7;
                } else {
                    self.t = (self.t & !0x73E0) | (v as u16 & 7) << 12 | (v as u16 & 0xF8) << 2;
                }
                self.w = !self.w;
            }
            6 => {
                if !self.w {
                    self.t = (self.t & 0xFF) | (v as u16 & 0x3F) << 8;
                } else {
                    self.t = (self.t & 0x7F00) | v as u16;
                    if self.freeze {
                        self.v = self.t; // (no dots will pass)
                    } else {
                        self.inst2006 = 3;
                    }
                }
                self.w = !self.w;
            }
            7 => {
                let a = self.v & 0x3FFF;
                if self.log_ppu {
                    self.ppuw.push((a, v));
                }
                if a >= 0x3F00 {
                    self.pal[pali(a)] = v & 0x3F;
                } else if a >= 0x2000 {
                    let i = self.nt_index(a);
                    self.ciram[i] = v;
                } else if !self.cram.is_empty() {
                    let i = self.chr_map[a as usize >> 10] + (a as usize & 0x3FF);
                    self.cram[i] = v;
                }
                self.v_inc();
            }
            _ => {}
        }
    }

    // ------------------------------------------------------------------ dmc and dma
    #[cold]
    #[inline(never)]
    fn oam_step(&mut self) {
        self.sync();
        if self.dmc_cd == 1 || self.realign {
            return;
        }
        if self.oam_dead > 0 {
            self.oam_dead -= 1;
            return;
        }
        if self.oam_i & 1 == 0 {
            self.oam_b = self.peek(self.oam_a);
            self.oam_a = self.oam_a.wrapping_add(1);
        } else {
            self.oam[self.oam_addr as usize] = self.oam_b;
            self.oam_addr = self.oam_addr.wrapping_add(1);
        }
        self.oam_i += 1;
        if self.oam_i == 512 {
            self.oam_on = false;
        }
    }

    #[cold]
    #[inline(never)]
    fn dmc_dma(&mut self) {
        if self.dmc_cd == 1 {
            self.realign = true;
        }
        // the CPU is not halted yet, it writes: two cycles more
        if !self.rdy && !self.rdy_freeze && self.dmc_cd == self.dmc_chk {
            self.dmc_cd += 2;
        }
        self.rdy = false;
        self.dmc_exec = true;
        self.busy = true;
        self.dmc_stolen += 1;
        self.dmc_cd -= 1;
        if self.dmc_cd == 0 {
            self.reread = true;
            let l = self.dmc_addr & 0x1F;
            self.rr[0] += 1;
            self.rr[1] += 1;
            self.rr[2] += (l != 0x16) as u8;
            self.rr[5] += (l == 0x16) as u8;
            self.rr[3] += (l != 0x17) as u8;
            self.rr[4] += (l == 0x17) as u8;
            if self.dmc_len != 0 {
                self.dmc_buf = self.peek(self.dmc_addr);
                self.dmc_full = true;
                self.dmc_addr = if self.dmc_addr == 0xFFFF { 0x8000 } else { self.dmc_addr + 1 };
                self.dmc_recd = 3;
            }
            self.dmc_exec = false;
            self.dmc_cd = -1;
            if self.dmc_bits == 0 {
                if self.dmc_timer == 2 && self.dmc_len != 0 {
                    self.dmc_g1 = true;
                }
                if self.dmc_timer == 4 && self.dmc_len == 1 {
                    self.dmc_g2 = true;
                }
            }
        }
    }

    #[cold]
    #[inline(never)]
    fn dmc_want(&mut self) {
        if !self.dmc_full && (self.dmc_len > 0 || self.dmc_g2) && self.dmc_cd == -1 && self.dmc_delay == 0 {
            if self.dmc_g1 {
                self.dmc_full = true;
                self.dmc_g1 = false;
            } else if self.dmc_cfw {
                self.dmc_delay = if self.dmc_timer & 1 == 0 { 3 } else { 2 };
            } else {
                self.rdy = false;
                self.dmc_exec = true;
                self.busy = true;
                if self.dmc_g2 {
                    self.dmc_cd = -2;
                    self.dmc_chk = -2;
                    self.dmc_g2_end = true;
                } else {
                    self.dmc_cd = 3;
                    self.dmc_chk = 2;
                }
            }
        }
        if self.dmc_delay != 0 {
            self.dmc_delay -= 1;
            if self.dmc_delay == 0 {
                self.dmc_cd = 3;
                self.dmc_chk = 2;
                self.dmc_cfw = false;
            }
        }
        if self.dmc_g2_end {
            self.dmc_cd = -1;
            self.dmc_exec = false;
            self.dmc_g2 = false;
            self.dmc_g2_end = false;
        }
    }

    /// what NesHawk does before the CPU's turn: the two DMAs, then the sample unit
    #[inline(always)]
    fn dma_tick(&mut self) {
        if self.oam_on {
            self.oam_step();
        }
        self.realign = false;
        if self.dmc_cd > 0 {
            self.dmc_dma();
        }
        self.dmc_timer -= 1;
        if self.dmc_timer == 0 {
            self.dmc_timer = self.dmc_rate;
            if self.dmc_bits == 0 {
                self.dmc_bits = 7;
                self.dmc_silent = !self.dmc_full;
                self.dmc_full = false;
            } else {
                self.dmc_bits -= 1;
            }
        }
        if (!self.dmc_full && (self.dmc_len > 0 || self.dmc_g2)) || self.dmc_delay != 0 {
            self.dmc_want();
        }
    }

    /// what it does after the CPU's turn
    #[cold]
    #[inline(never)]
    fn cycle_end(&mut self) {
        if self.dmc_recd > 0 {
            self.dmc_recd -= 1;
            if self.dmc_recd == 0 {
                self.dmc_len = self.dmc_len.wrapping_sub(1);
                if self.dmc_len == 0 && self.dmc_loop {
                    self.dmc_addr = self.dmc_ua;
                    self.dmc_len = self.dmc_ul;
                }
                if self.dmc_off {
                    self.dmc_len = 0;
                    self.dmc_off = false;
                }
            }
        }
        if self.apu_pend != 0 {
            let v = self.apu_val;
            match self.apu_pend {
                0x4010 => {
                    self.dmc_loop = v & 0x40 != 0;
                    self.dmc_rate = DMC_RATE[v as usize & 15];
                }
                _ => {
                    if v & 0x10 == 0 {
                        let last = self.dmc_bits == 0 && self.dmc_len != 0;
                        if last && (self.dmc_timer == 3 || self.dmc_timer == 2) {
                            self.dmc_len = 0;
                            self.dmc_g2 = true;
                        } else if last && self.dmc_timer == 1 || self.dmc_cd > 0 || self.dmc_delay != 0 || self.dmc_recd != 0 {
                            self.dmc_off = true;
                        } else {
                            self.dmc_len = 0;
                        }
                    } else {
                        if self.dmc_len == 0 {
                            self.dmc_addr = self.dmc_ua;
                            self.dmc_len = self.dmc_ul;
                        }
                        if !self.dmc_full {
                            self.dmc_cfw = true;
                        }
                    }
                }
            }
            self.apu_pend = 0;
        }
        if self.reread && self.rdy {
            self.rr = [0; 6];
            self.reread = false;
        }
        if !self.rdy && !self.dmc_exec && !self.oam_on {
            self.rdy = true;
        }
        self.busy = self.dmc_recd > 0 || self.reread || !self.rdy;
    }

    fn apu_write(&mut self, a: u16, v: u8) {
        self.settle();
        if self.log_apu {
            self.apu.push((a, v));
        }
        match a {
            0x4010 | 0x4015 => {
                self.apu_pend = a;
                self.apu_val = v;
                self.busy = true;
            }
            0x4012 => self.dmc_ua = 0xC000 | (v as u16) << 6,
            0x4013 => self.dmc_ul = (v as u16) << 4 | 1,
            _ => {}
        }
    }

    // ------------------------------------------------------------------ bus
    /// one CPU cycle, up to the CPU's turn in it
    #[inline(always)]
    fn tick(&mut self) {
        if self.left > 0 {
            self.left -= 1;
        } else {
            self.tick_slow();
        }
    }

    /// cycle counter
    #[inline(always)]
    pub fn now(&self) -> u64 {
        self.cyc + (self.span - self.left) as u64
    }

    #[inline(always)]
    fn settle(&mut self) {
        let e = self.span - self.left;
        self.cyc += e as u64;
        self.due += 3 * e;
        self.dmc_timer -= e as u16;
        self.span = 0;
        self.left = 0;
    }

    #[inline(never)]
    fn tick_slow(&mut self) {
        self.settle();
        self.cyc += 1;
        if self.special {
            self.tick_special();
            return;
        }
        if self.busy {
            self.cycle_end();
        }
        if self.nmi_pend > 0 {
            self.nmi_pend -= 1;
            if self.nmi_pend == 0 {
                self.need_nmi = true;
            }
        }
        self.due += 3;
        if self.due >= self.ev {
            self.sync();
        }
        self.dma_tick();
        if self.ev > self.due + 3 && !self.busy && self.nmi_pend == 0 && !self.oam_on && self.dmc_cd < 0 && self.dmc_delay == 0 && (self.dmc_full || self.dmc_len == 0 && !self.dmc_g2) {
            self.left = ((self.ev - self.due - 1) / 3).min(self.dmc_timer as u32 - 1);
            self.span = self.left;
        }
    }

    #[cold]
    #[inline(never)]
    fn tick_special(&mut self) {
        if self.skip_cycles > 0 {
            self.skip_cycles -= 1;
        } else if self.freeze {
            return;
        } else {
            for i in 0..self.lead {
                if i > 0 {
                    self.dot_post();
                }
                self.dot_pre();
            }
            self.lead = 0;
            self.schedule();
            self.dma_tick();
        }
        self.special = self.freeze || self.skip_cycles > 0 || self.lead > 0;
    }

    /// the CPU stands still
    #[cold]
    #[inline(never)]
    fn wait(&mut self) {
        while !self.rdy {
            self.rdy_freeze = true;
            self.tick();
        }
        self.rdy_freeze = false;
    }

    #[inline]
    pub fn rd(&mut self, a: u16) -> u8 {
        self.tick();
        if !self.rdy {
            self.wait();
        }
        if a >= 0x8000 {
            self.rom.prg[self.prg_map[(a >> 13) as usize & 3] + (a & 0x1FFF) as usize]
        } else if a < 0x2000 {
            self.ram[a as usize & 0x7FF]
        } else {
            self.io_read(a)
        }
    }

    fn joy(&mut self, p: usize) -> u8 {
        if self.strobe {
            self.pads[p] & 1
        } else if self.padi[p] < 8 {
            let r = self.pads[p] >> self.padi[p] & 1;
            self.padi[p] += 1;
            r
        } else {
            (self.padi[p] == 8) as u8
        }
    }

    fn io_read(&mut self, a: u16) -> u8 {
        if a >= 0x6000 {
            return self.wram[a as usize & 0x1FFF];
        }
        if a < 0x4000 {
            return self.reg_read(a);
        }
        match a {
            0x4015 => (self.dmc_len > 0) as u8 * 0x10,
            0x4016 | 0x4017 => {
                let p = a as usize & 1;
                let mut r = self.joy(p);
                if self.rr[4 + p] > 0 {
                    self.joy(p ^ 1);
                }
                for _ in 0..self.rr[2 + p].min(2) {
                    r = self.joy(p);
                }
                self.rr[2 + p] = self.rr[2 + p].saturating_sub(1);
                // (nothing drives the upper bits: what was on the bus before is still there)
                r | if self.reread { self.dmc_buf & 0xE0 } else { 0x40 }
            }
            _ => 0x40,
        }
    }

    #[inline]
    pub fn wr(&mut self, a: u16, v: u8) {
        self.tick();
        if a < 0x2000 {
            self.ram[a as usize & 0x7FF] = v;
            if self.log_w {
                self.wlog.push((self.ipc, a));
            }
        } else {
            self.io_write(a, v);
        }
    }

    fn io_write(&mut self, a: u16, v: u8) {
        if a >= 0x8000 {
            self.map_write(a, v);
        } else if a >= 0x6000 {
            self.wram[a as usize & 0x1FFF] = v;
            self.wram_used = true;
            if self.log_w {
                self.wlog.push((self.ipc, a));
            }
        } else if a < 0x4000 {
            self.reg_write(a, v);
        } else if a == 0x4014 {
            self.oam_page = v;
            self.settle();
            if self.freeze {
                for i in 0..256u16 {
                    self.oam[i as usize] = self.peek((v as u16) << 8 | i);
                }
                return;
            }
            self.oam_a = (v as u16) << 8;
            self.oam_dead = if self.dmc_timer & 1 == 0 { 2 } else { 1 };
            self.oam_i = 0;
            self.oam_on = true;
            self.rdy = false;
            self.busy = true;
        } else if a == 0x4016 {
            self.strobe = v & 1 != 0;
            if self.strobe {
                self.padi = [0; 2];
            }
        } else if a < 0x4018 {
            self.apu_write(a, v);
        }
    }

    // ------------------------------------------------------------------ cpu
    #[inline(always)]
    fn nz(&mut self, v: u8) {
        self.rn = v;
        self.rz = v;
    }
    #[inline]
    fn imm(&mut self) -> u8 {
        let v = self.rd(self.pc);
        self.pc = self.pc.wrapping_add(1);
        v
    }
    #[inline(always)]
    fn a_zp(&mut self) -> u16 {
        self.imm() as u16
    }
    #[inline]
    fn a_zpi(&mut self, i: u8) -> u16 {
        let z = self.imm();
        self.rd(z as u16);
        z.wrapping_add(i) as u16
    }
    #[inline]
    fn a_abs(&mut self) -> u16 {
        let l = self.imm() as u16;
        l | (self.imm() as u16) << 8
    }
    #[inline]
    fn a_absi(&mut self, i: u8, wr: bool) -> u16 {
        let b = self.a_abs();
        let a = b.wrapping_add(i as u16);
        if wr || (a ^ b) & 0xFF00 != 0 {
            self.rd((b & 0xFF00) | (a & 0xFF));
        }
        a
    }
    #[inline]
    fn a_inx(&mut self) -> u16 {
        let z = self.imm();
        self.rd(z as u16);
        let z = z.wrapping_add(self.x);
        let l = self.rd(z as u16) as u16;
        l | (self.rd(z.wrapping_add(1) as u16) as u16) << 8
    }
    #[inline]
    fn a_iny(&mut self, wr: bool) -> u16 {
        let z = self.imm();
        let l = self.rd(z as u16) as u16;
        let b = l | (self.rd(z.wrapping_add(1) as u16) as u16) << 8;
        let a = b.wrapping_add(self.y as u16);
        if wr || (a ^ b) & 0xFF00 != 0 {
            self.rd((b & 0xFF00) | (a & 0xFF));
        }
        a
    }
    #[inline]
    fn push(&mut self, v: u8) {
        self.tick();
        self.ram[0x100 | self.s as usize] = v;
        self.s = self.s.wrapping_sub(1);
        self.min_s = self.min_s.min(self.s);
    }
    #[inline]
    fn pull(&mut self) -> u8 {
        self.s = self.s.wrapping_add(1);
        self.rd(0x100 | self.s as u16)
    }
    pub fn flags(&self, b: u8) -> u8 {
        self.rn & 0x80 | self.fv << 6 | 0x20 | b << 4 | self.fd << 3 | self.fi << 2 | ((self.rz == 0) as u8) << 1 | self.fc
    }
    pub fn set_flags(&mut self, p: u8) {
        self.rn = p & 0x80;
        self.rz = !p & 2;
        self.fv = p >> 6 & 1;
        self.fd = p >> 3 & 1;
        self.fi = p >> 2 & 1;
        self.fc = p & 1;
    }
    #[inline]
    fn adc(&mut self, v: u8) {
        let r = self.a as u16 + v as u16 + self.fc as u16;
        self.fv = ((!(self.a ^ v) & (self.a ^ r as u8)) >> 7) & 1;
        self.fc = (r >> 8) as u8;
        self.a = r as u8;
        self.nz(r as u8);
    }
    #[inline(always)]
    fn cmp(&mut self, r: u8, v: u8) {
        self.fc = (r >= v) as u8;
        self.nz(r.wrapping_sub(v));
    }
    #[inline]
    fn branch(&mut self, c: bool) {
        let o = self.imm() as i8 as u16;
        if c {
            self.rd(self.pc);
            let t = self.pc.wrapping_add(o);
            if (t ^ self.pc) & 0xFF00 != 0 {
                self.rd((self.pc & 0xFF00) | (t & 0xFF));
            } else if !(self.need_nmi || self.irq && self.fi_now == 0) {
                self.branch_hack = true;
            }
            self.pc = t;
        }
    }

    /// the current cycle is the first of the sequence
    #[inline(never)]
    fn interrupt(&mut self) {
        let mut nmi = self.need_nmi;
        self.need_nmi = false;
        self.wait();
        self.rd(self.pc);
        self.push((self.pc >> 8) as u8);
        self.push(self.pc as u8);
        let p = self.flags(0);
        self.push(p);
        self.fi = 1;
        self.fi_now = 1;
        self.tick();
        self.wait();
        if self.need_nmi && !nmi {
            nmi = true;
            self.need_nmi = false;
        }
        let v = if nmi { 0xFFFA } else { 0xFFFE };
        self.took = if nmi { 1 } else { 2 };
        let l = self.peek(v) as u16;
        self.pc = l | (self.rd(v + 1) as u16) << 8;
        self.no_poll = true;
    }

    #[inline]
    fn rmw(&mut self, a: u16, f: fn(&mut Nes, u8) -> u8) {
        let v = self.rd(a);
        self.wr(a, v);
        let r = f(self, v);
        self.nz(r);
        self.wr(a, r);
    }

    pub fn step(&mut self) {
        self.ipc = self.pc;
        self.tick();
        if self.no_poll {
            self.no_poll = false;
        } else {
            // looked at once, in the first cycle of the fetch, even if the CPU is halted then
            let my = self.fi_now;
            self.fi_now = self.fi;
            if !self.branch_hack && (self.need_nmi || self.irq && my == 0) {
                self.interrupt();
                return;
            }
        }
        if !self.rdy {
            self.wait();
        }
        self.branch_hack = false;
        let op = self.peek(self.pc);
        self.pc = self.pc.wrapping_add(1);
        macro_rules! ld {
            ($r:ident, $a:expr) => {{
                let a = $a;
                let v = self.rd(a);
                self.$r = v;
                self.nz(v);
            }};
        }
        macro_rules! st {
            ($r:ident, $a:expr) => {{
                let a = $a;
                let v = self.$r;
                self.wr(a, v);
            }};
        }
        macro_rules! alu {
            ($op:tt, $a:expr) => {{ let a = $a; let v = self.rd(a); self.a = self.a $op v; let r = self.a; self.nz(r); }};
        }
        macro_rules! adc {
            ($a:expr) => {{
                let a = $a;
                let v = self.rd(a);
                self.adc(v);
            }};
        }
        macro_rules! sbc {
            ($a:expr) => {{
                let a = $a;
                let v = self.rd(a);
                self.adc(!v);
            }};
        }
        macro_rules! cmp {
            ($r:ident, $a:expr) => {{
                let a = $a;
                let v = self.rd(a);
                let r = self.$r;
                self.cmp(r, v);
            }};
        }
        macro_rules! rmw {
            ($a:expr, $f:expr) => {{
                let a = $a;
                self.rmw(a, $f);
            }};
        }
        macro_rules! pcimm {
            () => {{
                let p = self.pc;
                self.pc = p.wrapping_add(1);
                p
            }};
        }
        fn asl(n: &mut Nes, v: u8) -> u8 {
            n.fc = v >> 7;
            v << 1
        }
        fn lsr(n: &mut Nes, v: u8) -> u8 {
            n.fc = v & 1;
            v >> 1
        }
        fn rol(n: &mut Nes, v: u8) -> u8 {
            let c = n.fc;
            n.fc = v >> 7;
            v << 1 | c
        }
        fn ror(n: &mut Nes, v: u8) -> u8 {
            let c = n.fc;
            n.fc = v & 1;
            v >> 1 | c << 7
        }
        fn inc(_: &mut Nes, v: u8) -> u8 {
            v.wrapping_add(1)
        }
        fn dec(_: &mut Nes, v: u8) -> u8 {
            v.wrapping_sub(1)
        }
        let (x, y) = (self.x, self.y);
        match op {
            0xA9 => ld!(a, pcimm!()),
            0xA5 => ld!(a, self.a_zp()),
            0xB5 => ld!(a, self.a_zpi(x)),
            0xAD => ld!(a, self.a_abs()),
            0xBD => ld!(a, self.a_absi(x, false)),
            0xB9 => ld!(a, self.a_absi(y, false)),
            0xA1 => ld!(a, self.a_inx()),
            0xB1 => ld!(a, self.a_iny(false)),
            0xA2 => ld!(x, pcimm!()),
            0xA6 => ld!(x, self.a_zp()),
            0xB6 => ld!(x, self.a_zpi(y)),
            0xAE => ld!(x, self.a_abs()),
            0xBE => ld!(x, self.a_absi(y, false)),
            0xA0 => ld!(y, pcimm!()),
            0xA4 => ld!(y, self.a_zp()),
            0xB4 => ld!(y, self.a_zpi(x)),
            0xAC => ld!(y, self.a_abs()),
            0xBC => ld!(y, self.a_absi(x, false)),
            0x85 => st!(a, self.a_zp()),
            0x95 => st!(a, self.a_zpi(x)),
            0x8D => st!(a, self.a_abs()),
            0x9D => st!(a, self.a_absi(x, true)),
            0x99 => st!(a, self.a_absi(y, true)),
            0x81 => st!(a, self.a_inx()),
            0x91 => st!(a, self.a_iny(true)),
            0x86 => st!(x, self.a_zp()),
            0x96 => st!(x, self.a_zpi(y)),
            0x8E => st!(x, self.a_abs()),
            0x84 => st!(y, self.a_zp()),
            0x94 => st!(y, self.a_zpi(x)),
            0x8C => st!(y, self.a_abs()),
            0x29 => alu!(&, pcimm!()),
            0x25 => alu!(&, self.a_zp()),
            0x35 => alu!(&, self.a_zpi(x)),
            0x2D => alu!(&, self.a_abs()),
            0x3D => alu!(&, self.a_absi(x, false)),
            0x39 => alu!(&, self.a_absi(y, false)),
            0x21 => alu!(&, self.a_inx()),
            0x31 => alu!(&, self.a_iny(false)),
            0x09 => alu!(|, pcimm!()),
            0x05 => alu!(|, self.a_zp()),
            0x15 => alu!(|, self.a_zpi(x)),
            0x0D => alu!(|, self.a_abs()),
            0x1D => alu!(|, self.a_absi(x, false)),
            0x19 => alu!(|, self.a_absi(y, false)),
            0x01 => alu!(|, self.a_inx()),
            0x11 => alu!(|, self.a_iny(false)),
            0x49 => alu!(^, pcimm!()),
            0x45 => alu!(^, self.a_zp()),
            0x55 => alu!(^, self.a_zpi(x)),
            0x4D => alu!(^, self.a_abs()),
            0x5D => alu!(^, self.a_absi(x, false)),
            0x59 => alu!(^, self.a_absi(y, false)),
            0x41 => alu!(^, self.a_inx()),
            0x51 => alu!(^, self.a_iny(false)),
            0x69 => adc!(pcimm!()),
            0x65 => adc!(self.a_zp()),
            0x75 => adc!(self.a_zpi(x)),
            0x6D => adc!(self.a_abs()),
            0x7D => adc!(self.a_absi(x, false)),
            0x79 => adc!(self.a_absi(y, false)),
            0x61 => adc!(self.a_inx()),
            0x71 => adc!(self.a_iny(false)),
            0xE9 | 0xEB => sbc!(pcimm!()),
            0xE5 => sbc!(self.a_zp()),
            0xF5 => sbc!(self.a_zpi(x)),
            0xED => sbc!(self.a_abs()),
            0xFD => sbc!(self.a_absi(x, false)),
            0xF9 => sbc!(self.a_absi(y, false)),
            0xE1 => sbc!(self.a_inx()),
            0xF1 => sbc!(self.a_iny(false)),
            0xC9 => cmp!(a, pcimm!()),
            0xC5 => cmp!(a, self.a_zp()),
            0xD5 => cmp!(a, self.a_zpi(x)),
            0xCD => cmp!(a, self.a_abs()),
            0xDD => cmp!(a, self.a_absi(x, false)),
            0xD9 => cmp!(a, self.a_absi(y, false)),
            0xC1 => cmp!(a, self.a_inx()),
            0xD1 => cmp!(a, self.a_iny(false)),
            0xE0 => cmp!(x, pcimm!()),
            0xE4 => cmp!(x, self.a_zp()),
            0xEC => cmp!(x, self.a_abs()),
            0xC0 => cmp!(y, pcimm!()),
            0xC4 => cmp!(y, self.a_zp()),
            0xCC => cmp!(y, self.a_abs()),
            0x24 | 0x2C => {
                let a = if op == 0x24 { self.a_zp() } else { self.a_abs() };
                let v = self.rd(a);
                self.rn = v;
                self.fv = v >> 6 & 1;
                self.rz = v & self.a;
            }
            0x0A => {
                self.rd(self.pc);
                let v = self.a;
                self.a = asl(self, v);
                let r = self.a;
                self.nz(r)
            }
            0x4A => {
                self.rd(self.pc);
                let v = self.a;
                self.a = lsr(self, v);
                let r = self.a;
                self.nz(r)
            }
            0x2A => {
                self.rd(self.pc);
                let v = self.a;
                self.a = rol(self, v);
                let r = self.a;
                self.nz(r)
            }
            0x6A => {
                self.rd(self.pc);
                let v = self.a;
                self.a = ror(self, v);
                let r = self.a;
                self.nz(r)
            }
            0x06 => rmw!(self.a_zp(), asl),
            0x16 => rmw!(self.a_zpi(x), asl),
            0x0E => rmw!(self.a_abs(), asl),
            0x1E => rmw!(self.a_absi(x, true), asl),
            0x46 => rmw!(self.a_zp(), lsr),
            0x56 => rmw!(self.a_zpi(x), lsr),
            0x4E => rmw!(self.a_abs(), lsr),
            0x5E => rmw!(self.a_absi(x, true), lsr),
            0x26 => rmw!(self.a_zp(), rol),
            0x36 => rmw!(self.a_zpi(x), rol),
            0x2E => rmw!(self.a_abs(), rol),
            0x3E => rmw!(self.a_absi(x, true), rol),
            0x66 => rmw!(self.a_zp(), ror),
            0x76 => rmw!(self.a_zpi(x), ror),
            0x6E => rmw!(self.a_abs(), ror),
            0x7E => rmw!(self.a_absi(x, true), ror),
            0xE6 => rmw!(self.a_zp(), inc),
            0xF6 => rmw!(self.a_zpi(x), inc),
            0xEE => rmw!(self.a_abs(), inc),
            0xFE => rmw!(self.a_absi(x, true), inc),
            0xC6 => rmw!(self.a_zp(), dec),
            0xD6 => rmw!(self.a_zpi(x), dec),
            0xCE => rmw!(self.a_abs(), dec),
            0xDE => rmw!(self.a_absi(x, true), dec),
            0xE8 => {
                self.rd(self.pc);
                self.x = x.wrapping_add(1);
                let r = self.x;
                self.nz(r)
            }
            0xC8 => {
                self.rd(self.pc);
                self.y = y.wrapping_add(1);
                let r = self.y;
                self.nz(r)
            }
            0xCA => {
                self.rd(self.pc);
                self.x = x.wrapping_sub(1);
                let r = self.x;
                self.nz(r)
            }
            0x88 => {
                self.rd(self.pc);
                self.y = y.wrapping_sub(1);
                let r = self.y;
                self.nz(r)
            }
            0xAA => {
                self.rd(self.pc);
                self.x = self.a;
                let r = self.x;
                self.nz(r)
            }
            0xA8 => {
                self.rd(self.pc);
                self.y = self.a;
                let r = self.y;
                self.nz(r)
            }
            0x8A => {
                self.rd(self.pc);
                self.a = x;
                self.nz(x)
            }
            0x98 => {
                self.rd(self.pc);
                self.a = y;
                self.nz(y)
            }
            0xBA => {
                self.rd(self.pc);
                self.x = self.s;
                let r = self.x;
                self.nz(r)
            }
            0x9A => {
                self.rd(self.pc);
                self.s = x;
            }
            0x18 => {
                self.rd(self.pc);
                self.fc = 0
            }
            0x38 => {
                self.rd(self.pc);
                self.fc = 1
            }
            0x58 => {
                self.rd(self.pc);
                self.fi = 0
            }
            0x78 => {
                self.rd(self.pc);
                self.fi = 1
            }
            0xB8 => {
                self.rd(self.pc);
                self.fv = 0
            }
            0xD8 => {
                self.rd(self.pc);
                self.fd = 0
            }
            0xF8 => {
                self.rd(self.pc);
                self.fd = 1
            }
            0xEA => {
                self.rd(self.pc);
            }
            0x48 => {
                self.rd(self.pc);
                let v = self.a;
                self.push(v)
            }
            0x08 => {
                self.rd(self.pc);
                let v = self.flags(1);
                self.push(v)
            }
            0x68 => {
                self.rd(self.pc);
                self.rd(0x100 | self.s as u16);
                self.a = self.pull();
                let r = self.a;
                self.nz(r)
            }
            0x28 => {
                self.rd(self.pc);
                self.rd(0x100 | self.s as u16);
                let p = self.pull();
                self.set_flags(p)
            }
            0x4C => self.pc = self.a_abs(),
            0x6C => {
                let a = self.a_abs();
                let l = self.rd(a) as u16;
                self.pc = l | (self.rd((a & 0xFF00) | (a.wrapping_add(1) & 0xFF)) as u16) << 8;
            }
            0x20 => {
                let l = self.imm() as u16;
                self.rd(0x100 | self.s as u16);
                let p = self.pc;
                self.push((p >> 8) as u8);
                self.push(p as u8);
                self.pc = l | (self.rd(p) as u16) << 8;
            }
            0x60 => {
                self.rd(self.pc);
                self.rd(0x100 | self.s as u16);
                let l = self.pull() as u16;
                let p = l | (self.pull() as u16) << 8;
                self.rd(p);
                self.pc = p.wrapping_add(1);
            }
            0x40 => {
                self.rd(self.pc);
                self.rd(0x100 | self.s as u16);
                let p = self.pull();
                self.set_flags(p);
                self.fi_now = self.fi;
                let l = self.pull() as u16;
                self.pc = l | (self.pull() as u16) << 8;
            }
            0x10 => self.branch(self.rn & 0x80 == 0),
            0x30 => self.branch(self.rn & 0x80 != 0),
            0x50 => self.branch(self.fv == 0),
            0x70 => self.branch(self.fv != 0),
            0x90 => self.branch(self.fc == 0),
            0xB0 => self.branch(self.fc != 0),
            0xD0 => self.branch(self.rz != 0),
            0xF0 => self.branch(self.rz == 0),
            0x00 => {
                self.rd(self.pc);
                self.pc = self.pc.wrapping_add(1);
                let p = self.pc;
                self.push((p >> 8) as u8);
                self.push(p as u8);
                let f = self.flags(1);
                self.push(f);
                self.fi = 1;
                let l = self.rd(0xFFFE) as u16;
                self.pc = l | (self.rd(0xFFFF) as u16) << 8;
                self.brk += 1;
            }
            _ => self.odd(op),
        }
    }

    /// The undocumented instructions, as the chip does them; those that stop it, and the few that depend on its temperature, do nothing.
    #[cold]
    #[inline(never)]
    fn odd(&mut self, op: u8) {
        let (row, store) = (op >> 5, op >> 5 == 4);
        let rmw = op & 3 == 3 && !matches!(row, 4 | 5);
        let i = if matches!(row, 4 | 5) && op & 3 == 3 { self.y } else { self.x };
        if op & 3 != 3 || row != 5 && row != 4 && op != 0xCB {
            self.illegal += 1; // (LAX, SAX and AXS are used on purpose)
        }
        let a = match op & 0x1F {
            0x03 => self.a_inx(),
            0x04 | 0x07 => self.a_zp(),
            0x0C | 0x0F => self.a_abs(),
            0x13 if !store => self.a_iny(rmw),
            0x14 | 0x17 => self.a_zpi(i),
            0x1B if rmw => {
                let y = self.y;
                self.a_absi(y, true)
            }
            0x1C | 0x1F if !store => self.a_absi(i, rmw),
            0x0B | 0x00 | 0x09 => pcimm(self),
            0x02 if row >= 4 => pcimm(self),
            _ => {
                self.rd(self.pc);
                return;
            }
        };
        if store && op & 3 == 3 && op & 0x1F != 0x0B {
            let v = self.a & self.x;
            return self.wr(a, v);
        }
        let v = self.rd(a);
        if rmw && op & 0x1F != 0x0B {
            self.wr(a, v);
            let c = self.fc;
            let w = match row {
                0 | 1 => v << 1 | c & row,
                2 => v >> 1,
                3 => v >> 1 | c << 7,
                6 => v.wrapping_sub(1),
                _ => v.wrapping_add(1),
            };
            match row {
                0 | 1 => self.fc = v >> 7,
                2 | 3 => self.fc = v & 1,
                _ => {}
            }
            self.wr(a, w);
            match row {
                0 => self.a |= w,
                1 => self.a &= w,
                2 => self.a ^= w,
                3 => return self.adc(w),
                6 => return self.cmp(self.a, w),
                _ => return self.adc(!w),
            }
            return self.nz(self.a);
        }
        match op {
            0xA3 | 0xA7 | 0xAF | 0xB3 | 0xB7 | 0xBF => {
                (self.a, self.x) = (v, v);
                self.nz(v)
            }
            0x0B | 0x2B | 0x4B | 0x6B => {
                self.a &= v;
                let (a, c) = (self.a, self.fc);
                match row {
                    0 | 1 => self.fc = a >> 7,
                    2 => (self.a, self.fc) = (a >> 1, a & 1),
                    _ => {
                        self.a = a >> 1 | c << 7;
                        // (NesHawk leaves N as it was)
                        self.fc = self.a >> 6 & 1;
                        self.fv = (self.a >> 6 ^ self.a >> 5) & 1;
                    }
                }
                self.nz(self.a)
            }
            0xCB => {
                let t = self.a & self.x;
                self.fc = (t >= v) as u8;
                self.x = t.wrapping_sub(v);
                self.nz(self.x)
            }
            0xEB => self.adc(!v),
            _ => {}
        }
    }
}

/// where the byte after the opcode is
fn pcimm(n: &mut Nes) -> u16 {
    n.pc = n.pc.wrapping_add(1);
    n.pc.wrapping_sub(1)
}

#[inline(always)]
fn pali(a: u16) -> usize {
    let i = a as usize & 0x1F;
    if i & 0x13 == 0x10 {
        i & 0x0F
    } else {
        i
    }
}
