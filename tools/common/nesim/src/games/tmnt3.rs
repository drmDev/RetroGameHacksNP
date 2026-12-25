//! TMNT III: The Manhattan Project
use crate::bot::*;
use crate::code::operand;
use crate::nes::Nes;

/// a jump beyond the end of its table, a picture that doesn't exist, a pointer to below $8000 (only the sound driver has those)
pub fn impossible(m: &Nes) -> Option<String> {
    let bank = m.bank_at(m.pc);
    match (bank, m.pc) {
        (0x3E, 0x8283) => {
            // jumps to entry A of the table behind the call, which can't be longer than up to the first routine in it
            let t = (m.ram[0x101 + m.s as usize] as u16 | (m.ram[0x100 + (m.s as usize + 2 & 0xFF)] as u16) << 8).wrapping_add(1);
            let (mut n, mut end) = (0u16, 0xFFFFu16);
            while t + 2 * n < end && n < 128 {
                let e = m.peek(t + 2 * n) as u16 | (m.peek(t + 2 * n + 1) as u16) << 8;
                if e > t {
                    end = end.min(e);
                }
                n += 1;
            }
            if m.a as u16 >= n {
                return Some(format!("beyond the end of the table at {:02X}:{:04X}", m.bank_at(t), t));
            }
        }
        (0x24, 0xA0B8) if m.a > 0x0D => return Some("beyond the end of its table".into()), // the foot soldiers' common steps, by type
        (0x3E, 0x966A | 0x96DA) | (0x3F, 0xFF30) => {
            let p = m.ram[0x10] as u16 | (m.ram[0x11] as u16) << 8;
            let n = m.peek(p) as usize;
            if !(0xA000..0xE000).contains(&p) || !(1..=48).contains(&n) || p as usize + 4 * n >= 0xE000 {
                return Some("no such picture".into());
            }
        }
        _ => {}
    }
    (m.peek(m.pc) & 0x1F == 0x11 && bank != 0x3A && operand(m).is_some_and(|x| x.0 < 0x8000)).then(|| "a pointer to nowhere".into())
}

/// Player 1 of a game with two turtles; the computer partner plays the other one (tools/tmnt3/fullrun.lua is the same bot in BizHawk). Both
/// are kept alive, ordinary enemies have 1 HP and bosses at most 32, so that it goes quickly (EASY=0: as in the game). STG=n: stage to start at.
pub struct Turtle {
    n: usize, // frames so far
    seed: usize,
    stage: usize,
    easy: bool,
    since: usize, // frames on the title screen
    level: u8,
    cam: [u8; 4],
    mark: [i32; 2], // where the screen was when it last moved on
    stay: usize,    // frames without an enemy in which the screen didn't move
    head: usize,
    idle: usize, // frames in which nothing moved on
    kills: usize,
    calls: usize, // how often he had to call his partner
    hp: [u8; 8],
    ended: usize,
}

/// ways to go when the screen doesn't move any more
const HEAD: [u8; 6] = [RIGHT, DOWN, RIGHT, UP, RIGHT, LEFT];

impl Turtle {
    pub fn new(game: usize) -> Turtle {
        let (stage, easy) = (crate::env("STG", 1), crate::env("EASY", 1) == 1);
        Turtle { n: 0, seed: game * 37, stage, easy, since: 0, level: 0xFF, cam: [0; 4], mark: [0; 2], stay: 0, head: 0, idle: 0, kills: 0, calls: 0, hp: [0; 8], ended: 0 }
    }

    /// Select, the stage, Start, Start
    fn title(&mut self, m: &[u8; 0x800]) -> u8 {
        if m[0x20] != 2 || self.level != 0xFF {
            return if self.level == 0xFF && self.n % 60 < 2 && self.n > 300 { START } else { 0 };
        }
        self.since += 1;
        let (k, t) = (self.since / 12, self.since % 12);
        if t >= 3 || k < 12 {
            return 0;
        }
        match k - 12 {
            0 => SELECT,
            x if x < self.stage => RIGHT,
            x if x > self.stage + 1 => START,
            _ => 0,
        }
    }

    fn player1(&mut self, m: &[u8; 0x800], poke: &mut Vec<(usize, u8)>) -> u8 {
        self.n += 1;
        self.idle += 1;
        let i = self.n + self.seed;
        // (the ending: 18 pictures of the levels, then THE END, which stays)
        self.ended += (m[0x20] == 7 && m[0x40] == 0x12) as usize;
        if m[0x20] != 6 {
            return self.title(m);
        }
        if m[0x58] != self.level {
            (self.level, self.idle, self.head, self.stay) = (m[0x58], 0, 0, 0);
        }
        let cam = [m[0x7B], m[0x7C], m[0x7D], m[0x7E]];
        let moved = cam != self.cam;
        self.cam = cam;
        // (pushed on by a pixel now and then while he hits at something that he can't hurt: that doesn't count)
        let at = [cam[0] as i32 | (cam[1] as i32) << 8, cam[2] as i32 | (cam[3] as i32) << 8];
        if (at[0] - self.mark[0]).abs() + (at[1] - self.mark[1]).abs() >= 16 {
            (self.mark, self.idle) = (at, 0);
        }
        if m[0x40] != 0x0E || m[0x58] >= 15 {
            // turtle select, stage cards, stage ends, stories
            return if i % 40 < 2 { A | if m[0x40] == 1 { 0 } else { START } } else { 0 };
        }
        let d = |a: usize, b: usize| m[a] as i32 - m[b] as i32;
        let mut near = (999, 8);
        for x in 0..8 {
            let h = m[0x621 + x];
            if m[0x529 + x] > 0 && (1..0xFF).contains(&h) {
                let most = if m[0x37] < 0x3F { 1 } else { 32 }; // (the boss of level 9 gets healthier all the time)
                if self.easy && h > most {
                    poke.push((0x621 + x, most));
                }
                if m[0x402 + x] < 0x80 && m[0x609 + x] < 0x80 && (9..0xF8).contains(&m[0x47A + x]) {
                    near = near.min((d(0x47A + x, 0x478).abs() + d(0x498 + x, 0x496).abs(), x));
                }
            } else if (1..0xFF).contains(&self.hp[x]) {
                self.kills += 1;
                self.idle = 0;
            }
            self.hp[x] = if m[0x529 + x] > 0 { h } else { 0 };
        }
        for p in 0..2 {
            if m[0x505 + p] == 0 && m[0x4F1 + p] < 0x60 {
                poke.push((0x4F1 + p, 0x7F));
            }
            if m[0x6A + p] & 31 < 3 {
                poke.push((0x6A + p, m[0x6A + p] & 0xE0 | 3));
            }
        }
        if self.idle >= 1500 && self.idle % 1500 < 3 {
            self.calls += (self.idle % 1500 == 0) as usize;
            return SELECT; // brings the partner
        }
        // (somebody he can't get at, for a long time: he goes on for a while)
        if near.1 < 8 && self.idle % 1200 < 800 {
            self.stay = 0;
            let (dx, dy) = (d(0x47A + near.1, 0x478), d(0x498 + near.1, 0x496));
            let side = if dx > 0 { RIGHT } else { LEFT };
            if m[0x4B6 + near.1] >= m[0x4C4].wrapping_add(16) && dx.abs() <= 48 && dy.abs() <= 8 {
                // up in the air: a jump kick
                return match i % 48 {
                    0..=2 => A,
                    10..=12 => B | side,
                    _ => side,
                };
            }
            if dx.abs() <= 34 && i % 16 < 2 {
                return side | B | if i % 64 < 32 { A } else { 0 }; // hits and specials in turns
            }
            return if dx.abs() > 20 { side } else { 0 } | if dy > 5 { DOWN } else if dy < -5 { UP } else { 0 };
        }
        self.stay = if moved { 0 } else { self.stay + 1 };
        if self.stay > 240 {
            self.stay = 0;
            self.head = (self.head + 1) % HEAD.len();
        }
        let (h, k) = (HEAD[self.head], i % 200);
        let side = if h & (LEFT | RIGHT) != 0 { (DOWN, UP) } else { (RIGHT, LEFT) };
        h | if k < 40 { side.0 } else if (101..140).contains(&k) { side.1 } else { 0 } | if i % 90 < 3 { A } else { 0 }
    }
}

impl Bot for Turtle {
    fn frame(&mut self, ram: &[u8; 0x800], poke: &mut Vec<(usize, u8)>) -> [u8; 2] {
        [self.player1(ram, poke), 0]
    }
    fn now(&self, _: &[u8; 0x800]) -> Now {
        if self.ended > 900 {
            Now::End
        } else if self.idle > 9000 && self.level < 15 {
            Now::Stuck
        } else {
            Now::Plays
        }
    }
    fn level(&self) -> u8 {
        self.level
    }
    fn done(&self) -> String {
        format!("{} enemies beaten, partner called {} times", self.kills, self.calls)
    }
}
