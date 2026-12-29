//! A test program for tests/wall.rs (built by cargo test, never shipped): one small action per call, so the wall tests
//! run a plain program started directly, as StarkLLM sends commands to the wall. Exit 0 when the action worked, 1 when
//! it was refused (with the reason), 2 for wrong arguments. A path may start with %NAME% (an environment variable).
//!   write <path> <text>      read <path>      list <folder>      env <name>...
//!   sleep <seconds> [path]   (writes the file after sleeping)
//!   spawn <count> <seconds>  (starts copies of itself that sleep; fails when one cannot start)
//!   connect <host> <port>    resolve <host>
//!   reg <HKCU|HKLM> <key> <value>  (a text value of the registry)
use std::process::{exit, Command};
use std::time::Duration;

fn expand(path: &str) -> String {
    if let Some(rest) = path.strip_prefix('%') {
        if let Some((name, tail)) = rest.split_once('%') {
            return format!("{}{tail}", std::env::var(name).unwrap_or_default());
        }
    }
    path.to_string()
}

#[cfg(windows)]
fn reg(hive: &str, key: &str, value: &str) -> Result<String, String> {
    #[link(name = "advapi32")]
    extern "system" {
        fn RegGetValueW(hkey: isize, sub: *const u16, value: *const u16, flags: u32, kind: *mut u32, data: *mut u16, size: *mut u32) -> i32;
    }
    let root: isize = match hive { "HKCU" => 0x8000_0001u32 as i32 as isize, "HKLM" => 0x8000_0002u32 as i32 as isize, _ => return Err("bad hive".into()) };
    let w = |t: &str| t.encode_utf16().chain(Some(0)).collect::<Vec<u16>>();
    let mut buf = vec![0u16; 4096];
    let mut size = (buf.len() * 2) as u32;
    // RRF_RT_REG_SZ
    let e = unsafe { RegGetValueW(root, w(key).as_ptr(), w(value).as_ptr(), 2, std::ptr::null_mut(), buf.as_mut_ptr(), &mut size) };
    if e != 0 {
        return Err(format!("registry {e}"));
    }
    Ok(String::from_utf16_lossy(&buf[..(size as usize / 2).saturating_sub(1)]))
}

#[cfg(not(windows))]
fn reg(_: &str, _: &str, _: &str) -> Result<String, String> {
    Err("no registry here".into())
}

fn done(r: Result<String, String>) -> ! {
    match r {
        Ok(text) => {
            println!("{text}");
            exit(0)
        }
        Err(e) => {
            println!("refused: {e}");
            exit(1)
        }
    }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let arg = |i: usize| a.get(i).cloned().unwrap_or_else(|| {
        eprintln!("missing argument {i}");
        exit(2)
    });
    let err = |e: std::io::Error| e.to_string();
    match arg(1).as_str() {
        "write" => done(std::fs::write(expand(&arg(2)), arg(3)).map(|_| "written".into()).map_err(err)),
        "read" => done(std::fs::read_to_string(expand(&arg(2))).map_err(err)),
        "list" => done(std::fs::read_dir(expand(&arg(2))).map_err(err).map(|d| {
            d.flatten().take(3).map(|e| e.file_name().to_string_lossy().to_string()).collect::<Vec<_>>().join("\n") + "\nlisted"
        })),
        "env" => done(Ok(a[2..].iter().map(|n| std::env::var(n).unwrap_or_default()).collect::<Vec<_>>().join("\n"))),
        "sleep" => {
            std::thread::sleep(Duration::from_secs(arg(2).parse().unwrap_or(1)));
            match a.get(3) {
                Some(p) => done(std::fs::write(expand(p), "late").map(|_| "written".into()).map_err(err)),
                None => done(Ok("slept".into())),
            }
        }
        "spawn" => {
            let me = std::env::current_exe().unwrap_or_default();
            let mut children = Vec::new();
            for i in 0..arg(2).parse::<u32>().unwrap_or(1) {
                match Command::new(&me).args(["sleep", &arg(3)]).spawn() {
                    Ok(c) => children.push(c),
                    Err(e) => {
                        for mut c in children {
                            let _ = c.kill();
                        }
                        done(Err(format!("copy {i} did not start: {e}")));
                    }
                }
            }
            for mut c in children {
                let _ = c.wait();
            }
            done(Ok("spawned".into()))
        }
        "connect" => {
            use std::net::ToSocketAddrs;
            let addrs = (arg(2).as_str(), arg(3).parse::<u16>().unwrap_or(0)).to_socket_addrs().map_err(err);
            done(addrs.and_then(|list| {
                let list: Vec<_> = list.collect();
                list.iter().find_map(|s| std::net::TcpStream::connect_timeout(s, Duration::from_secs(10)).ok())
                    .map(|_| "connected".to_string()).ok_or_else(|| "no connection".to_string())
            }))
        }
        "resolve" => {
            use std::net::ToSocketAddrs;
            done((arg(2).as_str(), 443).to_socket_addrs().map_err(err)
                .and_then(|mut l| l.next().map(|s| s.ip().to_string()).ok_or_else(|| "no address".into())))
        }
        "reg" => done(reg(&arg(2), &arg(3), &arg(4)).map(|v| format!("regvalue {v}"))),
        other => {
            eprintln!("unknown action {other}");
            exit(2)
        }
    }
}
