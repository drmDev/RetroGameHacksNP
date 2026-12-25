//! What only one game has: the bot that plays it, and states that `fuzz` brings about but the game never does. Chosen by the `code` line.
use crate::bot::Bot;
use crate::game::game;
use crate::nes::Nes;
mod tmnt3;

/// something about to happen in the old ROM that can't be in normal play (`lock` shows that it isn't)
pub fn impossible(m: &Nes) -> Option<String> {
    match &game().code[..] {
        "tmnt3" => tmnt3::impossible(m),
        _ => None,
    }
}

/// game number n of the bot, from power-on
pub fn bot(n: usize) -> Box<dyn Bot> {
    match &game().code[..] {
        "tmnt3" => Box::new(tmnt3::Turtle::new(n)),
        c => panic!("no bot for '{}': write one in games/ (like tmnt3.rs) and name it in the 'code' line", c),
    }
}
