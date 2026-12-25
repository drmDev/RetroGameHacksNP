//! One frame of the game's work while time stands still: nobody is ever late, no interrupt comes that isn't called here. Two versions of a game
//! that do the same must have the same RAM, sprites and writes to the chips after it.
use crate::code::{place, show};
use crate::game::game;
use crate::nes::*;
use crate::sim::Sim;
use std::sync::Arc;

pub struct Rng(pub u64);
impl Rng {
    pub fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    pub fn below(&mut self, n: usize) -> usize {
        (self.next() >> 16) as usize % n
    }
}

pub fn hash(s: &str) -> u64 {
    s.bytes().fold(0xCBF29CE484222325, |h, b| (h ^ b as u64).wrapping_mul(0x100000001B3))
}

/// everything that the game can notice
pub fn copy(d: &mut Nes, s: &Nes) {
    (d.a, d.x, d.y, d.s, d.pc) = (s.a, s.x, s.y, s.s, s.pc);
    (d.rn, d.rz, d.fc, d.fv, d.fi, d.fi_now, d.fd) = (s.rn, s.rz, s.fc, s.fv, s.fi, s.fi_now, s.fd);
    (d.ram, d.wram, d.wram_used) = (s.ram, s.wram, s.wram_used);
    (d.cmd, d.regs, d.mirror, d.irq_en, d.irq_latch) = (s.cmd, s.regs, s.mirror, s.irq_en, s.irq_latch);
    (d.ctrl, d.mask, d.status, d.v, d.t, d.fx, d.w, d.vbuf) = (s.ctrl, s.mask, s.status, s.v, s.t, s.fx, s.w, s.vbuf);
    (d.ciram, d.pal, d.oam_page) = (s.ciram, s.pal, s.oam_page);
    d.cram.clone_from(&s.cram);
    (d.pads, d.strobe, d.padi) = (s.pads, s.strobe, s.padi);
    (d.irq, d.need_nmi, d.nmi_pend, d.branch_hack, d.no_poll) = (false, false, 0, false, false);
    d.map();
}

/// a copy in which time stands still, with this ROM
pub fn machine(rom: &Arc<Rom>, s: &Nes) -> Nes {
    let mut m = Nes::new(rom.clone());
    m.render = false;
    m.set_freeze(true);
    copy(&mut m, s);
    (m.log_apu, m.log_ppu) = (true, true);
    m
}

/// the first moment of a recording in which the CPU waits
pub fn first(rom: &Arc<Rom>, s: &Sim) -> Option<Nes> {
    let mut n = s.nes(rom.clone())?;
    n.render = false;
    n.pads = s.input.first().copied().unwrap_or_default();
    settled(&mut n, 2_000_000, |_| None).is_ok().then_some(n)
}

/// how many instructions in a row in the wait loop mean that the CPU stays there
const STAY: u32 = 40;

/// Runs until the CPU waits and stays in its loop; `done` = when it got there. Err: what it does instead after so many instructions, or what
/// `odd` says about the machine before one of them.
pub fn settled(m: &mut Nes, most: usize, mut odd: impl FnMut(&Nes) -> Option<String>) -> Result<(), String> {
    let mut stay = 0;
    for _ in 0..most {
        if game().waits(m.pc) {
            if stay == 0 {
                m.done = m.now();
            }
            stay += 1;
            if stay > STAY {
                return Ok(());
            }
        } else {
            stay = 0;
        }
        if let Some(w) = odd(m) {
            return Err(w);
        }
        m.step();
    }
    Err(format!("{}, no end after {} instructions (if it waits there: into the `wait` line)", show(place(m, m.pc)), most))
}

/// Follows the game in real time. A frame of its work begins with the NMI that finds the CPU waiting and ends when it waits again. A picture
/// whose NMI comes before that, or that has none because the game switches the NMI off while it works, is late: the game has lost a frame.
#[derive(Default)]
pub struct Pass {
    pub busy: bool,
    pub since: u64,
    pub late: u32,   // pictures that came too early in this one
    pub nested: u64, // the time that these took
    ints: Vec<(u16, u8, bool, u64)>, // interrupts that are being served: where, S, a late NMI?, since
    stay: u32,
    end: u64,
    vblank: bool,
    came: bool, // the NMI, in this vblank
}
#[derive(Default)]
pub struct Seen {
    pub int: bool,         // this step was an interrupt's
    pub end: Option<u64>,  // the frame's work is done: its cycles, without the late NMIs
    pub nmi: Option<bool>, // the NMI came; true: late
    pub pic: Option<bool>, // the next picture was due; true: late
}
impl Pass {
    pub fn step(&mut self, n: &mut Nes) -> Seen {
        let (mut r, t, s) = (Seen::default(), n.now(), n.s);
        if game().waits(n.pc) {
            if self.stay == 0 {
                self.end = t;
            }
            self.stay += 1;
            if self.busy && self.stay > STAY {
                self.busy = false;
                r.end = Some(self.end - self.since - self.nested);
            }
        } else if !self.ints.last().is_some_and(|x| game().waits(x.0)) {
            self.stay = 0;
        }
        n.step();
        while let Some(&(_, sp, late, t0)) = self.ints.last() {
            if n.s < sp {
                break;
            }
            self.ints.pop();
            if late {
                self.nested += n.now() - t0;
            }
        }
        if n.took > 0 {
            r.int = true;
            let nmi = n.took == 1;
            n.took = 0;
            let mut late = false;
            if nmi {
                let done = game().busy.is_some_and(|a| n.ram[a] == 0);
                if self.busy && (self.stay > 0 || done) {
                    // (it has only just begun to wait, or was on its way there)
                    self.busy = false;
                    r.end = Some(if self.stay > 0 { self.end } else { t } - self.since - self.nested);
                }
                late = self.busy;
                (r.nmi, r.pic, self.came) = (Some(late), Some(late), true);
                if late {
                    self.late += 1;
                } else {
                    (self.busy, self.since, self.late, self.nested, self.stay) = (true, t, 0, 0, 0);
                }
            }
            self.ints.push((n.ipc, s, late, t));
        }
        if (241..261).contains(&n.scan) {
            self.vblank = true;
        } else if std::mem::take(&mut self.vblank) && !std::mem::take(&mut self.came) {
            r.pic = Some(self.busy);
            self.late += self.busy as u32;
        }
        r
    }
}

/// the CPU goes to an interrupt's code, as if it came before the next instruction
pub fn interrupt(m: &mut Nes, vector: u16) {
    let p = m.flags(0);
    for v in [(m.pc >> 8) as u8, m.pc as u8, p] {
        m.ram[0x100 + m.s as usize] = v;
        m.s = m.s.wrapping_sub(1);
    }
    m.min_s = m.min_s.min(m.s);
    (m.fi, m.fi_now) = (1, 1);
    (m.no_poll, m.branch_hack) = (false, false);
    m.pc = m.peek(vector) as u16 | (m.peek(vector + 1) as u16) << 8;
}
pub const NMI: u16 = 0xFFFA;
pub const IRQ: u16 = 0xFFFE;

/// the next picture begins: pads, random numbers (r), the NMI
pub fn begin(m: &mut Nes, pads: [u8; 2], r: u64) {
    m.pads = pads;
    for (i, a) in game().random.iter().enumerate() {
        m.ram[*a] = (r >> (8 * i)) as u8;
    }
    m.dmc_len = (r >> 60 & 1) as u16; // a sample plays, or not ($4015)
    m.apu.clear();
    m.ppuw.clear();
    m.status |= 0x80;
    if m.ctrl & 0x80 != 0 {
        interrupt(m, NMI);
    }
}

/// how many instructions it has run that can't be meant
pub fn wild(m: &Nes) -> u32 {
    m.illegal + if game().brk { 0 } else { m.brk }
}

/// one frame's work; Err: it didn't end, or ran into data
pub fn go(m: &mut Nes, pads: [u8; 2], r: u64) -> Result<(), String> {
    begin(m, pads, r);
    let i = wild(m);
    settled(m, 200_000, |m| (wild(m) != i).then(|| format!("illegal instruction before {}", show(place(m, m.pc)))))
}

/// The interrupts at certain lines of the picture (MMC3), which never come by themselves here: one after the other, behind the frame's work.
/// Some games wait for something that they do.
pub fn irqs(m: &mut Nes) {
    if m.rom.mapper != 4 {
        return;
    }
    for _ in 0..240 {
        if !m.irq_en || m.fi != 0 {
            break;
        }
        let at = (m.pc, m.s);
        interrupt(m, IRQ);
        for _ in 0..20000 {
            m.step();
            if (m.pc, m.s) == at {
                break;
            }
        }
    }
}

/// what differs after a frame: d(name, old, new)
pub fn compare(a: &Nes, b: &Nes, ign: &[bool; 0x800], mut d: impl FnMut(String, u8, u8)) {
    let page = a.oam_page as usize;
    for i in 0..0x800usize {
        let (x, y) = (a.ram[i], b.ram[i]);
        if x == y || ign[i] || (0x100..=0x100 + a.s as usize).contains(&i) {
            continue;
        }
        if i >> 8 == page && a.ram[i & 0x7FC] >= 0xEF && b.ram[i & 0x7FC] >= 0xEF {
            continue; // both hidden
        }
        d(if i >> 8 == page { "sprites".into() } else { format!("${:04X}", i) }, x, y);
    }
    for (what, same) in [
        ("stack pointer", a.s == b.s),
        ("picture chip", a.ppuw == b.ppuw),
        ("sound chip", a.apu == b.apu),
        ("tile banks", a.chr_map == b.chr_map && a.mirror == b.mirror),
        ("cartridge RAM", a.wram == b.wram),
    ] {
        if !same {
            d(what.into(), 0, 0);
        }
    }
}
