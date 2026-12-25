//! .sim files (made by `nesim.py <game> sims`): a NesHawk savestate, the recorded pads that follow it and the recorded RAM hashes.
use crate::code::{cycles, length};
use crate::game::game;
use crate::nes::{Nes, Rom};
use std::collections::HashMap;
use std::sync::Arc;

pub struct Sim {
    f: HashMap<String, String>,
    pub input: Vec<[u8; 2]>,
    pub hashes: Vec<(usize, String)>,
    pub name: String, // <session>/<segment>
}

fn unhex(s: &str) -> Vec<u8> {
    s.as_bytes().chunks_exact(2).map(|x| u8::from_str_radix(std::str::from_utf8(x).unwrap(), 16).unwrap()).collect()
}

/// recorded bits: A B Down Left Right Select Start Up -> pad order A B Select Start Up Down Left Right
fn pad(v: u32) -> u8 {
    [0, 1, 5, 6, 7, 2, 3, 4].iter().enumerate().map(|(i, m)| ((v >> i & 1) as u8) << m).sum()
}

impl Sim {
    pub fn load(path: &str) -> Sim {
        let t = std::fs::read_to_string(path).unwrap_or_else(|e| panic!("{}: {}", path, e));
        let mut s = Sim { f: HashMap::new(), input: vec![], hashes: vec![], name: String::new() };
        for l in t.lines() {
            let (k, v) = l.split_once(' ').unwrap_or((l, ""));
            match k {
                "input" => s.input = v.split_whitespace().map(|x| u32::from_str_radix(x, 16).unwrap()).map(|x| [pad(x), pad(x >> 8)]).collect(),
                "hash" => {
                    let (a, b) = v.split_once(' ').unwrap();
                    s.hashes.push((a.parse().unwrap(), b.to_string()))
                }
                _ => {
                    s.f.insert(k.to_string(), v.to_string());
                }
            }
        }
        // (<session>/sim/<segment>.sim)
        let p: Vec<_> = std::path::Path::new(path).with_extension("").iter().map(|x| x.to_string_lossy().to_string()).filter(|x| x != "sim").collect();
        s.name = p[p.len().saturating_sub(2)..].join("/");
        s
    }

    fn n(&self, k: &str) -> u64 {
        let v = self.f.get(k).unwrap_or_else(|| panic!("{}: no {} in the state", self.name, k));
        u64::from_str_radix(&v[v.len().saturating_sub(16)..], 16).unwrap()
    }

    fn fill(&self, k: &str, to: &mut [u8]) {
        let v = self.f.get(k).map(|x| unhex(x)).unwrap_or_default();
        let n = v.len().min(to.len());
        to[..n].copy_from_slice(&v[..n]);
    }

    fn board(&self, m: &mut Nes) {
        let b = |k: &str| self.n(&format!("Board.{}", k));
        self.fill("Board._wram", &mut m.wram);
        if m.rom.mapper == 4 {
            m.cmd = b("cmd") as u8;
            self.fill("Board.regs", &mut m.regs);
            m.mirror = b("mirror") as u8;
            m.irq_latch = b("irq_reload") as u8;
            m.irq_cnt = b("irq_counter") as u8;
            m.irq = b("irq_pending") != 0;
            m.irq_en = b("irq_enable") != 0;
            m.irq_reload = b("irq_reload_flag") != 0;
            m.a12 = b("a12_old") != 0;
            m.sep = b("separator_counter") as u8;
            m.irqcd = b("irq_countdown") as u8;
            m.just = b("just_cleared") as u8 | (b("just_cleared_pending") as u8) << 1;
            m.map();
            return;
        }
        self.fill("Board._vram", &mut m.cram);
        m.mirror = match [0, 1, 2, 3].map(|i| b(&format!("mirroring{}", i)) as u8) {
            [0, 1, 0, 1] => 0,
            [0, 0, 1, 1] => 1,
            [x, ..] => 2 + x,
        };
        match m.rom.mapper {
            1 => {
                m.regs[0] = [2, 3, 0, 1][m.mirror as usize] | (b("prg_slot") << 2 | b("prg_mode") << 3 | b("chr_mode") << 4) as u8;
                (m.regs[1], m.regs[2], m.regs[3]) = (b("chr_0") as u8, b("chr_1") as u8, b("prg") as u8);
                m.cmd = b("shift_count") as u8;
                m.regs[7] = (b("shift_val") >> (5 - m.cmd)) as u8;
            }
            2 => m.regs[0] = b("prg") as u8,
            3 => m.regs[0] = b("chr") as u8,
            7 => m.regs[0] = b("prg") as u8 | (m.mirror & 1) << 4,
            66 => m.regs[0] = (b("prg") << 4 | b("chr")) as u8,
            _ => {}
        }
        m.map();
    }

    /// the machine at the start of the recording; None: the CPU doesn't wait for the next picture there
    pub fn nes(&self, rom: Arc<Rom>) -> Option<Nes> {
        let mut m = Nes::new(rom);
        self.board(&mut m);
        let c = |k: &str| self.n(&format!("MOS6502X.{}", k));
        m.a = c("A") as u8;
        m.x = c("X") as u8;
        m.y = c("Y") as u8;
        m.s = c("S") as u8;
        m.set_flags(c("P") as u8);
        m.fi_now = m.fi;
        m.fi = c("iflag_pending") as u8;
        m.need_nmi = c("NMI") != 0;
        m.branch_hack = c("branch_irq_hack") != 0;
        m.rdy = c("RDY") != 0;
        m.rdy_freeze = c("rdy_freeze") != 0;
        m.cyc = c("TotalExecutedCycles");
        let p = |k: &str| self.n(&format!("NES.{}", k));
        assert!(p("status.sl") == 0xF2 && p("status.cycle") == 0, "{}: not at the start of vblank", self.name);
        self.fill("NES.ram", &mut m.ram);
        self.fill("NES.CIRAM", &mut m.ciram);
        self.fill("NES.PALRAM", &mut m.pal);
        self.fill("NES.OAM", &mut m.oam);
        let mut so = [0; 32];
        self.fill("NES.soam", &mut so);
        for i in 0..8 {
            m.sline[i] = [0, so[4 * i + 1], so[4 * i + 2], so[4 * i + 3], 0, 0];
        }
        m.v = (p("fv") << 12 | p("v") << 11 | p("h") << 10 | p("vt") << 5 | p("ht")) as u16;
        m.t = (p("_fv") << 12 | p("_v") << 11 | p("_h") << 10 | p("_vt") << 5 | p("_ht")) as u16;
        m.fx = p("fh") as u8;
        m.w = p("vtoggle") != 0;
        m.vbuf = p("VRAMBuffer") as u8;
        m.ctrl = p("reg_2000.Value") as u8;
        m.mask = p("reg_2001.Value") as u8;
        m.on = (p("show_bg_new") << 3 | p("show_obj_new") << 4) as u8;
        m.inst2001 = p("install_2001") as u8;
        m.inst2006 = p("install_2006") as u8;
        m.oam_addr = p("reg_2003") as u8;
        m.status = (p("Reg2002_vblank_active") << 7 | p("Reg2002_objhit") << 6 | p("Reg2002_objoverflow") << 5) as u8;
        m.nmi_dest = p("nmi_destiny") != 0;
        m.nmi_pend = p("NMI_PendingInstructions") as u8;
        m.idle = p("idleSynch") != 0;
        m.even_odd = p("evenOddDestiny") != 0;
        m.lead = 3 - p("cpu_stepcounter") as u8;
        m.oam_on = p("oam_dma_exec") != 0;
        m.oam_i = p("oam_dma_index") as u16;
        m.oam_a = p("oam_dma_addr") as u16;
        m.oam_b = p("oam_dma_byte") as u8;
        m.oam_dead = p("cpu_deadcounter") as u8;
        m.realign = p("dmc_realign") != 0;
        m.reread = p("reread_trigger") != 0;
        m.rr = ["do_the_reread_2002", "do_the_reread_2007", "do_the_reread_cont_1", "do_the_reread_cont_2", "reread_opp_4017", "reread_opp_4016"].map(|k| p(k) as u8);
        m.dmc_exec = p("dmc_dma_exec") != 0;
        m.dmc_cd = p("dmc_dma_countdown") as u32 as i32 as i8;
        m.dmc_chk = p("DMC_RDY_check") as u32 as i32 as i8;
        m.dmc_recd = p("dmc_reload_countdown") as u8;
        m.dmc_cfw = p("call_from_write") != 0;
        let d = |k: &str| self.n(&format!("DMC.{}", k));
        m.dmc_loop = d("loop_flag") != 0;
        m.dmc_rate = d("timer_reload") as u16;
        m.dmc_timer = d("timer") as u16;
        m.dmc_ua = d("user_address") as u16;
        m.dmc_ul = d("user_length") as u16;
        m.dmc_addr = d("sample_address") as u16;
        m.dmc_len = d("sample_length") as u16;
        m.dmc_buf = d("sample_buffer") as u8;
        m.dmc_full = d("sample_buffer_filled") != 0;
        m.dmc_bits = d("out_bits_remaining") as u8;
        m.dmc_silent = d("out_silence") != 0;
        m.dmc_g1 = d("fill_glitch") != 0;
        m.dmc_g2 = d("fill_glitch_2") != 0;
        m.dmc_g2_end = d("fill_glitch_2_end") != 0;
        m.dmc_off = d("pending_disable") != 0;
        m.dmc_delay = d("delay") as u8;
        m.busy = m.dmc_recd > 0 || m.reread || !m.rdy;
        m.special = true;
        // The CPU is inside an instruction of the wait loop. If the instruction is complete the next one follows, else we go back to its
        // start, with the cycles already spent left out.
        let (pc, op, mi) = (c("PC") as u16, c("opcode"), c("mi") as u32);
        let len = if op > 0xFF { 2 } else { cycles(op as u8) }; // (0x101-: what is left of a taken branch)
        if op == 0x100 || mi + 1 >= len {
            m.pc = pc;
            m.fi = m.fi_now;
            return game().waits(pc).then_some(m);
        }
        m.no_poll = true;
        let mut starts = vec![];
        for &(a, b) in &game().wait {
            let mut p = a;
            while p <= b {
                starts.push(p);
                p += length(m.peek(p));
            }
        }
        if op > 0x100 {
            // a taken branch: the opcode and the offset are read
            m.pc = pc.wrapping_sub(2);
            m.skip_cycles = mi + 2;
            return starts.contains(&m.pc).then_some(m);
        }
        m.pc = *starts.iter().rev().find(|&&a| a < pc && m.peek(a) == op as u8).or_else(|| starts.iter().rev().find(|&&a| m.peek(a) == op as u8))?;
        m.skip_cycles = mi + 1;
        // a shift that has already changed the carry: the old one is in the new value
        if mi == 3 && op == 0x26 {
            m.fc = c("alu_temp") as u8 & 1;
        }
        if mi == 3 && op == 0x66 {
            m.fc = c("alu_temp") as u8 >> 7;
        }
        Some(m)
    }
}

pub fn sha256(d: &[u8]) -> String {
    let mut k = [0u32; 64];
    let mut h = [0u32; 8];
    let (mut n, mut c) = (2u32, 0);
    let frac = |x: f64| ((x - x.floor()) * 4294967296.0) as u32;
    while c < 64 {
        if (2..n).take_while(|i| i * i <= n).all(|i| n % i != 0) {
            if c < 8 {
                h[c] = frac((n as f64).sqrt());
            }
            k[c] = frac((n as f64).cbrt());
            c += 1;
        }
        n += 1;
    }
    let mut m = d.to_vec();
    m.push(0x80);
    while m.len() % 64 != 56 {
        m.push(0);
    }
    m.extend_from_slice(&((d.len() as u64) * 8).to_be_bytes());
    for b in m.chunks(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([b[4 * i], b[4 * i + 1], b[4 * i + 2], b[4 * i + 3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let mut v = h;
        for i in 0..64 {
            let s1 = v[4].rotate_right(6) ^ v[4].rotate_right(11) ^ v[4].rotate_right(25);
            let ch = (v[4] & v[5]) ^ (!v[4] & v[6]);
            let t1 = v[7].wrapping_add(s1).wrapping_add(ch).wrapping_add(k[i]).wrapping_add(w[i]);
            let s0 = v[0].rotate_right(2) ^ v[0].rotate_right(13) ^ v[0].rotate_right(22);
            let t2 = s0.wrapping_add((v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]));
            v = [t1.wrapping_add(t2), v[0], v[1], v[2], v[3].wrapping_add(t1), v[4], v[5], v[6]];
        }
        for i in 0..8 {
            h[i] = h[i].wrapping_add(v[i]);
        }
    }
    h.iter().map(|x| format!("{:08X}", x)).collect()
}
