//! How often the game is late, and where its time goes, on recorded play with the machine's real timing.
use crate::code::*;
use crate::frame::*;
use crate::game::game;
use crate::nes::*;
use crate::sim::*;
use crate::{env, par};
use std::collections::BTreeMap;
use std::sync::Arc;

/// `verify <rom> <sims>`: the ROM of the recording must have the same RAM as BizHawk had, up to the end
pub fn verify(rom: &Arc<Rom>, sims: &[String]) {
    let res = par(sims, |f| {
        let s = Sim::load(f);
        let Some(mut n) = s.nes(rom.clone()) else { return (s.name, 0, s.hashes.len(), Some(0), 0) };
        n.render = false;
        n.snap = true;
        let (mut good, mut bad, mut h) = (0, None, s.hashes.iter().peekable());
        for (i, p) in s.input.iter().enumerate() {
            n.pads = *p;
            let fr = n.frame;
            while n.frame == fr {
                n.step();
            }
            if let Some((_, x)) = h.next_if(|x| x.0 == i + 1) {
                if sha256(&n.ram_at) == *x {
                    good += 1;
                } else {
                    bad = bad.or(Some(i + 1));
                }
            }
        }
        (s.name, good, s.hashes.len(), bad, wild(&n))
    });
    for (n, good, all, bad, ill) in &res {
        match bad {
            Some(0) => println!("  {}: can't start there, the CPU isn't in the wait loop", n),
            Some(b) => println!("  {}: {} of {} hashes equal, the first other one at frame {}, illegal instructions {}", n, good, all, b, ill),
            None => {}
        }
    }
    println!("{} of {} segments like BizHawk to the end, {} of {} hashes equal", res.iter().filter(|x| x.3.is_none()).count(), res.len(), res.iter().map(|x| x.1).sum::<usize>(), res.iter().map(|x| x.2).sum::<usize>());
}

/// how many pictures were shown in play and which of them came too early for the game; the cycles of each frame's work
#[derive(Default, Clone)]
pub struct Late {
    shown: u64,
    lost: u64,
    second: Vec<bool>,
    seconds: Vec<u32>, // frames in time in each second
    work: Vec<u32>,
}
impl Late {
    /// looks at one step
    pub fn see(&mut self, e: &Seen, p: &Pass, play: bool) {
        if let (Some(w), true) = (e.end, play) {
            self.work.push(w as u32);
        }
        if let (Some(late), true) = (e.pic, play) {
            let lost = late && p.late >= game().every;
            self.shown += 1;
            self.lost += lost as u64;
            self.second.push(lost);
            if self.second.len() == 60 {
                self.seconds.push(self.second.drain(..).filter(|x| !x).count() as u32);
            }
        }
    }
    pub fn join(&mut self, o: &Late) {
        self.shown += o.shown;
        self.lost += o.lost;
        self.seconds.extend(&o.seconds);
        self.work.extend(&o.work);
    }
    pub fn any(&self) -> bool {
        self.shown > 0
    }
    pub fn line(&self) -> String {
        format!("{} of {} frames lost ({:.3}%), worst second {} of 60, most work {}", self.lost, self.shown, 100.0 * self.lost as f64 / self.shown.max(1) as f64, self.seconds.iter().min().unwrap_or(&60), self.work.iter().max().unwrap_or(&0))
    }
    pub fn print(&self) {
        println!("in play: {}", self.line());
        let all = self.work.len().max(1) as f64;
        println!("  work of a frame, average {:.0} cycles (a picture takes 29781):", self.work.iter().map(|x| *x as f64).sum::<f64>() / all);
        let mut a = 0;
        for l in [15000, 20000, 24000, 27000, 29000, 29780, 33000, 38000, 45000, 59561, u32::MAX] {
            let k = self.work.iter().filter(|w| (a..l).contains(*w)).count();
            if k > 0 {
                println!("    {:>5} to {:>5}: {:7} {:6.2}%", a, if l == u32::MAX { "...".into() } else { l.to_string() }, k, 100.0 * k as f64 / all);
            }
            a = l;
        }
        let n = |r: std::ops::RangeInclusive<u32>| self.seconds.iter().filter(|x| r.contains(x)).count();
        println!("  seconds by frames in time: 60: {}, 58-59: {}, 55-57: {}, 50-54: {}, 40-49: {}, below 40: {}", n(60..=60), n(58..=59), n(55..=57), n(50..=54), n(40..=49), n(0..=39));
    }
}

/// plays a recording in real time; f looks at every step: (machine, pass, what happened, opcode, S and time before it)
fn replay(rom: &Arc<Rom>, s: &Sim, mut f: impl FnMut(&Nes, &Pass, &Seen, u8, u8, u64)) -> Option<Nes> {
    let mut n = s.nes(rom.clone())?;
    n.render = false;
    let mut p = Pass::default();
    for x in s.input.iter() {
        n.pads = *x;
        let fr = n.frame;
        while n.frame == fr {
            let (op, sp, t) = (n.peek(n.pc), n.s, n.now());
            let e = p.step(&mut n);
            f(&n, &p, &e, op, sp, t);
        }
    }
    Some(n)
}

/// `bench <rom> <sims>`: lost frames, the worst seconds, how long the frames' work takes. LIST=1: every lost frame.
pub fn bench(rom: &Arc<Rom>, sims: &[String]) {
    let list = env("LIST", 0) > 0;
    let res = par(sims, |f| {
        let s = Sim::load(f);
        let (mut l, mut out, mut odd) = (Late::default(), vec![], None);
        let n = replay(rom, &s, |n, p, e, _, _, _| {
            if odd.is_none() && wild(n) > 0 {
                odd = Some(format!(", the first at {} in {} frame {}", show(place(n, n.ipc)), s.name, n.frame));
            }
            if e.pic.is_some() || e.end.is_some() {
                let play = game().playing(n);
                l.see(e, p, play);
                if list && play && e.pic == Some(true) {
                    out.push(format!("  {} frame {}: late in {}, {}", s.name, n.frame, show(place(n, n.ipc)), game().shown(&n.ram)));
                }
            }
        });
        (s.name, l, out, n.map(|n| (n.min_s, wild(&n))), odd)
    });
    let mut all = Late::default();
    for r in &res {
        all.join(&r.1);
        r.2.iter().for_each(|x| println!("{}", x));
        if r.3.is_none() {
            println!("  {}: can't start there, the CPU isn't in the wait loop", r.0);
        }
    }
    all.print();
    let ill = res.iter().flat_map(|x| x.3).map(|x| x.1).sum::<u32>();
    println!("  lowest stack pointer {:02X}, illegal instructions {}{}", res.iter().flat_map(|x| x.3).map(|x| x.0).min().unwrap_or(0xFF), ill, res.iter().find_map(|x| x.4.as_deref()).unwrap_or(""));
    let mut l: Vec<_> = res.iter().filter(|x| x.1.lost > 0).collect();
    l.sort_by(|a, b| (b.1.lost * a.1.shown).cmp(&(a.1.lost * b.1.shown)));
    println!("  the slowest recordings:");
    l.iter().take(env("TOP", 12)).for_each(|x| println!("    {}: {}", x.0, x.1.line()));
}

/// the frames to look at: late ones, or with OVER=n those whose work takes more than n cycles
fn heavy(work: u64, p: &Pass) -> bool {
    match env("OVER", 0) as u64 {
        0 => p.late >= game().every,
        n => work > n,
    }
}

/// `prof <rom> <sims>`: cycles per frame of each routine in heavy frames (late ones, or OVER=cycles) and in the others. BY=incl sorts by the
/// cycles with everything that a routine calls, TOP=n lines.
pub fn prof(rom: &Arc<Rom>, sims: &[String]) {
    let res = par(sims, |f| {
        let (mut c, mut play, mut sum) = (Calls::default(), false, [(Costs::new(), 0u64), (Costs::new(), 0u64)]);
        replay(rom, &Sim::load(f), |n, p, e, op, s, t| {
            if let Some(w) = e.end {
                if play {
                    let x = &mut sum[heavy(w, p) as usize];
                    add(&mut x.0, &c.cost);
                    x.1 += 1;
                }
            }
            if e.nmi == Some(false) {
                c.restart(t);
                play = game().playing(n);
            }
            c.step(n, op, s, t, e.int);
        });
        sum
    });
    let mut sum = [(Costs::new(), 0u64), (Costs::new(), 0u64)];
    for r in &res {
        for i in 0..2 {
            add(&mut sum[i].0, &r[i].0);
            sum[i].1 += r[i].1;
        }
    }
    let [(o, no), (h, nh)] = sum;
    println!("{} heavy frames, {} others; cycles per frame, heavy | others", nh, no);
    println!("routine     own   %own  with calls  calls |   own  with calls  calls");
    let by = std::env::var("BY").is_ok_and(|x| x == "incl");
    let mut v: Vec<_> = h.iter().collect();
    v.sort_by_key(|x| (std::cmp::Reverse(if by { x.1.incl } else { x.1.own }), *x.0));
    let t: u64 = v.iter().map(|x| x.1.own).sum();
    let d = |a: u64, n: u64| a as f64 / n.max(1) as f64;
    println!("all      {:6.0}", d(t, nh));
    for (k, c) in v.iter().take(env("TOP", 60)) {
        let r = o.get(k).copied().unwrap_or_default();
        println!("{:8} {:6.0} {:5.1}% {:8.0} {:8.2} | {:6.0} {:8.0} {:8.2}", show(**k), d(c.own, nh), 100.0 * c.own as f64 / t.max(1) as f64, d(c.incl, nh), d(c.calls, nh), d(r.own, no), d(r.incl, no), d(r.calls, no));
    }
}

/// `hot <rom> [bank:from-to ...] <sims>`: the instructions that heavy frames run (as in `prof`; OVER=1: all frames in play): how often per
/// frame, cycles per frame, and how often a branch goes there
pub fn hot(rom: &Arc<Rom>, sims: &[String], ranges: &[(u32, u32)]) {
    let res = par(sims, |f| {
        let (mut cur, mut play, mut sum, mut k): (Vec<(u32, u32, bool)>, _, BTreeMap<u32, [u64; 3]>, _) = (vec![], false, BTreeMap::new(), 0u64);
        replay(rom, &Sim::load(f), |n, p, e, op, _, t| {
            if let Some(w) = e.end {
                if play && heavy(w, p) {
                    k += 1;
                    for (a, c, j) in &cur {
                        let x = sum.entry(*a).or_default();
                        *x = [x[0] + 1, x[1] + *c as u64, x[2] + *j as u64];
                    }
                }
                cur.clear();
            }
            if e.nmi == Some(false) {
                play = game().playing(n);
                cur.clear();
            }
            let at = place(n, n.ipc);
            if !e.int && play && (ranges.is_empty() || ranges.iter().any(|r| (r.0..=r.1).contains(&at))) {
                cur.push((at, (n.now() - t) as u32, op & 0x1F == 0x10 && n.pc != n.ipc.wrapping_add(2)));
            }
        });
        (sum, k)
    });
    let (mut sum, mut k): (BTreeMap<u32, [u64; 3]>, _) = (BTreeMap::new(), 0u64);
    for (m, c) in res {
        k += c;
        for (a, v) in m {
            let x = sum.entry(a).or_default();
            *x = [x[0] + v[0], x[1] + v[1], x[2] + v[2]];
        }
    }
    println!("{} heavy frames; place, times per frame, cycles per frame, instruction", k);
    let d = |a: u64| a as f64 / k.max(1) as f64;
    let mut last = 0;
    for (a, v) in sum {
        let i = (a >> 16) as usize * 0x2000 + (a & 0x1FFF) as usize;
        let t = if a >> 16 < 0xFE { text([0, 1, 2].map(|j| *rom.prg.get(i + j).unwrap_or(&0)), a as u16) } else { "?".into() };
        if a > last + 3 {
            println!();
        }
        last = a;
        println!("{:8} {:9.3} {:9.1}  {}{}", show(a), d(v[0]), d(v[1]), t, if t.starts_with('B') && t != "BRK" && !t.starts_with("BIT") { format!("  (goes there {:.0}%)", 100.0 * v[2] as f64 / v[0] as f64) } else { String::new() });
    }
}

/// what `wait` and `boot` press: Start and A now and then
fn taps(frame: u64) -> [u8; 2] {
    [if frame % 300 < 3 { 8 } else if frame % 300 > 296 { 1 } else { 0 }, 0]
}

/// `boot <rom>`: from power-on, with the same buttons as in `wait`, the RAM must be the same as BizHawk's after each of FRAMES=3000 frames.
/// If it is, the simulator can do all that this cartridge and this game need so far.
pub fn boot(rom: &Arc<Rom>) {
    let file = std::env::var("RAM").expect("RAM=<file>: what nesim/boot.lua has written");
    let log = std::fs::read(&file).unwrap_or_else(|e| panic!("{}: {}", file, e));
    let mut n = Nes::power_on(rom.clone());
    n.render = false;
    n.snap = true;
    let (all, mut stack) = (log.len() / 0x800, None);
    for (i, there) in log.chunks_exact(0x800).enumerate() {
        n.pads = taps(i as u64);
        while n.frame == i as u64 {
            n.step();
        }
        let d: Vec<usize> = (0..0x800).filter(|&a| n.ram_at[a] != there[a]).collect();
        // (in the stack: the CPU was at another instruction of the wait loop when the NMI came)
        if d.iter().any(|a| a >> 8 != 1) {
            println!("{} of {} frames like BizHawk, then {} bytes are different; the CPU is at {}", i, all, d.len(), show(place(&n, n.pc)));
            println!("  {}", d.iter().take(20).map(|&a| format!("${:04X}: {:02X}, there {:02X}", a, n.ram_at[a], there[a])).collect::<Vec<_>>().join(", "));
            return;
        }
        if !d.is_empty() && stack.is_none() {
            stack = Some(i);
            println!("  frame {}: only the stack is different: {}", i, d.iter().map(|&a| format!("${:04X}: {:02X}, there {:02X}", a, n.ram_at[a], there[a])).collect::<Vec<_>>().join(", "));
        }
    }
    println!("all {} frames like BizHawk", all);
}

/// `wait <rom>`: where the CPU is when the NMIs come: the loop in which the game waits for the next picture is at the top. From power-on,
/// Start and A pressed now and then, FRAMES=20000.
pub fn wait(rom: &Arc<Rom>) {
    let (mut n, mut t, all) = (Nes::power_on(rom.clone()), BTreeMap::<u32, u64>::new(), env("FRAMES", 20000) as u64);
    n.render = false;
    while n.frame < all {
        n.pads = taps(n.frame);
        n.step();
        if std::mem::take(&mut n.took) == 1 {
            *t.entry(place(&n, n.ipc)).or_default() += 1;
        }
    }
    let mut v: Vec<_> = t.into_iter().collect();
    let sum: u64 = v.iter().map(|x| x.1).sum();
    v.sort_by_key(|x| std::cmp::Reverse(x.1));
    println!("{} NMIs in {} pictures, illegal instructions {}, BRKs {}; the CPU was at", sum, all, n.illegal, n.brk);
    for (k, c) in v.iter().take(env("TOP", 20)) {
        let i = (k >> 16) as usize * 0x2000 + (k & 0x1FFF) as usize;
        println!("  {} {:6.2}%  {}", show(*k), 100.0 * *c as f64 / sum as f64, if k >> 16 < 0xFE { text([0, 1, 2].map(|j| *rom.prg.get(i + j).unwrap_or(&0)), *k as u16) } else { String::new() });
    }
}
