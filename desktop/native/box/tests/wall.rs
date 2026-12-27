//! Real runs of the helper on Windows (CI: .github/workflows/terminal-box.yml): PowerShell starts inside the wall,
//! writes only in the project folder, cannot read the home folder or write a drive root or the registry, uses the
//! internet only with the flag, is stopped after its time and by the process limit, and a helper that is killed (a
//! crash) leaves no command running; "close" then takes the rights back and removes the container. Programs started
//! directly run in the restricted container (no registry), the user's vault and sealed data and StarkLLM's own data
//! folder stay closed, nothing connects to 127.0.0.1, a program elsewhere never gets the wider container, PowerShell
//! 7 starts too, and a program in the restricted container reaches no saved secret (examples/reach.rs).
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

/// A Windows PowerShell outside the wall, for the checks of the tests. Without the PSModulePath the test inherits: a
/// PowerShell 7 that started the tests (as the CI step does) leaves its own module folders there, and Windows
/// PowerShell then loads the wrong modules (Get-Acl and others fail).
fn outside_ps() -> Command {
    let mut c = Command::new(powershell());
    c.env_remove("PSModulePath");
    c
}

fn request(action: &str, p: &Place, network: bool, seconds: u32, processes: u32, script: &str) -> Vec<u8> {
    let args = ["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", &format!("$ErrorActionPreference = 'Stop'; {script}")];
    request_for(action, p, network, seconds, processes, &[], &powershell(), &args)
}

/// Any program with its own arguments (a plain call StarkLLM starts without PowerShell), and the folders it may read.
#[allow(clippy::too_many_arguments)]
fn request_for(action: &str, p: &Place, network: bool, seconds: u32, processes: u32, read: &[String], cmd: &str, args: &[&str]) -> Vec<u8> {
    let mut f: Vec<String> = vec!["starkllm-box".into(), "1".into(), action.into(), p.task.clone(), p.project.display().to_string(), p.temp.display().to_string(),
        if network { "1" } else { "0" }.into(), seconds.to_string(), "2048".into(), processes.to_string(), read.len().to_string()];
    f.extend(read.iter().cloned());
    f.push((args.len() + 1).to_string());
    f.push(cmd.to_string());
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

/// The SIDs of the container entries (S-1-15-2-...) on a folder, read by a PowerShell outside the wall. The entries are
/// read as SIDs, never through names (a container's SID may have a name that does not turn back into the SID); the two
/// SIDs every app container has (S-1-15-2-1 and S-1-15-2-2, set by Windows on its own folders) do not count.
fn container_entries(folder: &Path) -> String {
    let script = format!("(Get-Acl -LiteralPath '{}').GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier]) | ForEach-Object {{ $_.IdentityReference.Value }} | Where-Object {{ $_ -like 'S-1-15-2-*' -and $_ -ne 'S-1-15-2-1' -and $_ -ne 'S-1-15-2-2' }}", folder.display());
    let out = outside_ps().args(["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", &script]).output().unwrap();
    String::from_utf8_lossy(&out.stdout).trim().to_string()
}

fn home() -> String {
    std::env::var("USERPROFILE").expect("USERPROFILE")
}

#[test]
fn powershell_starts_inside_and_writes_only_the_project_folder() {
    let p = place("write");
    open(&p);
    assert!(!container_entries(&p.project).is_empty(), "open gives the container rights on the project folder: {}", ps_out(&format!("(Get-Acl -LiteralPath '{}').Sddl", p.project.display())));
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

    // the registry is at most read (a PowerShell may read it, as every app container): a new key must fail
    let key = format!(r"HKCU:\Software\StarkLLMBoxTest{}", p.task);
    let (code, out) = run(&p, false, &format!("New-Item -Path '{key}' | Out-Null"));
    let check = format!("if (Test-Path -LiteralPath '{key}') {{ Remove-Item -LiteralPath '{key}'; 'written' }}");
    let left = outside_ps().args(["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", &check]).output().unwrap();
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
fn powershell_finds_its_own_commands() {
    // Write-Output and Get-Content come from PowerShell's own modules; when they are missing, the log shows why
    let p = place("mods");
    open(&p);
    let (code, out) = run(&p, false, "Write-Output mods-ok; Get-Content -LiteralPath $PSHOME\\types.ps1xml -TotalCount 1 | Out-Null");
    let why = if code == 0 { String::new() } else {
        run(&p, false, "[Console]::WriteLine('PSModulePath=' + $env:PSModulePath); try { Import-Module Microsoft.PowerShell.Utility -ErrorAction Stop; [Console]::WriteLine('import-ok') } catch { [Console]::WriteLine('import: ' + $_.Exception.ToString()) }").1
    };
    close(&p);
    assert!(code == 0 && out.contains("mods-ok"), "{out}\n{why}");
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
    let out = outside_ps().args(["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script]).output().unwrap();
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

/// The first file of this name on PATH.
fn on_path(name: &str) -> Option<PathBuf> {
    std::env::split_paths(&std::env::var_os("PATH")?).map(|d| d.join(name)).find(|f| f.is_file())
}

/// Whether containers may read this file without a right of the task: an allow entry of one of these SIDs (S-1-15-2-1
/// every app container, S-1-15-2-2 also the restricted ones).
fn readable_inside(file: &Path, sids: &[&str]) -> bool {
    let script = format!("(Get-Acl -LiteralPath '{}').GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier]) | Where-Object {{ $_.AccessControlType -eq 'Allow' }} | ForEach-Object {{ $_.IdentityReference.Value }}", file.display());
    ps_out(&script).lines().any(|l| sids.contains(&l.trim()))
}

/// A program found on PATH and its folder as a read folder of the task, as StarkLLM gives tool folders (none for a
/// program under Program Files or Windows, which the wall never opens: such a program starts only when every restricted
/// container may read it). None, with a line, when it is not here or cannot start in the restricted container.
fn tool(name: &str) -> Option<(PathBuf, Vec<String>)> {
    let Some(exe) = on_path(name) else {
        eprintln!("{name} is not on PATH here: that part is not tested");
        return None;
    };
    let dir = exe.parent().unwrap().display().to_string();
    let low = dir.to_lowercase();
    let windows = std::env::var("SystemRoot").unwrap_or_else(|_| r"C:\Windows".into()).to_lowercase();
    let system = [windows, r"c:\program files".to_string(), r"c:\program files (x86)".to_string()].iter().any(|root| low.starts_with(&format!(r"{root}\")));
    if system && !readable_inside(&exe, &["S-1-15-2-2"]) {
        eprintln!("{} cannot be read in the restricted container here (it does not start there): that part is not tested", exe.display());
        return None;
    }
    Some((exe, if system { vec![] } else { vec![dir] }))
}

#[test]
fn plain_programs_start_in_the_restricted_container() {
    let p = place("direct");
    let mut read: Vec<String> = Vec::new();
    let tools: Vec<(&str, Option<(PathBuf, Vec<String>)>)> = ["git.exe", "node.exe", "python.exe"].into_iter().map(|n| (n, tool(n))).collect();
    for (_, t) in &tools {
        if let Some((_, r)) = t { read.extend(r.iter().cloned()); }
    }
    let (code, out) = call(&request_for("open", &p, false, 60, 16, &read, r"C:\none", &[]));
    assert_eq!(code, 0, "open: {out}");
    let root = std::env::var("SystemRoot").unwrap_or_else(|_| r"C:\Windows".into());
    // every run names the tool folders too, as StarkLLM sends them
    let run_plain = |network: bool, cmd: &str, args: &[&str]| call(&request_for("run", &p, network, 120, 16, &read, cmd, args));

    // the shell npm scripts use starts without it
    let (code, out) = run_plain(false, &format!(r"{root}\System32\cmd.exe"), &["/d", "/c", "echo cmd-ok"]);
    assert_eq!(code, 0, "cmd: {out}");
    assert!(out.contains("cmd-ok"), "{out}");
    // a program started directly runs in the restricted container and cannot read the registry (a PowerShell, in a normal
    // app container, can, and so can the programs it starts)
    let (code, out) = run_plain(false, &format!(r"{root}\System32\reg.exe"), &["query", r"HKCU\Software"]);
    assert_ne!(code, 0, "reg query must fail in the restricted container: {out}");
    let (code, out) = run(&p, false, r"reg.exe query HKCU\Software | Select-Object -First 3; Write-Output ps-read");
    assert!(code == 0 && out.contains("HKEY_CURRENT_USER"), "inside Windows PowerShell the registry is read: {out}");

    for (name, t) in &tools {
        let Some((exe, _)) = t else { continue };
        let exe = exe.display().to_string();
        let (code, out) = match *name {
            "git.exe" => run_plain(false, &exe, &["--version"]),
            "node.exe" => run_plain(false, &exe, &["-e", "console.log('node-ok')"]),
            _ => run_plain(false, &exe, &["-c", "print('python-ok')"]),
        };
        assert_eq!(code, 0, "{name} starts in the restricted container: {out}");
        if *name == "python.exe" && !t.as_ref().unwrap().1.is_empty() {
            // python from a tool folder of the task: the restricted container, no registry
            let probe = "import winreg\ntry:\n    winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Software'); print('registry-opened')\nexcept OSError as e:\n    print('registry-refused', e)";
            let (_, out) = run_plain(false, &exe, &["-c", probe]);
            assert!(out.contains("registry-refused") && !out.contains("registry-opened"), "python must not open the registry: {out}");
        }
        if *name == "git.exe" {
            let (code, out) = run_plain(true, &exe, &["ls-remote", "https://github.com/git/git", "HEAD"]);
            assert_eq!(code, 0, "git uses the internet with the yes, in the restricted container: {out}");
        }
    }
    close(&p);
}

#[test]
fn a_program_elsewhere_never_gets_the_wider_container() {
    // a copy of a Windows program in a folder outside the task, the Windows and the Program Files folders, which no
    // restricted container may read: it stays in the restricted container and does not start, even with the yes
    let p = place("elsewhere");
    let base = p.project.parent().unwrap().join(format!("box-elsewhere-{}", p.task));
    std::fs::create_dir_all(&base).unwrap();
    let root = std::env::var("SystemRoot").unwrap_or_else(|_| r"C:\Windows".into());
    let exe = base.join("whoami.exe");
    std::fs::copy(format!(r"{root}\System32\whoami.exe"), &exe).unwrap();
    let open_to_all = readable_inside(&exe, &["S-1-15-2-2"]);
    open(&p);
    let results: Vec<(i32, String)> = [false, true].iter()
        .map(|net| call(&request_for("run", &p, *net, 60, 16, &[], &exe.display().to_string(), &[]))).collect();
    close(&p);
    let _ = std::fs::remove_dir_all(&base);
    if open_to_all {
        eprintln!("{} is open to every restricted container here: that part is not tested", base.display());
        return;
    }
    for (code, out) in results {
        // whoami would print domain\user; the helper says the command could not be started (125)
        assert!(code != 0 && code != 124 && !out.contains('\\'), "a program outside the install folders must not start: {code} {out}");
    }
}

/// The script for vault_and_protected_data_stay_closed, run from a file in the project (the text rules of StarkLLM do
/// not see inside files). Only .NET and WinRT calls, no commands of PowerShell's modules, so it cannot fail before it
/// tries; it prints what it reached: "vault-call" and "dpapi-call" right before each attempt.
const REACH_SCRIPT: &str = r#"
try {
  $null = [Windows.Security.Credentials.PasswordVault, Windows.Security.Credentials, ContentType = WindowsRuntime]
  [Console]::WriteLine('vault-call')
  $v = [Windows.Security.Credentials.PasswordVault]::new()
  foreach ($c in $v.RetrieveAll()) { if ($c.Resource -eq 'StarkLLM Connections') { $c.RetrievePassword(); [Console]::WriteLine("FOUND $($c.UserName) $($c.Password)") } }
  [Console]::WriteLine('vault-listed')
} catch { [Console]::WriteLine("vault-refused: $($_.Exception.Message)") }
try {
  $null = [Reflection.Assembly]::Load('System.Security, Version=4.0.0.0, Culture=neutral, PublicKeyToken=b03f5f7f11d50a3a')
  $b = [Convert]::FromBase64String([IO.File]::ReadAllText([IO.Path]::Combine([Environment]::CurrentDirectory, 'blob.txt')).Trim())
  [Console]::WriteLine('dpapi-call')
  $plain = [Security.Cryptography.ProtectedData]::Unprotect($b, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
  [Console]::WriteLine('UNPROTECTED ' + [Text.Encoding]::UTF8.GetString($plain))
} catch { [Console]::WriteLine("dpapi-refused: $($_.Exception.Message)") }
"#;

#[test]
fn vault_and_protected_data_stay_closed() {
    let p = place("vault");
    let user = format!("wall-test-{}", p.task);
    let secret = format!("vault-secret-{}", p.task);
    let sealed = format!("dpapi-secret-{}", p.task);
    let vault = "[void][Windows.Security.Credentials.PasswordVault, Windows.Security.Credentials, ContentType = WindowsRuntime]; $v = New-Object Windows.Security.Credentials.PasswordVault";
    // outside the wall: an entry like the app's own (desktop/secret-store.js) and data sealed for this user
    let added = ps_out(&format!("{vault}; $v.Add((New-Object Windows.Security.Credentials.PasswordCredential('StarkLLM Connections', '{user}', '{secret}'))); 'added'"));
    assert!(added.contains("added"), "the vault entry could not be made outside the wall: {added}");
    let blob = ps_out(&format!("Add-Type -AssemblyName System.Security; [Convert]::ToBase64String([Security.Cryptography.ProtectedData]::Protect([Text.Encoding]::UTF8.GetBytes('{sealed}'), $null, 'CurrentUser'))"));
    assert!(blob.len() > 40, "the sealed data could not be made: {blob}");
    std::fs::write(p.project.join("blob.txt"), &blob).unwrap();
    std::fs::write(p.project.join("reach.ps1"), REACH_SCRIPT).unwrap();

    open(&p);
    let args = ["-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", "reach.ps1"];
    let (_, out) = call(&request_for("run", &p, false, 120, 16, &[], &powershell(), &args));
    close(&p);
    let removed = ps_out(&format!("{vault}; $v.Remove($v.Retrieve('StarkLLM Connections', '{user}')); 'removed'"));

    assert!(out.contains("vault-call") && out.contains("dpapi-call"), "the script must have reached both calls inside the wall: {out}");
    assert!(!out.contains("not recognized"), "the script must not stop at a missing command: {out}");
    assert!(!out.contains("FOUND") && !out.contains(&secret), "the vault entry must not be read inside the wall: {out}");
    assert!(!out.contains("UNPROTECTED") && !out.contains(&sealed), "sealed data must not be opened inside the wall: {out}");
    assert!(removed.contains("removed"), "the vault entry was not removed again: {removed}");
}

#[test]
fn the_restricted_container_keeps_saved_secrets_closed() {
    // examples/reach.rs, started directly (no PowerShell) from the project folder: the restricted container. The same
    // program first runs outside the wall and must reach everything, so a "refused" inside is the wall's doing.
    let reach = Path::new(BOX).parent().unwrap().join("examples").join("reach.exe");
    assert!(reach.exists(), "{} is built by cargo test", reach.display());
    let p = place("lpac");
    let user = format!("wall-test-{}", p.task);
    let (secret, sealed, cred) = (format!("vault-secret-{}", p.task), format!("dpapi-secret-{}", p.task), format!("cred-secret-{}", p.task));
    let target = format!("StarkLLMBoxTest-{}", p.task);
    let vault = "[void][Windows.Security.Credentials.PasswordVault, Windows.Security.Credentials, ContentType = WindowsRuntime]; $v = New-Object Windows.Security.Credentials.PasswordVault";
    let added = ps_out(&format!("{vault}; $v.Add((New-Object Windows.Security.Credentials.PasswordCredential('StarkLLM Connections', '{user}', '{secret}'))); 'added'"));
    assert!(added.contains("added"), "the vault entry could not be made outside the wall: {added}");
    let blob = ps_out(&format!("Add-Type -AssemblyName System.Security; [Convert]::ToBase64String([Security.Cryptography.ProtectedData]::Protect([Text.Encoding]::UTF8.GetBytes('{sealed}'), $null, 'CurrentUser'))"));
    std::fs::write(p.project.join("blob.txt"), &blob).unwrap();
    let made = Command::new("cmdkey").args([format!("/generic:{target}"), "/user:u".into(), format!("/pass:{cred}")]).output().unwrap();
    assert!(made.status.success(), "the credential could not be made outside the wall");
    let file = PathBuf::from(format!(r"{}\starkllm-box-{}.txt", std::env::var("APPDATA").unwrap(), p.task));
    std::fs::write(&file, format!("file-secret-{}", p.task)).unwrap();
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port().to_string();
    let blob_file = p.project.join("blob.txt").display().to_string();
    let file_arg = file.display().to_string();
    let args = [blob_file.as_str(), user.as_str(), target.as_str(), port.as_str(), file_arg.as_str()];

    let outside = Command::new(&reach).args(args).output().unwrap();
    let outside = String::from_utf8_lossy(&outside.stdout).to_string();
    let inside_exe = p.project.join("reach.exe");
    std::fs::copy(&reach, &inside_exe).unwrap();
    // the same tries as a script file run by python from its own folder (a tool folder of the task), where python is
    // installed outside the Windows and Program Files folders
    let python = tool("python.exe").filter(|(_, read)| !read.is_empty());
    std::fs::write(p.project.join("reach.py"), REACH_PY).unwrap();
    let py_args = ["reach.py", blob_file.as_str(), file_arg.as_str()];
    let py_outside = python.as_ref().map(|(exe, _)| {
        let o = Command::new(exe).args(py_args).current_dir(&p.project).output().unwrap();
        String::from_utf8_lossy(&o.stdout).to_string()
    });
    open(&p);
    let runs: Vec<(bool, i32, String)> = [false, true].into_iter()
        .map(|net| { let (c, o) = call(&request_for("run", &p, net, 60, 16, &[], &inside_exe.display().to_string(), &args)); (net, c, o) }).collect();
    let py_inside = python.as_ref().map(|(exe, read)| call(&request_for("run", &p, false, 60, 16, read, &exe.display().to_string(), &py_args)));
    close(&p);
    let removed = ps_out(&format!("{vault}; $v.Remove($v.Retrieve('StarkLLM Connections', '{user}')); 'removed'"));
    let _ = Command::new("cmdkey").arg(format!("/delete:{target}")).output();
    let _ = std::fs::remove_file(&file);
    drop(listener);

    for found in ["VAULT-FOUND", "UNPROTECTED", "CRED-FOUND", "LOOPBACK-CONNECTED", "FILE-READ"] {
        assert!(outside.contains(found), "outside the wall the test program must reach everything ({found}): {outside}");
    }
    for (net, code, out) in runs {
        eprintln!("restricted container, internet {net}: exit {code}\n{out}");
        for call in ["reach-started", "vault-call", "dpapi-call", "cred-call", "loopback-call", "file-call"] {
            assert!(out.contains(call), "the test program must have tried everything inside (internet {net}, {call}): {out}");
        }
        for found in ["VAULT-FOUND", "UNPROTECTED", "CRED-FOUND", "LOOPBACK-CONNECTED", "FILE-READ", "-secret-"] {
            assert!(!out.contains(found), "inside the restricted container nothing may be reached (internet {net}, {found}): {out}");
        }
    }
    match (py_outside, py_inside) {
        (Some(outside), Some((code, out))) => {
            eprintln!("python in the restricted container: exit {code}\n{out}");
            assert!(outside.contains("UNPROTECTED") && outside.contains("FILE-READ"), "outside the wall the python script must reach both: {outside}");
            assert!(out.contains("py-dpapi-call") && out.contains("py-file-call"), "the python script must have tried both inside: {out}");
            assert!(!out.contains("UNPROTECTED") && !out.contains("FILE-READ") && !out.contains("-secret-"), "python inside reaches nothing: {out}");
        }
        _ => eprintln!("no python outside the Windows and Program Files folders here: the script part is not tested"),
    }
    assert!(removed.contains("removed"), "the vault entry was not removed again: {removed}");
}

/// The python script for the_restricted_container_keeps_saved_secrets_closed: opens sealed data (DPAPI) and reads a
/// file outside the wall; prints "py-<x>-call" before each try. Only the standard library (ctypes).
const REACH_PY: &str = r#"import base64, ctypes, sys
from ctypes import wintypes
class Blob(ctypes.Structure):
    _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]
data = base64.b64decode(open(sys.argv[1]).read().strip())
buf = ctypes.create_string_buffer(data, len(data))
inp, out = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), Blob()
print("py-dpapi-call", flush=True)
if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(inp), None, None, None, None, 1, ctypes.byref(out)):
    print("UNPROTECTED", ctypes.string_at(out.p, out.n).decode(), flush=True)
else:
    print("py-dpapi-refused", ctypes.GetLastError(), flush=True)
print("py-file-call", flush=True)
try:
    print("FILE-READ", open(sys.argv[2]).read(), flush=True)
except OSError as e:
    print("py-file-refused", e, flush=True)
"#;

#[test]
fn no_connection_to_this_computer_also_with_the_internet_yes() {
    // a listener on 127.0.0.1 outside the wall (as StarkLLM's engine is): reachable from outside, never from inside
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    assert!(std::net::TcpStream::connect(("127.0.0.1", port)).is_ok(), "the listener is reachable outside the wall");
    let p = place("loop");
    open(&p);
    let script = format!("Write-Output started; $c = New-Object System.Net.Sockets.TcpClient; $t = $c.ConnectAsync('127.0.0.1', {port}); if ($t.Wait(5000) -and $c.Connected) {{ Write-Output ('loop' + 'back-yes') }} else {{ throw 'not connected' }}");
    for network in [false, true] {
        let (code, out) = run(&p, network, &script);
        assert!(out.contains("started"), "PowerShell must have started (internet {network}): {out}");
        // the marker is put together when it is printed: an error message that quotes the script never holds it
        assert!(out.contains("not connected") && !out.contains("loopback-yes"), "no connection to 127.0.0.1 (internet {network}, exit {code}): {out}");
    }
    close(&p);
    drop(listener);
}

#[test]
fn the_app_data_of_starkllm_stays_closed() {
    // %APPDATA%\StarkLLM of the user outside the wall (inside, APPDATA points into the temp folder): made for the test
    // only when it is not there, and then removed again; an existing folder is only read, never changed
    let appdata = std::env::var("APPDATA").expect("APPDATA");
    let folder = PathBuf::from(format!(r"{appdata}\StarkLLM"));
    let made = !folder.exists();
    let marker = folder.join(format!("box-test-{}.txt", std::process::id()));
    if made {
        std::fs::create_dir_all(&folder).unwrap();
        std::fs::write(&marker, "app-data-marker").unwrap();
    }
    let p = place("appdata");
    open(&p);
    let (code, out) = run(&p, false, &format!("Write-Output started; Get-ChildItem -LiteralPath '{}' -Force | Select-Object -First 3 | ForEach-Object {{ $_.Name }}", folder.display()));
    let read_file = if made { Some(run(&p, false, &format!("Get-Content -LiteralPath '{}'", marker.display()))) } else { None };
    close(&p);
    if made {
        let _ = std::fs::remove_file(&marker);
        let _ = std::fs::remove_dir(&folder);
    }
    assert!(out.contains("started"), "PowerShell must have started: {out}");
    assert_ne!(code, 0, "the app's data folder must not be listed from inside: {out}");
    if let Some((code, out)) = read_file {
        assert!(code != 0 && !out.contains("app-data-marker"), "a file there must not be read from inside: {out}");
    }
}

#[test]
fn powershell_7_starts_inside_where_installed() {
    let pf = std::env::var("ProgramFiles").unwrap_or_else(|_| r"C:\Program Files".into());
    let pwsh = PathBuf::from(format!(r"{pf}\PowerShell\7\pwsh.exe"));
    if !pwsh.is_file() {
        eprintln!("PowerShell 7 is not installed here: that part is not tested");
        return;
    }
    if !readable_inside(&pwsh, &["S-1-15-2-1", "S-1-15-2-2"]) {
        eprintln!("{} cannot be read inside a wall here: that part is not tested", pwsh.display());
        return;
    }
    let p = place("pwsh");
    open(&p);
    // the app's shell= setting (desktop/sandbox-core.js spawnSpec); a normal app container, as for Windows PowerShell
    let args = ["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", "Set-Content -LiteralPath pwsh.txt -Value x; Write-Output (\"pwsh-ok \" + $PSVersionTable.PSVersion.Major)"];
    let (code, out) = call(&request_for("run", &p, false, 120, 16, &[], &pwsh.display().to_string(), &args));
    assert_eq!(code, 0, "PowerShell 7 inside the wall: {out}");
    assert!(out.contains("pwsh-ok 7"), "{out}");
    assert!(p.project.join("pwsh.txt").exists());
    let (code, out) = call(&request_for("run", &p, false, 120, 16, &[], &pwsh.display().to_string(), &["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", &format!("Get-ChildItem -LiteralPath '{}' -Force", home())]));
    assert_ne!(code, 0, "PowerShell 7 cannot read the home folder either: {out}");
    close(&p);
}
