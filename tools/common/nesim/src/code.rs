//! What the 6502's instructions are, and which routine the time goes to.
use crate::nes::Nes;
use std::collections::HashMap;

/// bytes of an instruction
pub fn length(op: u8) -> u16 {
    match op & 0x1F {
        0x00 => [2, 3, 1, 1, 2, 2, 2, 2][op as usize >> 5],
        0x02 => if op & 0x80 != 0 { 2 } else { 1 },
        0x12 | 0x08 | 0x18 | 0x0A | 0x1A => 1,
        0x0C..=0x0F | 0x19 | 0x1B..=0x1F => 3,
        _ => 2,
    }
}

/// its cycles, without those for a taken branch or a page crossed
pub fn cycles(op: u8) -> u32 {
    let store = op & 0xE0 == 0x80;
    let rmw = op & 3 >= 2 && !matches!(op & 0xE0, 0x80 | 0xA0);
    match op & 0x1F {
        0x00 => [7, 6, 6, 6, 2, 2, 2, 2][op as usize >> 5],
        0x01 => 6,
        0x08 => [3, 4, 3, 4, 2, 2, 2, 2][op as usize >> 5],
        0x04..=0x07 => if rmw { 5 } else { 3 },
        0x0C..=0x0F => match op {
            0x4C => 3,
            0x6C => 5,
            _ => if rmw { 6 } else { 4 },
        },
        0x11 => if store { 6 } else { 5 },
        0x14..=0x17 => if rmw { 6 } else { 4 },
        0x19 | 0x1C..=0x1F => if rmw { 7 } else if store { 5 } else { 4 },
        _ => 2,
    }
}

/// what an instruction reads or writes, besides the stack and the pointer itself: (address, reads, writes)
pub fn operand(n: &Nes) -> Option<(u16, bool, bool)> {
    let op = n.peek(n.pc);
    let a = n.peek(n.pc.wrapping_add(1));
    let w = a as u16 | (n.peek(n.pc.wrapping_add(2)) as u16) << 8;
    let ind = |z: u8| n.ram[z as usize] as u16 | (n.ram[z.wrapping_add(1) as usize] as u16) << 8;
    let i = if matches!(op, 0x96 | 0xB6 | 0xBE) { n.y } else { n.x };
    let ad = match op & 0x1F {
        0x01 => ind(a.wrapping_add(n.x)),
        0x11 => ind(a).wrapping_add(n.y as u16),
        0x04..=0x06 => a as u16,
        0x14..=0x16 => a.wrapping_add(i) as u16,
        0x0C..=0x0E if op != 0x4C && op != 0x6C => w,
        0x19 => w.wrapping_add(n.y as u16),
        0x1C..=0x1E => w.wrapping_add(i as u16),
        _ => return None,
    };
    let st = op & 0xE0 == 0x80 && op & 0x1F != 0x1C;
    let rmw = op & 3 == 2 && !matches!(op & 0xE0, 0x80 | 0xA0);
    Some((ad, !st, st || rmw))
}

/// every byte of RAM below $800 that it uses, pointers too: (address, reads, writes)
pub fn ram_used(n: &Nes) -> impl Iterator<Item = (usize, bool, bool)> {
    let (op, z) = (n.peek(n.pc), n.peek(n.pc.wrapping_add(1)));
    let p = match op & 0x1F {
        0x01 => Some(z.wrapping_add(n.x)),
        0x11 => Some(z),
        _ => None,
    };
    let q = operand(n).filter(|x| x.0 < 0x2000).map(|(a, r, w)| (a as usize & 0x7FF, r, w));
    p.into_iter().flat_map(|z| [(z as usize, true, false), (z.wrapping_add(1) as usize, true, false)]).chain(q)
}

/// "LDA ($10),Y": the instruction whose bytes these are
pub fn text(b: [u8; 3], pc: u16) -> String {
    let (op, i) = (b[0], b[0] as usize >> 5);
    let w = b[1] as u16 | (b[2] as u16) << 8;
    let name = match (op & 3, op & 0x1F) {
        (0, 0x00) if i < 4 => ["BRK", "JSR", "RTI", "RTS"][i],
        (0, 0x08 | 0x18) => ["PHP", "CLC", "PLP", "SEC", "PHA", "CLI", "PLA", "SEI", "DEY", "TYA", "TAY", "CLV", "INY", "CLD", "INX", "SED"][op as usize >> 4],
        (0, 0x10) => ["BPL", "BMI", "BVC", "BVS", "BCC", "BCS", "BNE", "BEQ"][i],
        (0, m) => match (i, m) {
            (1, 0x04 | 0x0C) => "BIT",
            (2 | 3, 0x0C) => "JMP",
            (4, 0x04 | 0x0C | 0x14) => "STY",
            (5, _) => "LDY",
            (6, 0x00 | 0x04 | 0x0C) => "CPY",
            (7, 0x00 | 0x04 | 0x0C) => "CPX",
            _ => "???",
        },
        (1, _) if op != 0x89 => ["ORA", "AND", "EOR", "ADC", "STA", "LDA", "CMP", "SBC"][i],
        (2, 0x0A | 0x1A) if i > 3 => ["TXA", "TXS", "TAX", "TSX", "DEX", "???", "NOP", "???"][op as usize >> 4 & 7],
        (2, 0x06 | 0x0E | 0x16 | 0x1E) => ["ASL", "ROL", "LSR", "ROR", "STX", "LDX", "DEC", "INC"][i],
        (2, 0x0A) => ["ASL A", "ROL A", "LSR A", "ROR A"][i],
        (2, 0x02) if op == 0xA2 => "LDX",
        _ => "???",
    };
    let y = matches!(op, 0x96 | 0xB6 | 0xBE);
    match op & 0x1F {
        _ if name == "???" => format!("??? {:02X}", op),
        0x00 if op == 0x20 => format!("JSR ${:04X}", w),
        0x00 | 0x02 | 0x09 if op & 0x1F == 0x09 || op >= 0xA0 => format!("{} #${:02X}", name, b[1]),
        0x10 => format!("{} ${:04X}", name, pc.wrapping_add(2).wrapping_add(b[1] as i8 as u16)),
        0x01 => format!("{} (${:02X},X)", name, b[1]),
        0x11 => format!("{} (${:02X}),Y", name, b[1]),
        0x04..=0x06 => format!("{} ${:02X}", name, b[1]),
        0x14..=0x16 => format!("{} ${:02X},{}", name, b[1], if y { "Y" } else { "X" }),
        0x0C if op == 0x6C => format!("JMP (${:04X})", w),
        0x0C..=0x0E => format!("{} ${:04X}", name, w),
        0x19 => format!("{} ${:04X},Y", name, w),
        0x1C..=0x1E => format!("{} ${:04X},{}", name, w, if y { "Y" } else { "X" }),
        _ => name.to_string(),
    }
}

/// bank and address in one number
pub fn place(n: &Nes, pc: u16) -> u32 {
    (n.bank_at(pc) as u32) << 16 | pc as u32
}

/// "3E:9300"; RAM: "ram:00E3"
pub fn show(k: u32) -> String {
    match k >> 16 {
        _ if k == 0 => "(main)".into(),
        0xFF => format!("ram:{:04X}", k & 0xFFFF),
        0xFE => format!("cart:{:04X}", k & 0xFFFF),
        b => format!("{:02X}:{:04X}", b, k & 0xFFFF),
    }
}

#[derive(Default, Clone, Copy)]
pub struct Cost {
    pub own: u64,
    pub incl: u64, // with everything that it calls
    pub calls: u64,
}
pub type Costs = HashMap<u32, Cost>;

pub fn add(to: &mut Costs, c: &Costs) {
    for (k, v) in c {
        let e = to.entry(*k).or_default();
        *e = Cost { own: e.own + v.own, incl: e.incl + v.incl, calls: e.calls + v.calls };
    }
}

/// cycles by routine: the target of the last JSR that is still open, or the interrupt that is being served; 0 = the main program
#[derive(Default)]
pub struct Calls {
    st: Vec<(u16, u32, u64)>, // S before the call, routine, since
    pub cost: Costs,
}

impl Calls {
    /// what is open goes on, its time counts from now
    pub fn restart(&mut self, now: u64) {
        self.cost.clear();
        for x in &mut self.st {
            x.2 = now;
        }
    }

    /// After a step: op and s from before it, t = when it began; int: it was an interrupt's.
    pub fn step(&mut self, n: &Nes, op: u8, s: u8, t: u64, int: bool) {
        let (now, k) = (n.now(), place(n, n.pc));
        let own = self.st.last().map_or(0, |x| x.1);
        self.cost.entry(if int { k } else { own }).or_default().own += now - t;
        if int || op == 0x20 && n.s == s.wrapping_sub(2) {
            self.cost.entry(k).or_default().calls += 1;
            self.st.push((s as u16, k, if int { t } else { now }));
            return;
        }
        while let Some(&(sp, k, b)) = self.st.last() {
            if (n.s as u16) < sp {
                break;
            }
            self.st.pop();
            if !self.st.iter().any(|x| x.1 == k) {
                self.cost.entry(k).or_default().incl += now - b;
            }
        }
    }
}
