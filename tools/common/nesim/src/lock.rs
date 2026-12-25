//! Does the new ROM still do the same as the old one? Both run side by side while time stands still (nobody is ever late), with the same pads
//! and random numbers. After each frame of the game's work they must have the same RAM, sprites and writes to the picture and sound chips.
use crate::code::*;
use crate::frame::*;
use crate::game::{game, list, Kind};
use crate::nes::*;
use crate::sim::Sim;
use crate::{env, games, par};
use std::collections::BTreeMap;
use std::sync::Arc;

type Diff = Vec<(String, u8, u8)>; // name, old, new

/// What the old ROM can't do in normal play, only after `fuzz` has changed something: it runs or reads what isn't meant for it. The new ROM
/// needn't do the same then.
struct Odd {
    own: [bool; 0x800],
    new: Option<Arc<Rom>>, // if both have the same size
}

impl Odd {
    fn look(&self, m: &Nes) -> Option<String> {
        if !game().runs(m.pc) {
            return Some("no code there (or is it, in RAM? `runs` line)".into());
        }
        if let Some((a, true, _)) = operand(m) {
            if a < 0x2000 && self.own[a as usize & 0x7FF] {
                return Some(format!("reads ${:04X}, which only the new ROM uses", a));
            }
            if let (true, Some(new)) = (a >= 0x8000, &self.new) {
                let at = |a: u16| m.bank_at(a) * 0x2000 + (a & 0x1FFF) as usize;
                let (i, j) = (at(a), at(m.pc));
                if m.rom.prg[i] != new.prg[i] && m.rom.prg[j] == new.prg[j] {
                    return Some(format!("reads ${:04X}, which the new ROM has changed, but not this instruction", a));
                }
            }
        }
        games::impossible(m)
    }
}

pub struct Pair {
    pub a: Nes,
    pub b: Nes,
    ign: [bool; 0x800],
    odd: Option<Odd>, // (not for `poison`, which has the same ROM twice)
    pub cycles: [u64; 2], // of the last frame
}

impl Pair {
    pub fn new(ra: &Arc<Rom>, rb: &Arc<Rom>, n: &Nes) -> Pair {
        let odd = (!Arc::ptr_eq(ra, rb)).then(|| {
            let mut own = [false; 0x800];
            game().own.iter().for_each(|x| own[*x] = true);
            Odd { own, new: (ra.prg.len() == rb.prg.len()).then(|| rb.clone()) }
        });
        Pair { a: machine(ra, n), b: machine(rb, n), ign: game().ignored(), odd, cycles: [0; 2] }
    }

    pub fn copy(&mut self, o: &Pair) {
        copy(&mut self.a, &o.a);
        copy(&mut self.b, &o.b);
    }

    /// One frame of both. Err: the old ROM got into something that can't be. Ok: all that differs.
    pub fn frame(&mut self, pads: [u8; 2], r: u64) -> Result<Diff, String> {
        let t = [self.a.now(), self.b.now()];
        begin(&mut self.a, pads, r);
        let (i, odd) = (wild(&self.a), &self.odd);
        settled(&mut self.a, 200_000, |m| {
            let w = if wild(m) != i { Some("illegal instruction before it".into()) } else { odd.as_ref().and_then(|x| x.look(m)) };
            w.map(|w| format!("{}: {}", show(place(m, m.pc)), w))
        })?;
        let ok = go(&mut self.b, pads, r);
        self.cycles = [self.a.done - t[0], self.b.done - t[1]];
        let mut d = vec![];
        if let Err(w) = ok {
            d.push((format!("the new ROM ran into data, {}", w), 0, 0));
        }
        compare(&self.a, &self.b, &self.ign, |k, x, y| d.push((k, x, y)));
        Ok(d)
    }

    pub fn irqs(&mut self) {
        irqs(&mut self.a);
        irqs(&mut self.b);
    }

    /// FLOW=<file>: every instruction of a frame, both ROMs (<file>.old, <file>.new); the pair is as it was before the frame
    fn flow(&mut self, pads: [u8; 2], r: u64) {
        let Ok(f) = std::env::var("FLOW") else { return };
        for (m, k) in [(&mut self.a, "old"), (&mut self.b, "new")] {
            std::fs::write(format!("{}.{}", f, k), flow(m, pads, r)).unwrap();
        }
    }
}

/// every instruction of a frame
pub fn flow(m: &mut Nes, pads: [u8; 2], r: u64) -> String {
    let (t, mut o) = (m.now(), String::new());
    begin(m, pads, r);
    let end = settled(m, 200_000, |m| {
        o += &format!("{:6} {} {:14} A {:02X} X {:02X} Y {:02X} S {:02X} C {}\n", m.now() - t, show(place(m, m.pc)), text([0, 1, 2].map(|i| m.peek(m.pc.wrapping_add(i))), m.pc), m.a, m.x, m.y, m.s, m.fc);
        None
    });
    o + &end.err().unwrap_or_default()
}

/// what the frames cost in both ROMs (the CPU's work: the picture's interrupts and the sprite transfer are not in it)
#[derive(Default)]
pub struct Times {
    n: u64,
    sum: [u64; 2],
    over: [[u64; 2]; 5],
    slower: [u64; 2], // all, and those that take more than 24000 now
    worst: [(i64, String); 2],
}
const OVER: [u64; 5] = [20000, 24000, 27000, 30000, 35000];
impl Times {
    pub fn add(&mut self, c: [u64; 2], at: impl Fn() -> String) {
        self.n += 1;
        for i in 0..2 {
            self.sum[i] += c[i];
            for (o, l) in self.over.iter_mut().zip(OVER) {
                o[i] += (c[i] > l) as u64;
            }
        }
        let d = c[1] as i64 - c[0] as i64;
        for i in 0..if c[1] > 24000 { 2 } else { 1 } {
            self.slower[i] += (d > 0) as u64;
            if self.worst[i].1.is_empty() || d > self.worst[i].0 {
                self.worst[i] = (d, at());
            }
        }
    }
    pub fn join(&mut self, t: Times) {
        self.n += t.n;
        for (i, w) in t.worst.into_iter().enumerate() {
            self.slower[i] += t.slower[i];
            if self.worst[i].1.is_empty() || !w.1.is_empty() && w.0 > self.worst[i].0 {
                self.worst[i] = w;
            }
            self.sum[i] += t.sum[i];
            for (o, x) in self.over.iter_mut().zip(t.over) {
                o[i] += x[i];
            }
        }
    }
    pub fn print(&self) {
        let m = |i: usize| self.sum[i] as f64 / self.n.max(1) as f64;
        println!("  in play: {} frames, cycles of CPU work {:.0} -> {:.0}", self.n, m(0), m(1));
        println!("  frames above {}", OVER.iter().zip(self.over).map(|(l, o)| format!("{}: {} -> {}", l, o[0], o[1])).collect::<Vec<_>>().join(", "));
        for (i, t) in ["slower than before", "slower, and more than 24000 now"].iter().enumerate() {
            println!("  {}: {} frames{}", t, self.slower[i], if self.slower[i] > 0 { format!(", at most by {} ({})", self.worst[i].0, self.worst[i].1) } else { String::new() });
        }
    }
}

/// "$04B0 01 -> 02, $04B1 ..."
fn list_of(d: &Diff) -> String {
    let l: Vec<String> = d.iter().take(8).map(|(k, x, y)| if k.starts_with('$') { format!("{} {:02X} -> {:02X}", k, x, y) } else { k.clone() }).collect();
    l.join(", ") + if d.len() > 8 { " ..." } else { "" }
}

/// why a recording was not compared up to its end
enum Stop {
    Different(String),
    Old(String), // the old ROM does something that the comparison can't follow
}

/// one recording in both ROMs, up to the first difference: the frames, what stopped it, what they cost
fn side_by_side(ra: &Arc<Rom>, rb: &Arc<Rom>, s: &Sim) -> (u64, Option<Stop>, Times) {
    let (mut frames, mut times) = (0u64, Times::default());
    let Some(n) = first(ra, s) else { return (0, Some(Stop::Old(format!("{}: can't start there", s.name))), times) };
    let (mut p, mut before, mut r) = (Pair::new(ra, rb, &n), Pair::new(ra, rb, &n), Rng(hash(&s.name)));
    for (i, x) in s.input.iter().enumerate() {
        let y = r.next();
        before.copy(&p);
        match p.frame(*x, y) {
            Err(w) => return (frames, Some(Stop::Old(format!("{} frame {}, {}: at {}", s.name, i, game().shown(&p.a.ram), w))), times),
            Ok(d) if !d.is_empty() => {
                before.flow(*x, y);
                return (frames, Some(Stop::Different(format!("{} frame {}, {}: {}", s.name, i, game().shown(&p.a.ram), list_of(&d)))), times);
            }
            _ => {}
        }
        frames += 1;
        if game().playing(&p.a) {
            times.add(p.cycles, || format!("{} frame {}", s.name, i));
        }
        p.irqs();
    }
    (frames, None, times)
}

/// `lock <old> <new> <sims>`: all recorded frames. FLOW=<file> with one recording: every instruction of the first frame that differs.
pub fn lock(ra: &Arc<Rom>, rb: &Arc<Rom>, sims: &[String]) {
    let res = par(sims, |f| side_by_side(ra, rb, &Sim::load(f)));
    let (mut frames, mut bad, mut old, mut times) = (0, vec![], vec![], Times::default());
    for (f, d, t) in res {
        frames += f;
        match d {
            Some(Stop::Different(x)) => bad.push(x),
            Some(Stop::Old(x)) => old.push(x),
            None => {}
        }
        times.join(t);
    }
    println!("side by side: {} frames, {} of {} recordings with a difference", frames, bad.len(), sims.len());
    bad.iter().take(env("TOP", 30)).for_each(|x| println!("  {}", x));
    if !old.is_empty() {
        println!("  {} recordings only up to a place where the old ROM itself can't be followed:", old.len());
        old.iter().take(env("TOP", 30)).for_each(|x| println!("    {}", x));
    }
    times.print();
}

/// `mutate <old> <new> <sims>`: would the tests notice a mistake? N=40 times (SEED=n: other ones) a random bit is changed in an instruction
/// that only the new ROM has and that the recordings run. `lock` or `fuzz` must find a difference. If neither does, the bit doesn't matter
/// there, or both have a gap: look at it.
pub fn mutate(ra: &Arc<Rom>, rb: &Arc<Rom>, sims: &[String]) {
    // which of the new instructions does each recording run?
    let new = |o: usize| ra.prg.get(o) != rb.prg.get(o);
    let runs = par(sims, |f| {
        let (s, mut seen) = (Sim::load(f), BTreeMap::<usize, u64>::new());
        let Some(n) = first(rb, &s) else { return seen };
        let (mut m, mut r) = (machine(rb, &n), Rng(hash(&s.name)));
        for p in &s.input {
            begin(&mut m, *p, r.next());
            let ok = settled(&mut m, 200_000, |m| {
                if m.pc >= 0x8000 && !game().waits(m.pc) {
                    let o = m.bank_at(m.pc) * 0x2000 + (m.pc & 0x1FFF) as usize;
                    if (0..length(m.peek(m.pc)) as usize).any(|i| new(o + i)) {
                        *seen.entry(o).or_default() += 1;
                    }
                }
                None
            });
            if ok.is_err() {
                break;
            }
            irqs(&mut m);
        }
        seen
    });
    let mut all: BTreeMap<usize, Vec<(u64, usize)>> = BTreeMap::new(); // instruction -> how often it runs, in which recording
    for (i, r) in runs.iter().enumerate() {
        r.iter().for_each(|(o, n)| all.entry(*o).or_default().push((*n, i)));
    }
    let all: Vec<_> = all.into_iter().collect();
    println!("{} instructions of the new ROM run in the recordings", all.len());
    if all.is_empty() {
        return;
    }
    let (mut r, pool) = (Rng(env("SEED", 0) as u64), collect(ra, sims));
    let tries: Vec<_> = (0..env("N", 40)).map(|_| (r.below(all.len()), r.next())).collect();
    let res = par(&tries, |&(k, x)| {
        let (o, l) = &all[k];
        let mut rom = Rom { prg: rb.prg.clone(), chr: rb.chr.clone(), mapper: rb.mapper, vertical: rb.vertical };
        let code = |p: &[u8]| text([0, 1, 2].map(|i| *p.get(o + i).unwrap_or(&0)), 0x8000 | (o & 0x1FFF) as u16);
        // (RAM is there four times: $0A13 is $0213)
        let (i, mut bit) = (x as usize % length(rom.prg[*o]) as usize, x >> 32 & 7);
        if i == 2 && rom.prg[o + 2] < 0x20 && matches!(bit, 3 | 4) {
            bit -= 3;
        }
        let was = code(&rom.prg);
        rom.prg[o + i] ^= 1 << bit;
        let (now, rom) = (code(&rom.prg), Arc::new(rom));
        let mut l = l.clone();
        l.sort_by_key(|x| std::cmp::Reverse(x.0));
        let l: Vec<(u64, Sim)> = l.into_iter().map(|(n, i)| (n, Sim::load(&sims[i]))).collect();
        let lock = || l.iter().find_map(|(_, s)| match side_by_side(ra, &rom, s).1 {
            Some(Stop::Different(d)) => Some(d),
            _ => None,
        });
        let fuzz = || (0..4u64).find_map(|k| {
            let g = Games { every: 60, n: 2, len: 20, seed: k, crowd: k & 1 != 0, only: None };
            l.iter().take(10).find_map(|(_, s)| side_games(ra, &rom, s, &pool, &g, true).bad.pop()).map(|x| x.1)
        });
        let (kind, what) = match lock() {
            Some(d) => (0, d),
            None => match fuzz() {
                Some(d) => (1, format!("only with random changes: {}", d)),
                None => (2, format!("NOT NOTICED in the {} recordings that run it, {} times", l.len(), l.iter().map(|x| x.0).sum::<u64>())),
            },
        };
        (kind, format!("  {:02X}:{:04X} {} -> {}: {}", o >> 13, o & 0x1FFF, was, now, what))
    });
    res.iter().for_each(|x| println!("{}", x.1));
    let n = |k: i32| res.iter().filter(|x| x.0 == k).count();
    println!("{} mistakes: {} noticed by `lock`, {} more by `fuzz`, {} not noticed", res.len(), n(0), n(1), n(2));
}

/// `poison <rom> <sims>`: are the `ignore` bytes really leftovers? The same ROM twice; in the second one these bytes get random values after
/// each frame. Whatever differs then depends on one of them; its number is printed.
pub fn poison(rom: &Arc<Rom>, sims: &[String]) {
    let mix = |m: &mut Nes, r: u64, only: Option<usize>| {
        let mut q = Rng(r);
        for &i in &game().ignore {
            let v = q.next() as u8;
            if only.is_none_or(|x| x == i) {
                m.ram[i] = v;
            }
        }
    };
    let res = par(sims, |f| {
        let s = Sim::load(f);
        let Some(n) = first(rom, &s) else { return (0, vec![]) };
        let (mut p, mut before, mut r) = (Pair::new(rom, rom, &n), Pair::new(rom, rom, &n), Rng(hash(&s.name)));
        let mut out = vec![];
        for (i, x) in s.input.iter().enumerate() {
            let (y, z) = (r.next(), r.next());
            before.copy(&p);
            mix(&mut p.b, z, None);
            let d = p.frame(*x, y).unwrap_or_else(|w| vec![(w, 0, 0)]);
            if !d.is_empty() {
                let who: Vec<String> = game().ignore.iter().filter(|j| {
                    let mut t = Pair::new(rom, rom, &before.a);
                    mix(&mut t.b, z, Some(**j));
                    t.frame(*x, y).map_or(true, |d| !d.is_empty())
                }).map(|j| format!("${:04X}", j)).collect();
                out.push(format!("{} frame {}: because of {}: {}", s.name, i, if who.is_empty() { "several together".into() } else { who.join(" ") }, list_of(&d)));
                let a = p.a.clone();
                copy(&mut p.b, &a);
                if out.len() > 4 {
                    return (i, out);
                }
            }
            p.irqs();
        }
        (s.input.len(), out)
    });
    let bad: Vec<&String> = res.iter().flat_map(|x| &x.1).collect();
    println!("{} frames with random leftovers, {} differences", res.iter().map(|x| x.0).sum::<usize>(), bad.len());
    bad.iter().take(env("TOP", 30)).for_each(|x| println!("  {}", x));
}

/// changes the RAM; what was changed
fn change(ram: &mut [u8; 0x800], pool: &Pool, crowd: bool, r: &mut Rng) -> Vec<(usize, u8)> {
    let g = game();
    let mut out: Vec<(usize, u8)> = vec![];
    let mut set = |ram: &mut [u8; 0x800], a: usize, v: u8| {
        if ram[a] != v {
            ram[a] = v;
            out.push((a, v));
        }
    };
    // whole objects from other moments (crowd: in all places)
    for (k, p) in g.kinds.iter().zip(&pool.objects).filter(|x| !x.1.is_empty()) {
        let c = if k.always { r.below(4) / 2 } else if k.n >= 8 { r.below(k.n + 1) } else { r.below(k.n + 1) * (r.below(3) == 0) as usize };
        let all = crowd && !k.always;
        for j in 0..if all { k.n } else { c.min(k.n) } {
            let (i, rec) = (if all { j } else { r.below(k.n) }, &p[r.below(p.len())]);
            for (a, v) in k.at.iter().zip(rec) {
                set(ram, a + i, *v);
            }
        }
    }
    // single values of objects
    for _ in 0..r.below(12) * !g.kinds.is_empty() as usize {
        let x = r.below(g.kinds.len() + 2).saturating_sub(2); // (the first kind more often)
        let (k, p) = (&g.kinds[x], &pool.objects[x]);
        if p.is_empty() {
            continue;
        }
        let (i, j) = (r.below(k.n), r.below(k.at.len()));
        // preferably from an object of the same number
        let (num, a) = (k.at.iter().position(|x| *x == k.pairs[0][0]).unwrap(), k.at[j]);
        let Some(rec) = (0..200).map(|_| &p[r.below(p.len())]).find(|x| x[num] == ram[k.pairs[0][0] + i]) else { continue };
        if let Some(q) = k.pairs.iter().find(|q| q.contains(&a)) {
            for b in q {
                set(ram, b + i, rec[k.at.iter().position(|x| x == b).unwrap()]);
            }
            continue;
        }
        let old = ram[a + i];
        let v = match r.below(10) {
            0..=3 => rec[j],
            4..=6 => old.wrapping_add(r.below(17) as u8).wrapping_sub(8),
            7..=8 => old ^ 1 << r.below(8),
            _ => r.next() as u8,
        };
        set(ram, a + i, v);
    }
    // a game without `object` lines: any bytes, with what they had in other moments
    if g.kinds.is_empty() && !pool.moments.is_empty() {
        for _ in 0..1 + r.below(12) {
            let a = pool.may[r.below(pool.may.len())];
            set(ram, a, pool.moments[r.below(pool.moments.len())][a]);
        }
    }
    for &a in &g.small {
        if r.below(5) == 0 {
            set(ram, a, (r.below(9) as u8).wrapping_sub(4));
        }
    }
    for &a in &g.flag {
        if r.below(6) == 0 {
            set(ram, a, (ram[a] == 0) as u8);
        }
    }
    for &a in &g.any {
        set(ram, a, r.next() as u8);
    }
    out
}

/// what the recordings have to choose from
struct Pool {
    objects: Vec<Vec<Vec<u8>>>, // for each kind: the bytes of many objects
    moments: Vec<Box<[u8; 0x800]>>,
    may: Vec<usize>, // RAM that may be changed
}

fn collect(ra: &Arc<Rom>, sims: &[String]) -> Pool {
    let kinds: &[Kind] = &game().kinds;
    let found = par(sims, |f| {
        let s = Sim::load(f);
        let (mut o, mut m): (Vec<Vec<Vec<u8>>>, Vec<Box<[u8; 0x800]>>) = (vec![vec![]; kinds.len()], vec![]);
        let Some(n) = first(ra, &s) else { return (o, m) };
        let (mut a, mut r) = (machine(ra, &n), Rng(hash(&s.name)));
        for (i, p) in s.input.iter().enumerate() {
            if go(&mut a, *p, r.next()).is_err() {
                break;
            }
            if i % 23 == 0 && game().playing(&a) {
                if kinds.is_empty() {
                    m.push(Box::new(a.ram));
                }
                for (k, o) in kinds.iter().zip(&mut o) {
                    for j in (0..k.n).filter(|j| k.always || a.ram[k.pairs[0][0] + j] != 0) {
                        o.push(k.at.iter().map(|x| a.ram[x + j]).collect());
                    }
                }
            }
            irqs(&mut a);
        }
        (o, m)
    });
    let ign = game().ignored();
    let mut pool = Pool { objects: vec![vec![]; kinds.len()], moments: vec![], may: (0..0x800).filter(|a| !ign[*a] && a >> 8 != 1).collect() };
    for (o, m) in found {
        pool.objects.iter_mut().zip(o).for_each(|(p, x)| p.extend(x));
        pool.moments.extend(m);
    }
    pool.may.retain(|a| pool.moments.first().is_some_and(|x| pool.moments.iter().any(|y| y[*a] != x[*a])));
    pool
}

#[derive(Default)]
struct Side {
    frames: u64,
    played: u64,
    wild: u64, // ended by the old ROM
    times: Times,
    bad: Vec<(String, String)>, // the first byte that is different, the whole story
}

struct Games {
    every: u64,
    n: usize,
    len: usize,
    seed: u64,
    crowd: bool,
    only: Option<(String, usize, usize)>,
}

/// the side games that branch off one recording; `one`: up to the first difference
fn side_games(ra: &Arc<Rom>, rb: &Arc<Rom>, s: &Sim, pool: &Pool, g: &Games, one: bool) -> Side {
    let mut o = Side::default();
    if g.only.as_ref().is_some_and(|x| x.0 != s.name) {
        return o;
    }
    let Some(n) = first(ra, s) else { return o };
    let new = || Pair::new(ra, rb, &n);
    let (mut p, mut q, mut before, h) = (new(), new(), new(), hash(&s.name));
    let mut r = Rng(h);
    for (i, x) in s.input.iter().enumerate() {
        if p.frame(*x, r.next()).map_or(true, |d| !d.is_empty()) {
            break; // (`lock` shows this one)
        }
        p.irqs();
        if !game().playing(&p.a) || (i as u64 + h % g.every) % g.every != 0 {
            continue;
        }
        for k in 0..g.n {
            if g.only.as_ref().is_some_and(|x| (x.1, x.2) != (i, k)) {
                continue;
            }
            q.copy(&p);
            let mut t = Rng(h ^ (i as u64) << 20 ^ (k as u64) << 50 ^ g.seed << 56);
            let c = change(&mut q.a.ram, pool, g.crowd, &mut t);
            c.iter().for_each(|(a, v)| q.b.ram[*a] = *v);
            if g.only.is_some() {
                println!("changes: {}", c.iter().map(|(a, v)| format!("{:04X}={:02X}", a, v)).collect::<Vec<_>>().join(" "));
            }
            o.played += 1;
            for j in 0..g.len {
                let y = t.next();
                let pads = if y >> 40 & 3 == 0 { [(y >> 24) as u8, (y >> 32) as u8] } else { s.input[(i + j) % s.input.len()] };
                before.copy(&q);
                let at = || format!("ONLY={}:{}:{} step {}", s.name, i, k, j);
                match q.frame(pads, y) {
                    Err(w) => {
                        if g.only.is_some() {
                            println!("ended by the old ROM in step {}: {}", j, w);
                        }
                        o.wild += 1;
                        break;
                    }
                    Ok(d) if !d.is_empty() => {
                        before.flow(pads, y);
                        o.bad.push((d[0].0.clone(), format!("{}: {}", at(), list_of(&d))));
                        if one {
                            return o;
                        }
                        break;
                    }
                    _ => {}
                }
                o.frames += 1;
                if game().playing(&q.a) {
                    o.times.add(q.cycles, at);
                }
                q.irqs();
            }
        }
    }
    o
}

/// `fuzz <old> <new> <sims>`: like `lock`, but every EVERY=60 frames in play N=2 side games of LEN=20 frames branch off, in which both ROMs
/// get the same random changes. SEED=n: other ones. CROWD=1: as many objects as there can be. ONLY=<recording>:<frame>:<n>: this one, with
/// what is changed (and FLOW=<file>, as in `lock`).
pub fn fuzz(ra: &Arc<Rom>, rb: &Arc<Rom>, sims: &[String]) {
    let only = std::env::var("ONLY").ok().map(|x| {
        let v: Vec<String> = x.rsplitn(3, ':').map(|y| y.to_string()).collect();
        (v[2].clone(), v[1].parse::<usize>().unwrap(), v[0].parse::<usize>().unwrap())
    });
    let g = Games { every: env("EVERY", 60) as u64, n: env("N", 2), len: env("LEN", 20), seed: env("SEED", 0) as u64, crowd: env("CROWD", 0) > 0, only };
    let pool = collect(ra, sims);
    println!("to choose from: objects {:?}, moments {}", pool.objects.iter().map(|p| p.len()).collect::<Vec<_>>(), pool.moments.len());
    let mut bad: BTreeMap<String, (u32, String)> = BTreeMap::new();
    let mut sum = Side::default();
    for o in par(sims, |f| side_games(ra, rb, &Sim::load(f), &pool, &g, false)) {
        (sum.frames, sum.played, sum.wild) = (sum.frames + o.frames, sum.played + o.played, sum.wild + o.wild);
        sum.times.join(o.times);
        for (k, x) in o.bad {
            bad.entry(k).or_insert((0, x)).0 += 1;
        }
    }
    println!("random changes: {} frames in {} side games ({} ended by the old ROM), {} kinds of differences", sum.frames, sum.played, sum.wild, bad.len());
    bad.iter().take(env("TOP", 30)).for_each(|(k, (c, w))| println!("  {} ({} times): {}", k, c, w));
    sum.times.print();
}

/// "478-479=0-3F,80": addresses and the values that each of them may get
fn values(w: &str) -> (Vec<usize>, Vec<u8>) {
    let (a, v) = w.split_once('=').unwrap_or_else(|| panic!("what is '{}'? 478-479=0-3F,80 gives these bytes one of these values", w));
    (list(a), list(&v.replace(',', " ")).into_iter().map(|x| x as u8).collect())
}

/// `call <old> <new> 3E:9300 41E-43B=0 420=1-FF 478=0-FF ... <sims>`: one routine, called directly. Every EVERY=300 frames in play it is called
/// N=1000 times in both ROMs, each time with other random values in these bytes (from left to right: a later one wins; the rest of the RAM
/// is as in the recording), and must leave the same RAM and write the same to the chips. SEED=n: other ones. For what `lock` and `fuzz`
/// seldom come across: the edges of the picture, full tables, big numbers.
pub fn call(ra: &Arc<Rom>, rb: &Arc<Rom>, entry: u32, sets: &[&str], sims: &[String]) {
    let sets: Vec<_> = sets.iter().map(|w| values(w)).collect();
    let (every, n, seed) = (env("EVERY", 300) as u64, env("N", 1000), env("SEED", 0) as u64);
    // up to the routine's first instruction
    let reach = |m: &mut Nes, pads: [u8; 2], y: u64| {
        begin(m, pads, y);
        settled(m, 200_000, |m| (m.pc == entry as u16 && place(m, m.pc) == entry).then(String::new)).is_err_and(|w| w.is_empty())
    };
    // up to its end; None: there is none, or it does something that can't be
    let run = |m: &mut Nes, odd: Option<&Odd>| {
        let (s, t, i) = (m.s, m.now(), wild(m));
        (m.apu.clear(), m.ppuw.clear());
        for _ in 0..200_000 {
            if odd.is_some_and(|o| o.look(m).is_some()) || wild(m) != i {
                return None;
            }
            m.step();
            if m.s > s {
                return Some(m.now() - t);
            }
        }
        None
    };
    // both, with these bytes changed: the cycles, the differences. None: the old one can't do this either
    let both = |q: &mut Pair, at: &Pair, c: &[(usize, u8)]| {
        q.copy(at);
        c.iter().for_each(|&(a, v)| (q.a.ram[a], q.b.ram[a]) = (v, v));
        let ta = run(&mut q.a, q.odd.as_ref())?;
        let (tb, mut d): (_, Diff) = (run(&mut q.b, None), vec![]);
        if tb.is_none() {
            d.push(("it doesn't come back".into(), 0, 0));
        }
        compare(&q.a, &q.b, &q.ign, |k, x, y| d.push((k, x, y)));
        Some(([ta, tb.unwrap_or(0)], d))
    };
    type Bad = BTreeMap<String, (u64, String)>;
    let res = par(sims, |f| {
        let (s, mut calls, mut cost, mut regs, mut bad) = (Sim::load(f), 0u64, [0u64; 2], 0u64, Bad::new());
        let Some(m) = first(ra, &s) else { return (calls, cost, regs, bad) };
        let (mut p, mut at, mut q) = (Pair::new(ra, rb, &m), Pair::new(ra, rb, &m), Pair::new(ra, rb, &m));
        let (h, mut r) = (hash(&s.name), Rng(hash(&s.name)));
        for (i, x) in s.input.iter().enumerate() {
            let y = r.next();
            if game().playing(&p.a) && (i as u64 + h % every) % every == 0 {
                at.copy(&p);
                if reach(&mut at.a, *x, y) && reach(&mut at.b, *x, y) {
                    let mut t = Rng(h ^ (i as u64) << 20 ^ seed << 56);
                    for _ in 0..n {
                        let mut ram = at.a.ram;
                        for (a, v) in &sets {
                            a.iter().for_each(|a| ram[*a] = v[t.below(v.len())]);
                        }
                        let mut c: Vec<(usize, u8)> = (0..0x800).filter(|a| ram[*a] != at.a.ram[*a]).map(|a| (a, ram[a])).collect();
                        let Some((k, d)) = both(&mut q, &at, &c) else { continue };
                        calls += 1;
                        cost = [cost[0] + k[0], cost[1] + k[1]];
                        regs += ((q.a.a, q.a.x, q.a.y, q.a.fc) != (q.b.a, q.b.x, q.b.y, q.b.fc)) as u64;
                        if d.is_empty() {
                            continue;
                        }
                        let kind = d[0].0.clone();
                        bad.entry(kind.clone()).or_insert_with(|| {
                            // which of the changes does it take?
                            let mut last = d;
                            for a in c.clone() {
                                let less: Vec<_> = c.iter().copied().filter(|x| *x != a).collect();
                                if let Some((_, d)) = both(&mut q, &at, &less).filter(|x| x.1.first().is_some_and(|d| d.0 == kind)) {
                                    (c, last) = (less, d);
                                }
                            }
                            (0, format!("{} frame {} with {}: {}", s.name, i, c.iter().map(|(a, v)| format!("{:X}={:X}", a, v)).collect::<Vec<_>>().join(" "), list_of(&last)))
                        }).0 += 1;
                    }
                }
            }
            if p.frame(*x, y).map_or(true, |d| !d.is_empty()) {
                break;
            }
            p.irqs();
        }
        (calls, cost, regs, bad)
    });
    let (mut calls, mut cost, mut regs, mut bad) = (0, [0; 2], 0, Bad::new());
    for (c, t, r, b) in res {
        (calls, cost, regs) = (calls + c, [cost[0] + t[0], cost[1] + t[1]], regs + r);
        for (k, (n, w)) in b {
            bad.entry(k).or_insert((0, w)).0 += n;
        }
    }
    let d = |x: u64| x as f64 / calls.max(1) as f64;
    println!("{} calls, {:.0} -> {:.0} cycles on average, {} with a difference", calls, d(cost[0]), d(cost[1]), bad.values().map(|x| x.0).sum::<u64>());
    if regs > 0 {
        println!("  A, X, Y or the carry are different at the end of {} (does a caller use them?)", regs);
    }
    bad.iter().take(env("TOP", 30)).for_each(|(k, (c, w))| println!("  {} ({} times): {}", k, c, w));
}

/// one frame, its cycles by routine
fn costs(m: &mut Nes, pads: [u8; 2], r: u64) -> Option<(u64, Costs)> {
    let (s, t, mut c) = (m.s, m.now(), Calls::default());
    begin(m, pads, r);
    c.step(m, 0, s, t, true);
    let mut last = (m.peek(m.pc), m.s, m.now());
    let mut new = true;
    settled(m, 200_000, |m| {
        if !new {
            c.step(m, last.0, last.1, last.2, false);
        }
        new = false;
        last = (m.peek(m.pc), m.s, m.now());
        None
    }).ok()?;
    Some((m.done - t, c.cost))
}

/// `rank <old> <new> <sims>`: what was saved, by routine, in the frames in play that took the old ROM more than OVER=27000 cycles
pub fn rank(ra: &Arc<Rom>, rb: &Arc<Rom>, sims: &[String]) {
    let over = env("OVER", 27000) as u64;
    let res = par(sims, |f| {
        let s = Sim::load(f);
        let (mut frames, mut work, mut sum) = (0u64, [0u64; 2], [Costs::new(), Costs::new()]);
        let Some(n) = first(ra, &s) else { return (0, work, sum) };
        let (mut a, mut b, mut r) = (machine(ra, &n), machine(rb, &n), Rng(hash(&s.name)));
        for p in &s.input {
            let x = r.next();
            let (Some((ta, ca)), Some((tb, cb))) = (costs(&mut a, *p, x), costs(&mut b, *p, x)) else { break };
            if game().playing(&a) && ta > over {
                frames += 1;
                work = [work[0] + ta, work[1] + tb];
                add(&mut sum[0], &ca);
                add(&mut sum[1], &cb);
            }
            irqs(&mut a);
            irqs(&mut b);
        }
        (frames, work, sum)
    });
    let (mut n, mut work, mut sum) = (0, [0u64; 2], [Costs::new(), Costs::new()]);
    for (f, w, s) in &res {
        n += f;
        work = [work[0] + w[0], work[1] + w[1]];
        add(&mut sum[0], &s[0]);
        add(&mut sum[1], &s[1]);
    }
    let d = |a: u64| a as f64 / n.max(1) as f64;
    println!("{} frames in play above {}: {:.0} -> {:.0} cycles on average", n, over, d(work[0]), d(work[1]));
    println!("routine | own, old -> new (saved) | with what it calls, old -> new | calls, old -> new");
    let get = |i: usize, k: u32| sum[i].get(&k).copied().unwrap_or_default();
    let mut l: Vec<u32> = sum[0].keys().chain(sum[1].keys()).copied().collect();
    l.sort_by_key(|k| (std::cmp::Reverse((get(0, *k).own as i64 - get(1, *k).own as i64).abs()), *k));
    l.dedup();
    for k in l.into_iter().take(env("TOP", 60)) {
        let (a, b) = (get(0, k), get(1, k));
        println!("{:8} | {:7.0} {:7.0} {:8.0} | {:7.0} {:7.0} | {:6.2} {:6.2}", show(k), d(a.own), d(b.own), d(a.own) - d(b.own), d(a.incl), d(b.incl), d(a.calls), d(b.calls));
    }
}
