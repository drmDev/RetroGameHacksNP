//! nesim: finds out where an NES game loses frames, and whether a faster version of it still does the same. Recorded play tests run in a copy
//! of BizHawk's NesHawk, thousands of times faster than there. Called through tools/common/nesim.py, which knows the paths.
mod bench;
mod bot;
mod code;
mod frame;
mod game;
mod games;
mod lock;
mod nes;
mod nest;
mod sim;
mod study;
use nes::Rom;
use std::sync::Arc;

/// runs f on every item, on all processors but three (THREADS=n); the results in order
pub fn par<T: Sync, R: Send>(items: &[T], f: impl Fn(&T) -> R + Sync) -> Vec<R> {
    let n = env("THREADS", std::thread::available_parallelism().map_or(4, |x| x.get().saturating_sub(3).max(1)));
    let next = std::sync::atomic::AtomicUsize::new(0);
    let out = std::sync::Mutex::new((0..items.len()).map(|_| None).collect::<Vec<Option<R>>>());
    std::thread::scope(|s| {
        for _ in 0..n.min(items.len()) {
            s.spawn(|| loop {
                let i = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                if i >= items.len() {
                    break;
                }
                let r = f(&items[i]);
                out.lock().unwrap()[i] = Some(r);
            });
        }
    });
    out.into_inner().unwrap().into_iter().map(|x| x.unwrap()).collect()
}

/// a number from the environment
pub fn env(k: &str, d: usize) -> usize {
    std::env::var(k).ok().map(|x| x.parse().unwrap_or_else(|_| panic!("{}={}: not a number", k, x))).unwrap_or(d)
}

#[cfg(windows)]
extern "system" {
    fn GetCurrentProcess() -> isize;
    fn SetPriorityClass(process: isize, class: u32) -> i32;
}

fn main() {
    // somebody may be playing or working on this PC meanwhile
    #[cfg(windows)]
    unsafe {
        SetPriorityClass(GetCurrentProcess(), 0x40);
    }
    // (`| head` closes the pipe: that's the end, not a fault)
    let hook = std::panic::take_hook();
    std::panic::set_hook(Box::new(move |i| {
        if i.payload().downcast_ref::<String>().is_some_and(|x| x.starts_with("failed printing to stdout")) {
            std::process::exit(0);
        }
        hook(i);
    }));
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (Some(g), Some(mode)) = (a.first(), a.get(1)) else {
        return eprintln!("nesim <game.txt> <mode> ...: see tools/common/nesim.py");
    };
    game::load(g);
    // what follows: ROMs, places in the code (3E:9300-97FF), recordings
    let rest = &a[2..];
    let roms: Vec<Arc<Rom>> = rest.iter().filter(|x| x.to_lowercase().ends_with(".nes")).map(|x| Arc::new(Rom::load(x))).collect();
    let sims: Vec<String> = rest.iter().filter(|x| x.ends_with(".sim")).cloned().collect();
    let words: Vec<&String> = rest.iter().filter(|x| !x.ends_with(".sim") && !x.to_lowercase().ends_with(".nes")).collect();
    let hex = |x: &str| u32::from_str_radix(x, 16).unwrap_or_else(|_| panic!("not a hex number: {}", x));
    let ranges = || words.iter().map(|w| {
        let (b, r) = w.split_once(':').unwrap_or_else(|| panic!("what is '{}'? A place looks like 3E:9300 or 3E:9300-97FF", w));
        let (x, y) = r.split_once('-').unwrap_or((r, r));
        (hex(b) << 16 | hex(x), hex(b) << 16 | hex(y))
    }).collect::<Vec<_>>();
    // (`at`, `after`: the first word is a place)
    let place = || words.first().map(|w| w.split_once(':').unwrap_or_else(|| panic!("what is '{}'? A place looks like 3E:9300", w))).map(|(b, x)| hex(b) << 16 | hex(x)).expect("no place");
    let bytes = |from: usize| words[from.min(words.len())..].iter().flat_map(|w| game::list(w)).collect::<Vec<usize>>();
    match (mode.as_str(), &roms[..]) {
        ("verify", [r]) => bench::verify(r, &sims),
        ("wait", [r]) => bench::wait(r),
        ("boot", [r]) => bench::boot(r),
        ("bench", [r]) => bench::bench(r, &sims),
        ("prof", [r]) => bench::prof(r, &sims),
        ("hot", [r]) => bench::hot(r, &sims, &ranges()),
        ("ram", [r]) => study::ram(r, &bytes(0), &sims),
        ("at", [r]) => study::at(r, place(), &words[1..].iter().map(|x| &x[..]).collect::<Vec<_>>(), &sims),
        ("watch", [r]) => study::watch(r, &bytes(0), &sims),
        ("after", [r]) => study::after(r, place(), &bytes(1), &sims),
        ("flow", [r]) => study::trace(r, &sims),
        ("lock", [a, b]) => lock::lock(a, b, &sims),
        ("call", [a, b]) => lock::call(a, b, place(), &words[1..].iter().map(|x| &x[..]).collect::<Vec<_>>(), &sims),
        ("mutate", [a, b]) => lock::mutate(a, b, &sims),
        ("poison", [r]) => lock::poison(r, &sims),
        ("fuzz", [a, b]) => lock::fuzz(a, b, &sims),
        ("rank", [a, b]) => lock::rank(a, b, &sims),
        ("nest", [a, b]) => nest::nest(a, b, &sims),
        ("play", [a, b]) => bot::play(a, b),
        ("run", [r]) => bot::run(r),
        _ => eprintln!("{} with {} ROM(s): see tools/common/nesim.py", mode, roms.len()),
    }
}
