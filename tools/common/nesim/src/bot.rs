//! `play <old> <new>`: whole games from power-on to the ending, played by a bot (games/) in both ROMs side by side, as in `lock`. GAMES=n games
//! with other random numbers (9), SEED=n the first one, FRAMES=n at most (300000), LOG=1 what happens in them.
//! `run <rom>`: the same games with the machine's real timing: the frames that are lost, for each level.
use crate::bench::Late;
use crate::frame::*;
use crate::game::game;
use crate::lock::{Pair, Times};
use crate::nes::*;
use crate::{env, games, par};
use std::collections::BTreeMap;
use std::sync::Arc;

pub enum Now {
    Plays,
    End,
    Stuck,
}

/// Plays the game. It only sees the RAM.
pub trait Bot {
    /// what is pressed in the frame to come, and what is changed in RAM before it (address, value)
    fn frame(&mut self, ram: &[u8; 0x800], poke: &mut Vec<(usize, u8)>) -> [u8; 2];
    fn now(&self, ram: &[u8; 0x800]) -> Now;
    fn level(&self) -> u8;
    /// what it has done so far
    fn done(&self) -> String;
}

pub const A: u8 = 1;
pub const B: u8 = 2;
pub const SELECT: u8 = 4;
pub const START: u8 = 8;
pub const UP: u8 = 16;
pub const DOWN: u8 = 32;
pub const LEFT: u8 = 64;
pub const RIGHT: u8 = 128;

fn numbers() -> (Vec<usize>, usize) {
    ((env("SEED", 0)..env("SEED", 0) + env("GAMES", 9)).collect(), env("FRAMES", 300_000))
}

pub fn play(ra: &Arc<Rom>, rb: &Arc<Rom>) {
    let (all, max) = numbers();
    let res = par(&all, |g| {
        let (mut bot, mut n, mut r) = (games::bot(*g), Nes::power_on(ra.clone()), Rng(*g as u64));
        n.render = false;
        settled(&mut n, 5_000_000, |_| None).expect("the game doesn't come to its wait loop after power-on");
        let (mut p, mut poke, mut out, mut times, mut level) = (Pair::new(ra, rb, &n), vec![], vec![], Times::default(), (0xFF, 0));
        for i in 0..max {
            let pads = bot.frame(&p.a.ram, &mut poke);
            for (a, v) in poke.drain(..) {
                p.a.ram[a] = v;
                p.b.ram[a] = v;
            }
            if bot.level() != level.0 {
                out.push(format!("  frame {}: level {:02X}, {}", i, bot.level(), bot.done()));
                level = (bot.level(), i);
            }
            let end = match p.frame(pads, r.next()) {
                Err(w) => Some(format!("the old ROM ran into data, {}", w)),
                Ok(d) if !d.is_empty() => Some(format!("DIFFERENT: {}", d.iter().take(6).map(|(k, x, y)| format!("{} {:02X} -> {:02X}", k, x, y)).collect::<Vec<_>>().join(", "))),
                _ => match bot.now(&p.a.ram) {
                    Now::Stuck => Some("stuck".into()),
                    Now::End => Some(String::new()),
                    Now::Plays => None,
                },
            };
            if game().playing(&p.a) {
                times.add(p.cycles, || format!("game {} frame {}", g, i));
            }
            if let Some(w) = end {
                return (w.is_empty(), format!("game {}: {}, {} frames, {}", g, if w.is_empty() { "the end" } else { &w }, i, bot.done()), out, times);
            }
            p.irqs();
        }
        (false, format!("game {}: too long, {}", g, bot.done()), out, times)
    });
    let (mut good, mut times) = (0, Times::default());
    for (ok, line, out, t) in res {
        println!("{}", line);
        if env("LOG", 0) > 0 || !ok {
            out.iter().for_each(|x| println!("{}", x));
        }
        good += ok as usize;
        times.join(t);
    }
    println!("{} of {} games to the end without a difference", good, all.len());
    times.print();
}

pub fn run(rom: &Arc<Rom>) {
    let (all, max) = numbers();
    let res = par(&all, |g| {
        let (mut bot, mut n, mut p) = (games::bot(*g), Nes::power_on(rom.clone()), Pass::default());
        n.render = false;
        let (mut levels, mut poke, mut end): (BTreeMap<u8, Late>, _, _) = (BTreeMap::new(), vec![], "too long");
        while n.frame < max as u64 {
            let (stood, ram) = (!p.busy, n.ram);
            let e = p.step(&mut n);
            if e.pic.is_some() || e.end.is_some() {
                levels.entry(bot.level()).or_default().see(&e, &p, game().playing(&n));
            }
            if e.nmi == Some(false) && stood {
                n.pads = bot.frame(&ram, &mut poke);
                poke.drain(..).for_each(|(a, v)| n.ram[a] = v);
                match bot.now(&ram) {
                    Now::Plays => {}
                    Now::End => end = "the end",
                    Now::Stuck => end = "stuck",
                }
                if end != "too long" {
                    break;
                }
            }
        }
        (format!("game {}: {}, {} frames, {}", g, end, n.frame, bot.done()), levels)
    });
    let mut levels: BTreeMap<u8, Late> = BTreeMap::new();
    for (line, l) in &res {
        println!("{}", line);
        l.iter().for_each(|(k, v)| levels.entry(*k).or_default().join(v));
    }
    let mut sum = Late::default();
    for (k, v) in levels.iter().filter(|x| x.1.any()) {
        println!("  level {:02X}: {}", k, v.line());
        sum.join(v);
    }
    sum.print();
}
