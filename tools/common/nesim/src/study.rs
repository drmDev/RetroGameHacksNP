//! Questions about the game's code and RAM, asked on the recordings.
use crate::code::*;
use crate::frame::*;
use crate::nes::*;
use crate::sim::Sim;
use crate::{env, lock, par};
use std::collections::BTreeMap;
use std::sync::Arc;

/// plays a recording in real time; f sees the machine before each instruction (not before an interrupt)
fn each(rom: &Arc<Rom>, sim: &str, mut f: impl FnMut(&Nes, &Sim)) {
    let s = Sim::load(sim);
    let Some(mut n) = s.nes(rom.clone()) else { return };
    n.render = false;
    for p in s.input.iter() {
        n.pads = *p;
        let fr = n.frame;
        while n.frame == fr {
            f(&n, &s);
            n.step();
        }
    }
}

type Places = BTreeMap<u32, u64>;
#[derive(Default, Clone)]
struct Use {
    r: Places,     // who reads it
    w: Places,     // who writes it
    stale: Places, // who reads what an earlier frame has left in it
}

/// `ram <rom> [addresses, 20-2F too] <sims>`: who reads and writes RAM. A frame's work begins when the NMI finds the CPU waiting; a byte
/// that no later frame reads before something is written to it is a leftover: a new version may leave something else there (the `ignore`
/// line; `poison` tests it). Without addresses: the leftovers and the unused RAM.
pub fn ram(rom: &Arc<Rom>, want: &[usize], sims: &[String]) {
    let res = par(sims, |f| {
        let (mut u, mut old, mut p, s) = (vec![Use::default(); 0x800], [true; 0x800], Pass::default(), Sim::load(f));
        let Some(mut n) = s.nes(rom.clone()) else { return (u, 0xFF) };
        n.render = false;
        for x in s.input.iter() {
            n.pads = *x;
            let fr = n.frame;
            while n.frame == fr {
                let (k, l): (_, Vec<_>) = (place(&n, n.pc), ram_used(&n).collect());
                let e = p.step(&mut n);
                if e.nmi == Some(false) {
                    old = [true; 0x800];
                }
                if e.int {
                    continue;
                }
                for (a, r, w) in l {
                    if r {
                        *u[a].r.entry(k).or_default() += 1;
                        if old[a] {
                            *u[a].stale.entry(k).or_default() += 1;
                        }
                    }
                    if w {
                        *u[a].w.entry(k).or_default() += 1;
                        old[a] = false;
                    }
                }
            }
        }
        (u, n.min_s)
    });
    let mut u = vec![Use::default(); 0x800];
    for (r, _) in &res {
        for (x, y) in u.iter_mut().zip(r) {
            for (p, q) in [(&mut x.r, &y.r), (&mut x.w, &y.w), (&mut x.stale, &y.stale)] {
                q.iter().for_each(|(k, v)| *p.entry(*k).or_default() += v);
            }
        }
    }
    let line = |p: &Places| p.iter().map(|(k, v)| format!("{}*{}", show(*k), v)).collect::<Vec<_>>().join(" ");
    for &a in want {
        println!("${:04X} read by {}\n      written by {}\n      left from an earlier frame, read by {}", a, line(&u[a].r), line(&u[a].w), line(&u[a].stale));
    }
    if want.is_empty() {
        let low = res.iter().map(|x| x.1).min().unwrap_or(0xFF) as usize;
        let is = |f: &dyn Fn(&Use) -> bool| spans((0..0x800).filter(|a| a >> 8 != 1 && f(&u[*a])));
        println!("written, but no later frame reads what is left there: {}", is(&|x| !x.w.is_empty() && x.stale.is_empty()));
        println!("a later frame reads it, but at no more than 2 places, seldom (look at them): {}", (0..0x800).filter(|a| a >> 8 != 1).filter_map(|a| {
            let c: u64 = u[a].stale.values().sum();
            (c > 0 && c < 2000 && u[a].stale.len() < 3 && u[a].w.values().sum::<u64>() > 100 * c).then(|| format!("{:X} ({})", a, line(&u[a].stale)))
        }).collect::<Vec<_>>().join(" "));
        println!("never used: {}", is(&|x| x.r.is_empty() && x.w.is_empty()));
        println!("stack: down to {:02X}", low);
    }
}

/// "0-D 20"
pub fn spans(l: impl Iterator<Item = usize>) -> String {
    let mut v: Vec<(usize, usize)> = vec![];
    for a in l {
        match v.last_mut() {
            Some(e) if e.1 + 1 == a => e.1 = a,
            _ => v.push((a, a)),
        }
    }
    v.iter().map(|(x, y)| if x == y { format!("{:X}", x) } else { format!("{:X}-{:X}", x, y) }).collect::<Vec<_>>().join(" ")
}

/// `at <rom> 23:D6B4 A X Y S C 1A 541,X <sims>`: which values these have when an instruction is reached, how often, and where first
pub fn at(rom: &Arc<Rom>, pc: u32, want: &[&str], sims: &[String]) {
    let hex = |x: &str| usize::from_str_radix(x, 16).unwrap_or_else(|_| panic!("what is {}?", x));
    let get = |n: &Nes, w: &str| match w {
        "A" => n.a,
        "X" => n.x,
        "Y" => n.y,
        "S" => n.s,
        "C" => n.fc,
        w => match w.split_once(',') {
            Some((a, i)) => n.ram[hex(a) + if i == "Y" { n.y } else { n.x } as usize & 0x7FF],
            None => n.ram[hex(w)],
        },
    };
    let mut t: BTreeMap<Vec<u8>, (u64, String)> = BTreeMap::new();
    for m in par(sims, |f| {
        let mut m: BTreeMap<Vec<u8>, (u64, String)> = BTreeMap::new();
        each(rom, f, |n, s| {
            if n.pc == pc as u16 && place(n, n.pc) == pc {
                m.entry(want.iter().map(|w| get(n, w)).collect()).or_insert_with(|| (0, format!("{} frame {}", s.name, n.frame))).0 += 1;
            }
        });
        m
    }) {
        for (k, v) in m {
            t.entry(k).or_insert((0, v.1)).0 += v.0;
        }
    }
    println!("{}: {}", show(pc), want.join(" "));
    for (k, (c, w)) in t {
        println!("  {}: {} times, first {}", k.iter().map(|x| format!("{:02X}", x)).collect::<Vec<_>>().join(" "), c, w);
    }
}

/// `watch <rom> <addresses> <sims>`: these bytes at the end of each frame's work, whenever one of them has changed
pub fn watch(rom: &Arc<Rom>, want: &[usize], sims: &[String]) {
    for l in par(sims, |f| {
        let (mut p, mut last, mut out, s) = (Pass::default(), vec![], vec![], Sim::load(f));
        let Some(mut n) = s.nes(rom.clone()) else { return out };
        n.render = false;
        for x in s.input.iter() {
            n.pads = *x;
            let fr = n.frame;
            while n.frame == fr {
                if p.step(&mut n).end.is_some() {
                    let v: Vec<u8> = want.iter().map(|&a| n.ram[a]).collect();
                    if v != last {
                        out.push(format!("{} frame {}: {}", s.name, fr, v.iter().map(|x| format!("{:02X}", x)).collect::<Vec<_>>().join(" ")));
                        last = v;
                    }
                }
            }
        }
        out
    }) {
        l.iter().for_each(|x| println!("{}", x));
    }
}

/// `flow <rom> <sim>`, FRAME=n: every instruction of one recorded frame, while time stands still
pub fn trace(rom: &Arc<Rom>, sims: &[String]) {
    let s = Sim::load(&sims[0]);
    let n = first(rom, &s).expect("can't start there");
    let (mut m, mut r) = (machine(rom, &n), Rng(hash(&s.name)));
    for p in s.input.iter().take(env("FRAME", 0)) {
        go(&mut m, *p, r.next()).unwrap();
        irqs(&mut m);
    }
    print!("{}", lock::flow(&mut m, s.input[env("FRAME", 0)], r.next()));
}

/// `after <rom> 3E:9300 <addresses> <sims>`: who uses what a routine (with all it calls) leaves in these bytes: the instructions that read a
/// byte that nobody has written since the routine did
pub fn after(rom: &Arc<Rom>, entry: u32, want: &[usize], sims: &[String]) {
    let mut t: BTreeMap<(usize, u32), u64> = BTreeMap::new();
    for m in par(sims, |f| {
        let mut m: BTreeMap<(usize, u32), u64> = BTreeMap::new();
        let (mut mine, mut now, mut inside) = ([false; 0x800], [false; 0x800], None);
        each(rom, f, |n, _| {
            if inside.is_some_and(|s| n.s > s) {
                inside = None;
                for (x, y) in mine.iter_mut().zip(&mut now) {
                    *x |= std::mem::take(y);
                }
            }
            if inside.is_none() && n.pc == entry as u16 && place(n, n.pc) == entry {
                inside = Some(n.s);
            }
            for (a, r, w) in ram_used(n) {
                if r && mine[a] {
                    *m.entry((a, place(n, n.pc))).or_default() += 1;
                }
                if w {
                    mine[a] = false;
                    now[a] = inside.is_some();
                }
            }
        });
        m
    }) {
        for (k, v) in m {
            *t.entry(k).or_default() += v;
        }
    }
    for a in want {
        let l: Vec<String> = t.range((*a, 0)..=(*a, u32::MAX)).map(|((_, k), v)| format!("{}*{}", show(*k), v)).collect();
        println!("${:04X}: {}", a, if l.is_empty() { "nobody".into() } else { l.join(" ") });
    }
}
