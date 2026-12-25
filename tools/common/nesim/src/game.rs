//! What the simulator has to know about a game: a text file with one fact per line (# starts a comment). Addresses and values are hex.
//!   wait F7F1-F811      code: the loop in which the CPU waits for the next picture (several ranges if there are several loops). A frame's
//!                       work begins with the NMI that comes there and ends when the CPU is back and stays.
//!   play 20=06 40=0E    RAM that shows that the game is being played: only these frames count (= ! < >)
//!   busy 24             RAM that isn't 0 while a frame's work is being done, if the game does all of it inside the NMI (`nest`)
//!   runs 00E3-00EA      RAM that holds code
//!   brk                 the game uses the BRK instruction on purpose
//!   every 2             the game means to need n pictures for each frame of its own (default 1)
//!   random 43 44        random numbers that run on while the CPU waits: two versions get the same ones
//!   ignore 00-0D 10-1F  RAM that may differ between two versions: leftovers that nobody reads before they are written
//!   own 72-73 C0-CF     RAM that only the new version uses: it may differ, and the old one must never read it
//!   show 58 7B 7C       RAM that is printed with a frame (level, camera ...)
//! For `fuzz`, the game's objects: how many there are, the bytes that only make sense together (the first pair is their number, 0 = none, and
//! state), then the address of each byte of object 0 (/8 = every 8th):
//!   object 8 529+531 420+45C : 402 412 420 45C 47A 529-689/8
//!   always 2 505+4EB : 478 496 505-527/2            the same for objects that are always there (the players)
//!   small 79 7A         bytes that get a value from -4 to 4 now and then (scrolling)
//!   flag 5D             bytes that are switched between 0 and 1 now and then
//!   any 23              bytes that get any value (a frame counter)
//!   code tmnt3          Rust code for this game (games/): a bot for `play` and `run`, states that `fuzz` must leave out
use crate::nes::Nes;
use std::sync::OnceLock;

/// tables of one kind of object: the address of each byte of the first one, how many there are, bytes that only change together
pub struct Kind {
    pub at: Vec<usize>,
    pub n: usize,
    pub pairs: Vec<[usize; 2]>,
    pub always: bool,
}

#[derive(Default)]
pub struct Game {
    pub wait: Vec<(u16, u16)>,
    play: Vec<(usize, char, u8)>,
    pub busy: Option<usize>,
    runs: Vec<(u16, u16)>,
    pub brk: bool,
    pub every: u32,
    pub random: Vec<usize>,
    pub ignore: Vec<usize>,
    pub own: Vec<usize>,
    pub show: Vec<usize>,
    pub kinds: Vec<Kind>,
    pub small: Vec<usize>,
    pub flag: Vec<usize>,
    pub any: Vec<usize>,
    pub code: String,
}

static GAME: OnceLock<Game> = OnceLock::new();
pub fn game() -> &'static Game {
    GAME.get().unwrap()
}

fn hex(s: &str) -> usize {
    usize::from_str_radix(s, 16).unwrap_or_else(|_| panic!("not a hex number: {}", s))
}

/// "0-D 20 529-689/8"
pub fn list(s: &str) -> Vec<usize> {
    s.split_whitespace().flat_map(|r| {
        let (r, n) = r.split_once('/').map_or((r, 1), |(r, n)| (r, hex(n)));
        let (a, b) = r.split_once('-').unwrap_or((r, r));
        (hex(a)..=hex(b)).step_by(n)
    }).collect()
}

fn ranges(s: &str) -> Vec<(u16, u16)> {
    s.split_whitespace().map(|r| r.split_once('-').unwrap_or((r, r))).map(|(a, b)| (hex(a) as u16, hex(b) as u16)).collect()
}

pub fn load(path: &str) {
    // ("-": nothing is known yet, for `wait`)
    let t = if path == "-" { "wait 0".into() } else { std::fs::read_to_string(path).unwrap_or_else(|e| panic!("{}: {}", path, e)) };
    let mut g = Game { every: 1, ..Default::default() };
    for l in t.lines() {
        let l = l.split('#').next().unwrap().trim();
        let (k, v) = l.split_once(char::is_whitespace).unwrap_or((l, ""));
        match k {
            "" => {}
            "wait" => g.wait.extend(ranges(v)),
            "runs" => g.runs.extend(ranges(v)),
            "brk" => g.brk = true,
            "busy" => g.busy = Some(hex(v.trim())),
            "play" => g.play.extend(v.split_whitespace().map(|c| {
                let i = c.find(['=', '!', '<', '>']).unwrap_or_else(|| panic!("play: {}", c));
                (hex(&c[..i]), c.as_bytes()[i] as char, hex(&c[i + 1..]) as u8)
            })),
            "every" => g.every = v.trim().parse().unwrap(),
            "random" => g.random.extend(list(v)),
            "ignore" => g.ignore.extend(list(v)),
            "own" => g.own.extend(list(v)),
            "show" => g.show.extend(list(v)),
            "small" => g.small.extend(list(v)),
            "flag" => g.flag.extend(list(v)),
            "any" => g.any.extend(list(v)),
            "code" => g.code = v.trim().into(),
            "object" | "always" => {
                let (a, b) = v.split_once(':').unwrap_or_else(|| panic!("no ':' in: {}", l));
                let mut w = a.split_whitespace();
                let n = w.next().unwrap().parse().unwrap();
                let pairs = w.map(|p| p.split_once('+').map(|(x, y)| [hex(x), hex(y)]).unwrap()).collect::<Vec<_>>();
                let at = list(b);
                assert!(!pairs.is_empty() && pairs.iter().flatten().all(|x| at.contains(x)), "bytes of the pairs that are not in the list: {}", l);
                g.kinds.push(Kind { at, n, pairs, always: k == "always" });
            }
            _ => panic!("{}: what is '{}'?", path, k),
        }
    }
    assert!(!g.wait.is_empty(), "{}: no 'wait' line", path);
    assert!(g.ignore.iter().chain(&g.own).chain(&g.random).all(|x| *x < 0x800), "{}: RAM ends at 7FF", path);
    let _ = GAME.set(g);
}

impl Game {
    pub fn playing(&self, m: &Nes) -> bool {
        self.play.iter().all(|&(a, c, v)| match c {
            '=' => m.ram[a] == v,
            '!' => m.ram[a] != v,
            '<' => m.ram[a] < v,
            _ => m.ram[a] > v,
        })
    }

    #[inline(always)]
    pub fn waits(&self, pc: u16) -> bool {
        self.wait.iter().any(|w| (w.0..=w.1).contains(&pc))
    }

    /// may there be code at this address?
    pub fn runs(&self, pc: u16) -> bool {
        pc >= 0x8000 || self.runs.iter().any(|w| (w.0..=w.1).contains(&pc))
    }

    /// RAM that is not compared
    pub fn ignored(&self) -> [bool; 0x800] {
        let mut r = [false; 0x800];
        for &i in self.ignore.iter().chain(&self.own).chain(&self.random) {
            r[i] = true;
        }
        r
    }

    /// the `show` bytes
    pub fn shown(&self, ram: &[u8; 0x800]) -> String {
        self.show.iter().map(|&a| format!("${:02X}={:02X}", a, ram[a])).collect::<Vec<_>>().join(" ")
    }
}
