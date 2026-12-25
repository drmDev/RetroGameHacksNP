//! `nest <old> <new> <sims>`: when a frame takes too long, the next picture's NMI comes in the middle of its work; the cartridge's own interrupts
//! always do. Here every recorded frame of the new ROM is interrupted at a random instruction (SEED=n), by the NMI or, with IRQ=1, by the
//! cartridge. It must give the CPU's registers back, the frame must not go on with a program bank or a bank register that isn't as it was, and at
//! its end it must have done the same as without the interrupt (but for what the interrupts change: that is their own). If something is different,
//! the old ROM is interrupted at the same place, and at some others: the game may have the same trouble by itself, or come to the same end.
//! ONLY=<recording>:<frame> interrupts this one frame at each of its instructions.
use crate::code::*;
use crate::frame::*;
use crate::game::game;
use crate::nes::*;
use crate::sim::Sim;
use crate::study::spans;
use crate::{env, par};
use std::collections::BTreeMap;
use std::sync::Arc;

/// when the interrupt comes: after so many instructions, or when a place is reached for the n-th time
#[derive(Clone, Copy)]
enum When {
    After(usize),
    At(u32, usize),
}

struct Hit {
    at: u32,
    ram: Vec<usize>,              // what the interrupt changed
    wrong: Vec<(String, String)>, // kind, details
}

/// program banks (8 KiB each) and the state of the cartridge's registers that are not as they were before the interrupt
struct Banks {
    slot: [bool; 4],
    select: bool,
}
impl Banks {
    fn changed(m: &Nes, map: [usize; 4], cmd: u8, bits: u8) -> Banks {
        Banks {
            slot: std::array::from_fn(|i| m.prg_map[i] != map[i]),
            select: match m.rom.mapper {
                4 => m.cmd & 7 != cmd & 7,
                1 => cmd != 0 && (m.cmd, m.regs[7]) != (cmd, bits),
                _ => false,
            },
        }
    }
    /// the next instruction: is something used that must be set again first?
    fn look(&mut self, m: &Nes) -> Option<&'static str> {
        if !self.select && self.slot == [false; 4] {
            return None;
        }
        let slot = |a: u16| (a >= 0x8000).then_some((a >> 13) as usize & 3);
        let q = operand(m);
        let uses = |a: u16| slot(a).is_some_and(|i| self.slot[i]);
        if uses(m.pc) || q.is_some_and(|(a, r, _)| r && uses(a)) {
            return Some("uses a bank that isn't as before");
        }
        let (a, _, _) = q.filter(|x| x.2 && x.0 >= 0x8000)?;
        match (m.rom.mapper, a & 0xE001) {
            (4, 0x8000) => self.select = false,
            (4 | 1, _) if self.select && (m.rom.mapper == 1 || a & 0xE001 == 0x8001) => return Some("sets a bank after the register was changed"),
            (4, 0x8001) if m.cmd & 7 == 7 => self.slot[1] = false,
            (4, 0x8001) if m.cmd & 7 == 6 => self.slot[if m.cmd & 0x40 == 0 { 0 } else { 2 }] = false,
            (4, _) => {}
            _ => self.slot = [false; 4],
        }
        None
    }
}

/// Runs the frame that follows `before` once more, now with an interrupt; `after` is how it ended without. None: it never came.
fn hit(b: &mut Nes, before: &Nes, after: &Nes, pads: [u8; 2], x: u64, when: When, irq: bool) -> Option<Hit> {
    copy(b, before);
    begin(b, pads, x);
    let (mut h, mut stay, mut nth, mut banks): (Option<Hit>, _, _, _) = (None, 0, 0, None::<Banks>);
    let mut chips = [false; 3]; // the interrupt itself used the sound chip, the picture chip, the tile banks
    for j in 0..1_000_000 {
        stay = if game().waits(b.pc) { stay + 1 } else { 0 };
        if stay > 40 {
            let h = h.as_mut()?;
            compare(after, b, &game().ignored(), |k, u, v| {
                let own = match &k[..] {
                    "sound chip" => chips[0],
                    "picture chip" => chips[1],
                    "tile banks" => chips[2],
                    k => k.strip_prefix('$').is_some_and(|a| h.ram.contains(&usize::from_str_radix(a, 16).unwrap())),
                };
                if !own {
                    h.wrong.push((format!("at the end: {}", k), format!(" {:02X} -> {:02X}", u, v)));
                }
            });
            break;
        }
        // (an NMI can't come while the one that began the frame is still being served, unless all the work is done in it)
        if h.is_none() && stay == 0 && if irq { b.fi == 0 && b.irq_en } else { b.ctrl & 0x80 != 0 && game().busy.map_or(b.s >= before.s, |a| b.ram[a] != 0) } {
            let at = place(b, b.pc);
            nth += matches!(when, When::At(p, _) if p == at) as usize;
            if match when {
                When::After(k) => j >= k,
                When::At(p, n) => p == at && nth == n,
            } {
                let (ram, logs, cpu) = (b.ram, (b.apu.len(), b.ppuw.len()), (b.a, b.x, b.y, b.s, b.flags(0), b.pc));
                let (map, chr, cmd, bits) = (b.prg_map, b.chr_map, b.cmd, b.regs[7]);
                interrupt(b, if irq { IRQ } else { NMI });
                let (mut left, mut tiles) = (100_000, false);
                while !(b.pc == cpu.5 && b.s == cpu.3) && left > 0 {
                    b.step();
                    tiles |= b.chr_map != chr;
                    left -= 1;
                }
                let mut r = Hit { at, ram: (0..0x800).filter(|q| b.ram[*q] != ram[*q] && !(0x100..=0x100 + cpu.3 as usize).contains(q)).collect(), wrong: vec![] };
                if (b.a, b.x, b.y, b.s, b.flags(0), b.pc) != cpu {
                    r.wrong.push((if left == 0 { "it doesn't come back" } else { "the CPU's registers are changed" }.into(), String::new()));
                }
                h = Some(r);
                if left == 0 {
                    break;
                }
                chips = [b.apu.len() > logs.0, b.ppuw.len() > logs.1, tiles];
                b.apu.truncate(logs.0);
                b.ppuw.truncate(logs.1);
                banks = Some(Banks::changed(b, map, cmd, bits));
                continue;
            }
        }
        if let Some(w) = banks.as_mut().and_then(|x| x.look(b)) {
            h.as_mut()?.wrong.push((format!("{} at {}xx", w, &show(place(b, b.pc))[..5]), String::new()));
            banks = None;
        }
        b.step();
    }
    h
}

pub fn nest(ra: &Arc<Rom>, rb: &Arc<Rom>, sims: &[String]) {
    let (irq, seed) = (env("IRQ", 0) > 0, env("SEED", 0) as u64);
    let only = std::env::var("ONLY").ok().map(|x| x.rsplit_once(':').map(|(a, b)| (a.to_string(), b.parse::<usize>().unwrap())).unwrap());
    type Bad = BTreeMap<String, (u64, String)>; // what was wrong: how often, and where first
    let res = par(sims, |f| {
        let (mut frames, mut hits, mut pages, mut ram) = (0u64, 0u64, BTreeMap::<u32, u64>::new(), BTreeMap::<usize, u64>::new());
        let (mut own, mut bad, s) = (Bad::new(), Bad::new(), Sim::load(f));
        let n = first(ra, &s).filter(|_| only.as_ref().is_none_or(|x| x.0 == s.name));
        let Some(n) = n else { return (frames, hits, pages, ram, own, bad) };
        let new = |r| machine(r, &n);
        let (mut a, mut b, mut a0, mut b0, mut t, mut u) = (new(ra), new(rb), new(ra), new(rb), new(ra), new(rb));
        let mut r = Rng(hash(&s.name) ^ seed.wrapping_mul(0x9E3779B97F4A7C15));
        for (i, p) in s.input.iter().enumerate() {
            let x = r.next();
            copy(&mut a0, &a);
            copy(&mut b0, &b);
            begin(&mut b, *p, x);
            begin(&mut a, *p, x);
            let (mut len, mut old_len) = (0, 0);
            let count = |m: &mut Nes, n: &mut usize| settled(m, 200_000, |m| {
                *n += !game().waits(m.pc) as usize;
                None
            });
            if count(&mut a, &mut old_len).and(count(&mut b, &mut len)).is_err() {
                break;
            }
            frames += 1;
            let some = r.below(len.max(1));
            let ks = match &only {
                Some(x) if x.1 != i => 0..0,
                Some(_) => 0..len,
                None => some..some + 1,
            };
            for k in ks {
                let Some(h) = hit(&mut u, &b0, &b, *p, x, When::After(k), irq) else { continue };
                hits += 1;
                *pages.entry(h.at >> 8).or_default() += 1;
                h.ram.iter().for_each(|q| *ram.entry(*q).or_default() += 1);
                if h.wrong.is_empty() {
                    continue;
                }
                // the same place in the old ROM, reached as often as in the new one
                let nth = (1..).find(|n| hit(&mut u, &b0, &b, *p, x, When::At(h.at, *n), irq).is_none_or(|g| g.wrong == h.wrong)).unwrap();
                let old = hit(&mut t, &a0, &a, *p, x, When::At(h.at, nth), irq);
                let has = |w: &str| old.as_ref().is_some_and(|o| o.wrong.iter().any(|y| y.0 == w));
                let same_end = !h.wrong.iter().all(|w| has(&w.0)) && {
                    hit(&mut u, &b0, &b, *p, x, When::After(k), irq);
                    let mut ign = game().ignored();
                    h.ram.iter().for_each(|q| ign[*q] = true); // (which bank it found, for example)
                    (0..16).any(|q| {
                        let mut other = hit(&mut t, &a0, &a, *p, x, When::After(q * old_len / 16), irq).is_none();
                        compare(&t, &u, &ign, |_, _, _| other = true);
                        !other
                    })
                };
                for (w, d) in h.wrong {
                    let same = has(&w) || same_end && w.starts_with("at the end");
                    let at = || format!("{} frame {}, {}, interrupted at {}{}{}", s.name, i, game().shown(&b.ram), show(h.at), d, if old.is_none() { " (the old ROM doesn't come there)" } else { "" });
                    if same { &mut own } else { &mut bad }.entry(w).or_insert_with(|| (0, at())).0 += 1;
                }
            }
            irqs(&mut a);
            irqs(&mut b);
        }
        (frames, hits, pages, ram, own, bad)
    });
    let (mut frames, mut hits, mut pages, mut ram, mut own, mut bad) = (0, 0, BTreeMap::new(), BTreeMap::new(), Bad::new(), Bad::new());
    for (f, h, p, r, o, b) in res {
        frames += f;
        hits += h;
        p.into_iter().for_each(|(k, v)| *pages.entry(k).or_insert(0) += v);
        r.into_iter().for_each(|(k, v)| *ram.entry(k).or_insert(0) += v);
        for (to, x) in [(&mut own, o), (&mut bad, b)] {
            x.into_iter().for_each(|(k, (c, w))| to.entry(k).or_insert((0, w)).0 += c);
        }
    }
    println!("{} frames, {} interrupted, in {} different pages of code", frames, hits, pages.len());
    println!("RAM that the interrupts change: {}", spans(ram.keys().copied()));
    // what they change may well be different at the end
    let mine = |k: &String| k.strip_prefix("at the end: $").is_some_and(|a| ram.contains_key(&usize::from_str_radix(a, 16).unwrap()));
    for (what, l) in [("kinds of trouble that only the new ROM has", &mut bad), ("kinds of trouble that the old ROM has too", &mut own)] {
        l.retain(|k, _| !mine(k));
        println!("{} {}", l.len(), what);
        l.iter().take(env("TOP", 20)).for_each(|(k, (c, w))| println!("  {} ({} times): {}", k, c, w));
    }
}
