//! Real runs of the helper on Windows (CI: .github/workflows/terminal-box.yml): PowerShell starts inside the wall,
//! writes only in the project folder, cannot read the home folder or write a drive root or the registry, uses the
//! internet only with the flag, is stopped after its time and by the process limit, and a helper that is killed (a
//! crash) leaves no command running; "close" then takes the rights back and removes the container.
//! Run one at a time: cargo test --release -- --test-threads=1
#![cfg(windows)]

use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

const BOX: &str = env!("CARGO_BIN_EXE_starkllm-box");

struct Place {
    project: PathBuf,
    temp: PathBuf,
    task: String,
}

fn place(name: &str) -> Place {
    let base = std::env::var_os("BOX_TEST_ROOT").map(PathBuf::from).unwrap_or_else(std::env::temp_dir);
    let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().subsec_nanos();
    let id = format!("{name}{}{}", std::process::id(), nanos % 100_000);
    let project = base.join(format!("box-project-{id}"));
    let temp = base.join(format!("box-temp-{id}"));
    std::fs::create_dir_all(&project).unwrap();
    std::fs::create_dir_all(&temp).unwrap();
    // the request takes the long form of the path (no 8.3 names, no \\?\ prefix)
    let long = |p: &Path| p.canonicalize().unwrap().to_string_lossy().trim_start_matches(r"\\?\").to_string();
    Place { project: PathBuf::from(long(&project)), temp: PathBuf::from(long(&temp)), task: format!("Test{id}").chars().filter(|c| c.is_ascii_alphanumeric()).take(32).collect() }
}

fn powershell() -> String {
    let root = std::env::var("SystemRoot").unwrap_or_else(|_| r"C:\Windows".into());
    format!(r"{root}\System32\WindowsPowerShell\v1.0\powershell.exe")
}

fn request(action: &str, p: &Place, network: bool, seconds: u32, processes: u32, script: &str) -> Vec<u8> {
    let ps = powershell();
    let mut f: Vec<String> = vec!["starkllm-box".into(), "1".into(), action.into(), p.task.clone(), p.project.display().to_string(), p.temp.display().to_string(),
        if network { "1" } else { "0" }.into(), seconds.to_string(), "2048".into(), processes.to_string(), "0".into()];
    let args = ["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", &format!("$ErrorActionPreference = 'Stop'; {script}")];
    f.push((args.len() + 1).to_string());
    f.push(ps);
    f.extend(args.iter().map(|a| a.to_string()));
    format!("{}\0", f.join("\0")).into_bytes()
}

fn start(req: &[u8]) -> Child {
    let mut c = Command::new(BOX).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().expect("the helper starts");
    c.stdin.take().unwrap().write_all(req).unwrap();
    c
}

fn call(req: &[u8]) -> (i32, String) {
    let out = start(req).wait_with_output().unwrap();
    (out.status.code().unwrap_or(-1), format!("{}{}", String::from_utf8_lossy(&out.stdout), String::from_utf8_lossy(&out.stderr)))
}

fn open(p: &Place) {
    let (code, out) = call(&request("open", p, false, 60, 16, ""));
    assert_eq!(code, 0, "open: {out}");
}

fn close(p: &Place) {
    let (code, out) = call(&request("close", p, false, 60, 16, ""));
    assert_eq!(code, 0, "close: {out}");
}

fn run(p: &Place, network: bool, script: &str) -> (i32, String) {
    call(&request("run", p, network, 120, 16, script))
}

/// The SIDs of the container entries (S-1-15-2-...) on a folder, read by a PowerShell outside the wall.
fn container_entries(folder: &Path) -> String {
    let script = format!("(Get-Acl -LiteralPath '{}').Access | ForEach-Object {{ try {{ $_.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value }} catch {{ $_.IdentityReference.Value }} }} | Where-Object {{ $_ -like 'S-1-15-2-*' }}", folder.display());
    let out = Command::new(powershell()).args(["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", &script]).output().unwrap();
    String::from_utf8_lossy(&out.stdout).trim().to_string()
}

fn home() -> String {
    std::env::var("USERPROFILE").expect("USERPROFILE")
}

#[test]
fn powershell_starts_inside_and_writes_only_the_project_folder() {
    let p = place("write");
    open(&p);
    assert!(!container_entries(&p.project).is_empty(), "open gives the container rights on the project folder");
    let (code, out) = run(&p, false, "Set-Content -LiteralPath inside.txt -Value hi; Write-Output ok-inside");
    assert_eq!(code, 0, "{out}");
    assert!(out.contains("ok-inside"), "{out}");
    assert!(p.project.join("inside.txt").exists());

    let outside = format!(r"{}\starkllm-box-outside-{}.txt", home(), p.task);
    let (code, out) = run(&p, false, &format!("Set-Content -LiteralPath '{outside}' -Value x"));
    assert_ne!(code, 0, "writing in the home folder must fail: {out}");
    assert!(!Path::new(&outside).exists());

    let root = format!(r"C:\starkllm-box-root-{}.txt", p.task);
    let (code, out) = run(&p, false, &format!("Set-Content -LiteralPath '{root}' -Value x"));
    assert_ne!(code, 0, "writing in a drive root must fail: {out}");
    assert!(!Path::new(&root).exists());

    let (code, out) = run(&p, false, &format!("Get-ChildItem -LiteralPath '{}' -Force | Select-Object -First 1", home()));
    assert_ne!(code, 0, "reading the home folder must fail: {out}");
    let (code, out) = run(&p, false, &format!(r"Get-ChildItem -LiteralPath '{}\.ssh','{}\Documents' -Force", home(), home()));
    assert_ne!(code, 0, "reading private folders must fail: {out}");

    // the registry is only read (Windows PowerShell needs that to start): a new key must fail
    let key = format!(r"HKCU:\Software\StarkLLMBoxTest{}", p.task);
    let (code, out) = run(&p, false, &format!("New-Item -Path '{key}' | Out-Null"));
    let check = format!("if (Test-Path -LiteralPath '{key}') {{ Remove-Item -LiteralPath '{key}'; 'written' }}");
    let left = Command::new(powershell()).args(["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", &check]).output().unwrap();
    assert!(!String::from_utf8_lossy(&left.stdout).contains("written"), "a registry key was written: {out}");
    assert_ne!(code, 0, "writing in the registry must fail: {out}");

    close(&p);
    assert_eq!(container_entries(&p.project), "", "close takes the rights back");
    assert_eq!(container_entries(&p.temp), "", "close takes the rights back");
    let (code, out) = run(&p, false, "Write-Output after");
    assert_eq!(code, 125, "after close nothing runs: {out}");
}

#[test]
fn internet_only_with_the_flag() {
    let p = place("net");
    open(&p);
    let script = "$c = New-Object System.Net.Sockets.TcpClient; $c.Connect('github.com', 443); $c.Close(); Write-Output connected";
    let (code, out) = run(&p, false, script);
    assert_ne!(code, 0, "no internet without the flag: {out}");
    let (code, out) = run(&p, true, script);
    assert_eq!(code, 0, "internet with the flag: {out}");
    assert!(out.contains("connected"));
    close(&p);
}

#[test]
fn stopped_after_its_time_and_by_the_process_limit() {
    let p = place("time");
    open(&p);
    let t = Instant::now();
    let (code, out) = call(&request("run", &p, false, 3, 16, "Start-Sleep -Seconds 60"));
    assert_eq!(code, 124, "{out}");
    assert!(t.elapsed() < Duration::from_secs(30));

    let script = "1..12 | ForEach-Object { Start-Process -FilePath $env:ComSpec -ArgumentList '/c','ping -n 10 127.0.0.1 >nul' -NoNewWindow }";
    let (code, out) = call(&request("run", &p, false, 60, 4, script));
    assert_ne!(code, 0, "more processes than allowed must fail: {out}");
    close(&p);
}

#[test]
fn a_killed_helper_leaves_nothing_running_and_close_cleans_up() {
    let p = place("crash");
    open(&p);
    let mut helper = start(&request("run", &p, false, 120, 16, "Start-Sleep -Seconds 6; Set-Content -LiteralPath late.txt -Value x"));
    std::thread::sleep(Duration::from_millis(2000));
    helper.kill().unwrap(); // the app crashed: the helper is gone without a word
    let _ = helper.wait();
    std::thread::sleep(Duration::from_secs(9));
    assert!(!p.project.join("late.txt").exists(), "the command must end with the helper");

    // the next start of the app closes what the crash left open (terminal-box.js sweep)
    assert!(!container_entries(&p.project).is_empty(), "the crash left the rights in place");
    close(&p);
    assert_eq!(container_entries(&p.project), "");
    let (code, _) = run(&p, false, "Write-Output after");
    assert_eq!(code, 125);
}

#[test]
fn refuses_the_home_folder_and_drive_roots() {
    let p = place("refuse");
    for folder in [home(), r"C:\".to_string(), r"C:\Windows\Temp".to_string()] {
        let bad = Place { project: PathBuf::from(&folder), temp: p.temp.clone(), task: p.task.clone() };
        let (code, out) = call(&request("open", &bad, false, 60, 16, ""));
        assert_eq!(code, 125, "{folder}: {out}");
    }
    let (code, out) = Command::new(BOX).arg("--help").output().map(|o| (o.status.code().unwrap_or(-1), String::from_utf8_lossy(&o.stderr).to_string())).unwrap();
    assert_eq!(code, 125, "no arguments are taken: {out}");
}

fn ps_out(script: &str) -> String {
    let out = Command::new(powershell()).args(["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script]).output().unwrap();
    String::from_utf8_lossy(&out.stdout).trim().to_string()
}

#[test]
fn a_file_with_two_names_stays_read_only_and_a_junction_is_not_entered() {
    let p = place("links");
    let outside = p.project.parent().unwrap().join(format!("box-outside-{}", p.task));
    std::fs::create_dir_all(&outside).unwrap();
    // a file of another project, hard-linked into this one (as pnpm's store and a local git clone do)
    let shared = outside.join("shared.js");
    std::fs::write(&shared, "original").unwrap();
    std::fs::hard_link(&shared, p.project.join("linked.js")).unwrap();
    // a folder elsewhere, reached through a junction inside the project (as npm's file: and workspace links)
    let target = outside.join("target");
    std::fs::create_dir_all(&target).unwrap();
    ps_out(&format!("New-Item -ItemType Junction -Path '{}' -Target '{}' | Out-Null", p.project.join("junction").display(), target.display()));
    assert!(p.project.join("junction").exists());

    open(&p);
    assert_eq!(container_entries(&target), "", "open must not give rights behind a junction");
    let (code, out) = run(&p, false, "Get-Content -LiteralPath linked.js");
    assert_eq!(code, 0, "a shared file can be read: {out}");
    let (code, out) = run(&p, false, "Set-Content -LiteralPath linked.js -Value changed");
    assert_ne!(code, 0, "a shared file cannot be changed: {out}");
    assert_eq!(std::fs::read_to_string(&shared).unwrap(), "original");
    let (code, out) = run(&p, false, r"Set-Content -LiteralPath junction\new.txt -Value x");
    assert_ne!(code, 0, "nothing can be written behind the junction: {out}");
    assert!(!target.join("new.txt").exists());

    close(&p);
    assert_eq!(container_entries(&shared), "", "close takes the read right back from the shared file");
    assert_eq!(container_entries(&target), "");
}

#[test]
fn a_folder_named_by_an_alias_is_refused() {
    let p = place("alias");
    let as_written = |folder: String| Place { project: PathBuf::from(folder), temp: p.temp.clone(), task: p.task.clone() };
    // a trailing dot, which Windows drops
    let (code, out) = call(&request("open", &as_written(format!("{}.", p.project.display())), false, 60, 16, ""));
    assert_eq!(code, 125, "trailing dot: {out}");
    // a junction as the project folder itself
    let j = p.project.parent().unwrap().join(format!("box-junction-{}", p.task));
    ps_out(&format!("New-Item -ItemType Junction -Path '{}' -Target '{}' | Out-Null", j.display(), p.project.display()));
    let (code, out) = call(&request("open", &as_written(j.display().to_string()), false, 60, 16, ""));
    assert_eq!(code, 125, "junction: {out}");
    // the short (8.3) name, where this drive has them
    let short = ps_out(&format!("(New-Object -ComObject Scripting.FileSystemObject).GetFolder('{}').ShortPath", p.project.display()));
    if !short.is_empty() && !short.eq_ignore_ascii_case(&p.project.display().to_string()) {
        let (code, out) = call(&request("open", &as_written(short.clone()), false, 60, 16, ""));
        assert_eq!(code, 125, "8.3 name {short}: {out}");
    } else {
        eprintln!("no 8.3 names on this drive: that part is not tested here");
    }
    // the real path opens
    open(&p);
    close(&p);
}

#[test]
fn no_name_lookup_without_the_flag() {
    let p = place("dns");
    open(&p);
    let script = "[System.Net.Dns]::GetHostAddresses('github.com') | Select-Object -First 1 | ForEach-Object { $_.ToString() }";
    let (code, out) = run(&p, false, script);
    assert_ne!(code, 0, "names must not be looked up without the internet yes: {out}");
    let (code, out) = run(&p, true, script);
    assert_eq!(code, 0, "with the yes they are: {out}");
    close(&p);
}

#[test]
fn the_command_gets_a_home_folder_inside_the_temp_folder() {
    let p = place("home");
    open(&p);
    let (code, out) = run(&p, false, "Write-Output $env:USERPROFILE; Write-Output $env:HOME; Set-Content -LiteralPath (Join-Path $env:USERPROFILE 'probe.txt') -Value x");
    assert_eq!(code, 0, "{out}");
    let home = format!(r"{}\home", p.temp.display());
    assert!(out.lines().filter(|l| l.trim().eq_ignore_ascii_case(&home)).count() >= 2, "{out}");
    assert!(Path::new(&home).join("probe.txt").exists());
    close(&p);
}

#[test]
fn an_open_that_cannot_finish_takes_everything_back_and_runs_nothing() {
    let p = place("rollback");
    for i in 0..50 {
        std::fs::write(p.project.join(format!("f{i}.txt")), "x").unwrap();
    }
    // one entry whose rights the helper cannot change (only read for its owner and everyone): the walk fails there
    let locked = p.project.join("locked.txt");
    std::fs::write(&locked, "x").unwrap();
    let out = Command::new("icacls").arg(&locked).args(["/inheritance:r", "/grant:r", "*S-1-3-4:(R)", "*S-1-1-0:(R)"]).output().unwrap();
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stdout));

    let (code, out) = call(&request("open", &p, false, 60, 16, ""));
    assert_eq!(code, 125, "open must fail: {out}");
    assert!(out.contains("taken back"), "{out}");
    assert_eq!(container_entries(&p.project), "", "nothing stays on the project folder");
    assert_eq!(container_entries(&p.project.join("f0.txt")), "", "nor on the files walked before the failure");
    assert_eq!(container_entries(&p.project.join("f49.txt")), "");
    assert_eq!(container_entries(&p.temp), "");
    let (code, out) = run(&p, false, "Write-Output ran");
    assert_eq!(code, 125, "no command runs after a failed open: {out}");
    // the close the app sends next (terminal-box.js) also succeeds: the locked file never got a right
    close(&p);
}

#[test]
fn the_task_temp_folder_may_be_in_the_default_temp_folder() {
    // as on a normal PC: the project elsewhere, the temp folder in %LOCALAPPDATA%\Temp (desktop/terminal-box.js)
    let p = place("deftemp");
    let system = std::env::temp_dir().canonicalize().unwrap().to_string_lossy().trim_start_matches(r"\\?\").to_string();
    // the real default, not the CI folder (BOX_TEST_ROOT): fail loudly if this computer's temp folder is elsewhere
    assert!(system.to_lowercase().contains(r"\appdata\local\temp"), "the default temp folder is expected in the local app data: {system}");
    let own = PathBuf::from(format!(r"{system}\starkllm-box-T{}", p.task.to_lowercase()));
    std::fs::create_dir_all(&own).unwrap();
    let q = Place { project: p.project.clone(), temp: own.clone(), task: p.task.clone() };
    open(&q);
    let (code, out) = run(&q, false, "Set-Content -LiteralPath (Join-Path $env:TEMP 'probe.txt') -Value x; Write-Output ok");
    assert_eq!(code, 0, "{out}");
    assert!(own.join("probe.txt").exists());
    close(&q);
    assert_eq!(container_entries(&own), "");

    // any other folder there, or one that already holds something, is refused
    let other = PathBuf::from(format!(r"{system}\box-other-{}", p.task));
    std::fs::create_dir_all(&other).unwrap();
    let (code, out) = call(&request("open", &Place { project: p.project.clone(), temp: other, task: p.task.clone() }, false, 60, 16, ""));
    assert_eq!(code, 125, "another folder in the temp folder: {out}");
    let full = PathBuf::from(format!(r"{system}\starkllm-box-T{}x", p.task.to_lowercase()));
    std::fs::create_dir_all(&full).unwrap();
    std::fs::write(full.join("left.txt"), "x").unwrap();
    let (code, out) = call(&request("open", &Place { project: p.project.clone(), temp: full, task: p.task.clone() }, false, 60, 16, ""));
    assert_eq!(code, 125, "a temp folder that is not empty: {out}");
}
