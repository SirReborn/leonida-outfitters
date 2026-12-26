//! Store sign (Leonida Outfitters, 2026-12-22): a small archive with changed models of the player's own game, put into data.rpf
//! where the game's name search finds it. Built on vicerpf's core (MIT); changed in core/src/write.rs: rows without a
//! joaat stay first in name order, entries can be cut out, a model may bring a physical block of another length.
//!   make   <archive.rpf> <inner name64> <out.rpf> <name64[:pattern]=file=virtual size> ...   only these entries, with new contents;
//!          with a pattern: an entry of a new name whose row is a copy of the pattern's (2026-12-23, letters behind the desk)
//!   add    <data.rpf> <out.rpf | toc> <data/name=file.rpf> ...      put archives into a top archive as the game's own stand there
//!   find   <archive.rpf> <inner | -> <path name> <type number>      the game's own search (0x56F130), 32-bit names excluded
//!   rows   <archive.rpf> <inner | -> <name64>                       every column of one entry
//!   raw    <archive.rpf> <inner | -> <name64> <out>                 the stored bytes of one entry
use anyhow::{bail, ensure, Context, Result};
use std::io::Write;
use std::path::{Path, PathBuf};
use vicerpf_core::{exe::Exe, hash, rpf::*, write::*};

fn open(exe: &Exe, p: &str, inner: &str) -> Result<Archive> {
    let a = Archive::open(exe, Path::new(p))?;
    if inner == "-" { return Ok(a); }
    let h = u64::from_str_radix(inner, 16)?;
    let e = a.entries.iter().find(|e| e.name == h && e.ty == Some(0)).context("inner archive not found")?.clone();
    a.nested(exe, &e, inner)
}
/// 0x56F130 with 0x56F250: lower bound over (no joaat and name < wanted), then a walk while joaat is 0 and the name fits.
fn game_find(a: &Archive, name: u64, ty: u8) -> Option<usize> {
    let (mut lo, mut n) = (0usize, a.entries.len());
    while n > 0 {
        let half = n / 2;
        let e = &a.entries[lo + half];
        if e.hash32.unwrap_or(0) == 0 && e.name < name { lo += half + 1; n -= half + 1 } else { n = half }
    }
    while let Some(e) = a.entries.get(lo) {
        if e.hash32.unwrap_or(0) != 0 || e.name != name { return None; }
        if e.ty == Some(ty) { return Some(lo); }
        lo += 1;
    }
    None
}
/// Keeps the first bytes only: the table of contents, without copying the archive.
struct Head(Vec<u8>, usize);
impl Write for Head {
    fn write(&mut self, b: &[u8]) -> std::io::Result<usize> {
        if self.0.len() >= self.1 { return Err(std::io::Error::other("enough")); }
        self.0.extend_from_slice(b); Ok(b.len())
    }
    fn flush(&mut self) -> std::io::Result<()> { Ok(()) }
}
fn main() -> Result<()> {
    let v: Vec<String> = std::env::args().skip(1).collect();
    let s = |i: usize| -> Result<&str> { v.get(i).map(|x| x.as_str()).context("argument missing") };
    let exe = Exe::load(&PathBuf::from(std::env::var("GAME_EXE").context("GAME_EXE is not set")?))?;
    match s(0)? {
        "make" => {
            let a = open(&exe, s(1)?, s(2)?)?;
            let (mut ch, mut like, mut want) = (vec![], vec![], vec![]);
            for x in v.get(4..).context("no entries")? {
                let p: Vec<&str> = x.split('=').collect();
                ensure!(p.len() == 3, "<name64[:name64 of the pattern]=file=virtual size>, not {x}");
                let (n, pat) = p[0].split_once(':').unwrap_or((p[0], p[0]));
                let (pat, only) = match pat.split_once('@') { Some((a, t)) => (a, Some(t.parse::<u8>()?)), None => (pat, None) };
                let n = n.split_once('@').map_or(n, |x| x.0);
                let (name, pat) = (u64::from_str_radix(n, 16)?, u64::from_str_radix(pat, 16)?);
                let hit: Vec<_> = a.entries.iter().filter(|e| e.name == pat && (only.is_none() || e.ty == only)).collect();
                let (bytes, virt) = (std::fs::read(p[1])?, p[2].parse::<u64>()?);
                // a resource without a physical block (a definition file) may grow; a model keeps its virtual size
                ensure!(hit.len() == 1 && (hit[0].virt == virt || hit[0].virt == hit[0].size && virt == bytes.len() as u64), "{}: not one entry with that virtual size", p[0]);
                want.push((name, hit[0].ty, bytes.clone(), Some(virt)));
                let c = Change { name, hash32: hit[0].hash32, ty: hit[0].ty, bytes, raw: false, virt: Some(virt) };
                if name == pat { ch.push(c) } else { ensure!(c.hash32.is_none(), "a new name in an archive with joaats"); like.push((pat, hit[0].ty, c)) }
            }
            ensure!(!want.is_empty(), "no entries");
            let ed = Edits { remove: a.entries.iter().filter(|e| !ch.iter().any(|w| w.name == e.name && w.ty == e.ty)).map(|e| (e.name, e.ty)).collect(), rename: vec![], like };
            rebuild_edit(&exe, &a, ch, &ed, &mut std::fs::File::create(s(3)?)?)?;
            let c = read_back(&exe, Path::new(s(3)?))?;
            ensure!(c.entries.len() == want.len(), "read back: {} entries", c.entries.len());
            for (name, ty, bytes, virt) in &want {
                let e = c.entries.iter().find(|e| e.name == *name && e.ty == *ty).context("read back: entry missing")?;
                ensure!(Some(e.virt) == *virt && c.read(&exe, e)? == *bytes, "read back: {name:016x} differs");
                println!("{name:016x} {} bytes, {} stored, read back the same", bytes.len(), e.stored);
            }
        }
        "add" => {
            let a = Archive::open(&exe, Path::new(s(1)?))?;
            let (mut ours, mut lists): (_, Vec<(u64, u32, Vec<u8>, String)>) = (vec![], vec![]);
            for x in v.get(3..).context("no archives")? {
                let (n, f) = x.split_once('=').context("<data/name>=<file.rpf>")?;
                let bytes = std::fs::read(f)?;
                if let Some(z) = n.strip_suffix(".zmt") {      // a list file (bags of the street, 2026-12-23): found by the joaat of its path
                    ensure!(bytes.get(..4) == Some(b"PSIN"), "{f} is not a list file");
                    ensure!(!a.entries.iter().any(|e| e.name == hash::name64(z) || e.hash32 == Some(hash::joaat(z))), "{n} is already in it");
                    lists.push((hash::name64(z), hash::joaat(z), bytes, n.to_string())); continue;
                }
                let name = hash::name64(n);
                ensure!(bytes.get(..4) == Some(b"9FPR"), "{f} is not an archive");
                ensure!(!a.entries.iter().any(|e| e.name == name) && !ours.iter().any(|o: &(u64, Vec<u8>, String)| o.0 == name), "{n} is already in it");
                ours.push((name, bytes, n.to_string()));
            }
            ensure!(!ours.is_empty(), "no archives");
            let ch = || ours.iter().map(|o| Change { name: o.0, hash32: None, ty: Some(0), bytes: o.1.clone(), raw: false, virt: None })
                .chain(lists.iter().map(|o| Change { name: o.0, hash32: Some(o.1), ty: Some(11), bytes: o.2.clone(), raw: false, virt: None })).collect::<Vec<_>>();
            if s(2)? == "toc" {
                let mut h = Head(vec![], 0x40);
                let _ = rebuild(&exe, &a, ch(), &mut h);
                let es = parse_plain(&h.0)?;
                let mut b = Archive::open(&exe, Path::new(s(1)?))?; b.entries = es;
                for (name, bytes, n) in &ours {
                    let i = b.entries.iter().position(|e| e.name == *name).context("not in the new table")?;
                    ensure!(game_find(&b, *name, 0) == Some(i), "the game's search would not find {n}");
                    println!("table only: {n} is row {i} of {}, {} bytes; the game's search finds it", b.entries.len(), bytes.len());
                }
                let lost = a.entries.iter().filter(|e| e.hash32.is_none()).filter(|e| game_find(&b, e.name, 0).is_none()).count();
                ensure!(lost == 0 && b.entries.len() == a.entries.len() + ours.len(), "{lost} other archives lost");
            } else {
                rebuild(&exe, &a, ch(), &mut std::io::BufWriter::new(std::fs::File::create(s(2)?)?))?;
                let b = read_back(&exe, Path::new(s(2)?))?;
                let mut mine = vec![];
                for (name, bytes, n) in &ours {
                    let i = game_find(&b, *name, 0).with_context(|| format!("the game's search would not find {n}"))?;
                    ensure!(b.read_raw(&b.entries[i])?[..bytes.len()] == bytes[..], "read back: {n} differs");
                    mine.push(i);
                }
                let j: Vec<u32> = b.entries.iter().map(|e| e.hash32.unwrap_or(0)).collect();
                ensure!(j.windows(2).all(|w| w[0] <= w[1]), "the rows are not in joaat order: the game would not find a list file");
                for (_, h, bytes, n) in &lists {
                    let i = j.binary_search(h).ok().with_context(|| format!("the game's search would not find {n}"))?;
                    ensure!(b.read(&exe, &b.entries[i])? == *bytes, "read back: {n} differs");
                    mine.push(i);
                }
                ensure!(b.entries.len() == a.entries.len() + ours.len() + lists.len(), "row count");
                let mut left = b.entries.iter().enumerate().filter(|x| !mine.contains(&x.0)).map(|x| x.1);
                for e in &a.entries {
                    let f = left.next().unwrap();
                    ensure!((e.name, e.ty, e.hash32, e.stored) == (f.name, f.ty, f.hash32, f.stored), "row {:016x} changed", e.name);
                    ensure!(a.read_raw(e)? == b.read_raw(f)?, "entry {:016x} changed", e.name);
                    ensure!(e.hash32.is_some() || game_find(&b, e.name, 0).is_some(), "archive {:016x} would not be found any more", e.name);
                }
                println!("{}: rows {mine:?} of {} are ours; all other {} entries byte for byte the same", s(2)?, b.entries.len(), a.entries.len());
            }
        }
        "find" => {
            let a = open(&exe, s(1)?, s(2)?)?;
            println!("{:016x} {:?}", hash::name64(s(3)?), game_find(&a, hash::name64(s(3)?), s(4)?.parse()?));
        }
        "rows" | "raw" => {
            let a = open(&exe, s(1)?, s(2)?)?;
            let h = u64::from_str_radix(s(3)?, 16)?;
            let i = a.entries.iter().position(|e| e.name == h).context("no such entry")?;
            if s(0)? == "raw" { std::fs::write(s(4)?, a.read_raw(&a.entries[i])?)?; return Ok(()); }
            println!("row {i} {:?}", a.entries[i]);
            for (c, b) in &a.raw_toc(&exe)?.1[i] { println!("  {c:016x} {}", b.iter().map(|x| format!("{x:02x}")).collect::<String>()); }
        }
        x => bail!("unknown command {x}"),
    }
    Ok(())
}
