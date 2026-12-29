//! starkllm-box: runs one terminal command of StarkLLM's task assistant walled off (design: owner decisions of
//! 26 Dec 2026). It reads one request on stdin (desktop/sandbox-core.js `encodeRequest`), never anything from its own
//! command line. The command's output goes straight to this program's stdout and stderr; the exit code is the
//! command's, or 124 (stopped after its time) or 125 (the wall could not be set up: nothing was run).
//! SPIKE: not built into the app. The request part is tested everywhere (cargo test); the Windows part in review.
mod places;
mod request;
#[cfg(windows)]
mod winacl;
#[cfg(windows)]
mod winapi;
#[cfg(windows)]
mod windows;
#[cfg(windows)]
mod winpath;

use std::io::Read;

pub const EXIT_TIMEOUT: u32 = 124;
pub const EXIT_BOX: u32 = 125;

fn fail(msg: &str) -> ! {
    eprintln!("starkllm-box: {msg}");
    std::process::exit(EXIT_BOX as i32);
}

fn main() {
    if std::env::args_os().len() > 1 {
        fail("takes no arguments; the request comes on stdin");
    }
    let mut input = Vec::new();
    if std::io::stdin().take(request::MAX_INPUT as u64 + 1).read_to_end(&mut input).is_err() {
        fail("the request could not be read");
    }
    // the textual check of src/request.rs; the real one (src/winpath.rs) asks Windows itself at "open"
    let windir = std::env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".into());
    let req = match request::parse(&input, &windir) {
        Ok(r) => r,
        Err(e) => fail(&e),
    };
    #[cfg(windows)]
    {
        match windows::run(&req) {
            Ok(code) => std::process::exit(code as i32),
            Err(e) => fail(&e),
        }
    }
    #[cfg(not(windows))]
    {
        let _ = req;
        fail("this program walls off commands on Windows only");
    }
}
