//! The Windows wall: a Less Privileged AppContainer per task, rights only on the project folder, the temp folder and
//! the tool folders (set by the helper's own walk, src/winacl.rs, on folders checked by their real paths,
//! src/winpath.rs), the internet (with registryRead, which sockets need there) only when the request says so, and a
//! job object that ends every process of the command with it. The Windows calls are declared in src/winapi.rs.
#![allow(non_snake_case, clippy::upper_case_acronyms)]

use crate::request::{command_line, Action, Request};
use crate::winapi::*;
use crate::{winacl, winpath};
use std::ptr::{null, null_mut};

fn profile_name(task: &str) -> Vec<u16> {
    wide(&format!("StarkLLM.Box.{task}"))
}

/// The container's SID; the profile is created at "open" and only found again later.
fn container_sid(task: &str, create: bool) -> Result<PSID, String> {
    let name = profile_name(task);
    let mut sid: PSID = null_mut();
    unsafe {
        if create {
            let hr = CreateAppContainerProfile(name.as_ptr(), name.as_ptr(), name.as_ptr(), null_mut(), 0, &mut sid);
            if hr == 0 {
                return Ok(sid);
            }
            if hr != HRESULT_ALREADY_EXISTS {
                return Err(format!("the container could not be made (0x{hr:08x})"));
            }
        }
        let hr = DeriveAppContainerSidFromAppContainerName(name.as_ptr(), &mut sid);
        if hr != 0 {
            return Err(format!("the container was not found (0x{hr:08x})"));
        }
    }
    Ok(sid)
}

/// Whether the container's profile exists: its SID can be derived from the name even after the profile was removed,
/// so "run" asks for the profile's own folder, which only an open task has.
fn profile_exists(sid: PSID) -> bool {
    unsafe {
        let mut s: *mut u16 = null_mut();
        if ConvertSidToStringSidW(sid, &mut s) == 0 {
            return false;
        }
        let mut p: *mut u16 = null_mut();
        let hr = GetAppContainerFolderPath(s, &mut p);
        LocalFree(s as *mut c_void);
        if !p.is_null() {
            CoTaskMemFree(p as *mut c_void);
        }
        hr == 0
    }
}

/// Gives the container its rights on the project and temp folders and reads on the tool folders (open), or takes
/// every right back from all of them (close). Close goes on after an error and reports what it could not take back.
fn rights(req: &Request, read: &[String], sid: PSID, grant: bool) -> Result<(), String> {
    let mut failed = 0u64;
    let trees = [(req.folder.as_str(), MODIFY), (req.temp.as_str(), MODIFY)].into_iter().chain(read.iter().map(|r| (r.as_str(), READ_EXECUTE)));
    for (root, access) in trees {
        match winacl::walk(root, sid, access, grant) {
            Ok(c) => {
                failed += c.failed;
                if grant && (c.shared > 0 || c.links > 0) {
                    eprintln!("starkllm-box: {root}: {} files with more than one name only read, {} links not entered", c.shared, c.links);
                }
            }
            Err(e) if grant => return Err(e),
            Err(e) => {
                eprintln!("starkllm-box: {e}");
                failed += 1;
            }
        }
    }
    if failed > 0 {
        let what = if grant { "could not be given" } else { "could not be taken back" };
        return Err(format!("the rights on {failed} entries {what}"));
    }
    Ok(())
}

/// The environment of the command: the helper's own (StarkLLM already removed secrets from it), with the temp folder
/// for every cache, as a sorted UTF-16 block.
fn environment(req: &Request) -> Vec<u16> {
    let t = &req.temp;
    let mine: Vec<(String, String)> = vec![
        ("TEMP".into(), t.clone()), ("TMP".into(), t.clone()), ("npm_config_cache".into(), format!("{t}\\npm-cache")),
        ("PIP_CACHE_DIR".into(), format!("{t}\\pip-cache")), ("GIT_CONFIG_GLOBAL".into(), format!("{t}\\gitconfig")),
        ("APPDATA".into(), format!("{t}\\appdata")), ("LOCALAPPDATA".into(), format!("{t}\\localappdata")),
        // the home folder, too: tools look there for settings and caches, and the real one is outside the wall
        ("USERPROFILE".into(), format!("{t}\\home")), ("HOME".into(), format!("{t}\\home")),
        ("HOMEDRIVE".into(), t[..2].to_string()), ("HOMEPATH".into(), format!("{}\\home", &t[2..])),
    ];
    // only what programs need to start and find their tools: nothing else of the helper's environment goes through
    let mut all: Vec<(String, String)> = std::env::vars()
        .filter(|(k, _)| crate::request::passes_env(k) && !mine.iter().any(|(m, _)| m.eq_ignore_ascii_case(k)))
        .collect();
    all.extend(mine);
    all.sort_by_key(|(k, _)| k.to_uppercase());
    let mut block: Vec<u16> = Vec::new();
    for (k, v) in all {
        block.extend(format!("{k}={v}").encode_utf16());
        block.push(0);
    }
    block.push(0);
    block
}

/// The SIDs of a named capability (as an app manifest names it); each is freed with LocalFree.
unsafe fn capability(name: &str) -> Vec<PSID> {
    let (mut groups, mut n_groups, mut sids, mut n_sids): (*mut PSID, u32, *mut PSID, u32) = (null_mut(), 0, null_mut(), 0);
    let module = LoadLibraryW(wide("kernelbase.dll").as_ptr());
    let f = if module.is_null() { null_mut() } else { GetProcAddress(module, c"DeriveCapabilitySidsFromName".as_ptr() as *const u8) };
    if f.is_null() {
        return Vec::new();
    }
    let derive = std::mem::transmute::<*mut c_void, DeriveCapabilitySidsFromNameFn>(f);
    if derive(wide(name).as_ptr(), &mut groups, &mut n_groups, &mut sids, &mut n_sids) == 0 {
        return Vec::new();
    }
    for i in 0..n_groups as usize { LocalFree(*groups.add(i)); }
    if !groups.is_null() { LocalFree(groups as *mut c_void); }
    let out = (0..n_sids as usize).map(|i| *sids.add(i)).collect();
    if !sids.is_null() { LocalFree(sids as *mut c_void); }
    out
}

fn run_command(req: &Request) -> Result<u32, String> {
    let sid = container_sid(&req.task, false)?;
    if !profile_exists(sid) {
        unsafe { FreeSid(sid); }
        return Err("the wall of this task is not open".into());
    }
    unsafe {
        let mut net_sid: PSID = null_mut();
        let mut caps: Vec<SID_AND_ATTRIBUTES> = Vec::new();
        if req.network {
            if ConvertStringSidToSidW(wide(INTERNET_CLIENT).as_ptr(), &mut net_sid) == 0 {
                FreeSid(sid);
                return Err("the internet right could not be made".into());
            }
            caps.push(SID_AND_ATTRIBUTES { Sid: net_sid, Attributes: SE_GROUP_ENABLED });
        }
        // sockets start in this kind of container only with the registryRead capability (their settings are in the
        // registry): a command with the internet gets it too, and its question says it can read Windows settings
        let reg_sids = if req.network { capability("registryRead") } else { Vec::new() };
        if req.network && reg_sids.is_empty() {
            if !net_sid.is_null() { LocalFree(net_sid); }
            FreeSid(sid);
            return Err("the registry right could not be made".into());
        }
        caps.extend(reg_sids.iter().map(|&s| SID_AND_ATTRIBUTES { Sid: s, Attributes: SE_GROUP_ENABLED }));
        let sc = SECURITY_CAPABILITIES { AppContainerSid: sid, Capabilities: if caps.is_empty() { null_mut() } else { caps.as_mut_ptr() }, CapabilityCount: caps.len() as u32, Reserved: 0 };
        // every command in the restricted kind of app container (only ALL RESTRICTED APPLICATION PACKAGES, never the
        // wider ALL APPLICATION PACKAGES): a program that cannot start there does not start
        let opt_out: u32 = PROCESS_CREATION_ALL_APPLICATION_PACKAGES_OPT_OUT;
        let handles: [HANDLE; 3] = [GetStdHandle(STD_INPUT), GetStdHandle(STD_OUTPUT), GetStdHandle(STD_ERROR)];
        let n_handles = handles.iter().filter(|h| !h.is_null() && **h as isize != -1).count();
        let mut size = 0usize;
        InitializeProcThreadAttributeList(null_mut(), 3, 0, &mut size);
        let mut list = vec![0u8; size];
        let lp = list.as_mut_ptr() as *mut c_void;
        let cleanup = |msg: String| -> Result<u32, String> {
            if !net_sid.is_null() { LocalFree(net_sid); }
            for &s in &reg_sids { LocalFree(s); }
            FreeSid(sid);
            Err(msg)
        };
        if InitializeProcThreadAttributeList(lp, 3, 0, &mut size) == 0
            || UpdateProcThreadAttribute(lp, 0, PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES, &sc as *const _ as *const c_void, std::mem::size_of::<SECURITY_CAPABILITIES>(), null_mut(), null_mut()) == 0
            || UpdateProcThreadAttribute(lp, 0, PROC_THREAD_ATTRIBUTE_ALL_APPLICATION_PACKAGES_POLICY, &opt_out as *const _ as *const c_void, 4, null_mut(), null_mut()) == 0
            || (n_handles == 3 && UpdateProcThreadAttribute(lp, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, handles.as_ptr() as *const c_void, std::mem::size_of_val(&handles), null_mut(), null_mut()) == 0)
        {
            return cleanup("the start of the command could not be prepared".into());
        }
        let mut si: STARTUPINFOEXW = std::mem::zeroed();
        si.StartupInfo.cb = std::mem::size_of::<STARTUPINFOEXW>() as u32;
        si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
        si.StartupInfo.hStdInput = handles[0];
        si.StartupInfo.hStdOutput = handles[1];
        si.StartupInfo.hStdError = handles[2];
        si.lpAttributeList = lp;
        let mut cmdline = wide(&command_line(&req.cmd, &req.args));
        let app = wide(&req.cmd);
        let cwd = wide(&req.folder);
        // Windows points TEMP and TMP of a process in an app container to its own folder below LOCALAPPDATA (here the
        // task's temp folder): it has to exist, or the command finds no temp folder
        let _ = std::fs::create_dir_all(format!(r"{}\localappdata\Packages\StarkLLM.Box.{}\AC\Temp", req.temp, req.task));
        let env = environment(req);
        let mut pi: PROCESS_INFORMATION = std::mem::zeroed();
        let ok = CreateProcessW(app.as_ptr(), cmdline.as_mut_ptr(), null(), null(), (n_handles == 3) as BOOL,
            EXTENDED_STARTUPINFO_PRESENT | CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW,
            env.as_ptr() as *const c_void, cwd.as_ptr(), &si.StartupInfo, &mut pi);
        DeleteProcThreadAttributeList(lp);
        if ok == 0 {
            return cleanup("the command could not be started inside the wall".into());
        }
        // the job: all processes of the command, a limit of processes and memory, no access to the desktop, ended together
        let job = CreateJobObjectW(null(), null());
        let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_ACTIVE_PROCESS | JOB_OBJECT_LIMIT_JOB_MEMORY | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION;
        limits.BasicLimitInformation.ActiveProcessLimit = req.processes;
        limits.JobMemoryLimit = (req.memory_mb as usize) << 20;
        let ui = JOBOBJECT_BASIC_UI_RESTRICTIONS { UIRestrictionsClass: JOB_OBJECT_UILIMIT_ALL };
        if job.is_null()
            || SetInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS, &limits as *const _ as *const c_void, std::mem::size_of_val(&limits) as u32) == 0
            || SetInformationJobObject(job, JOB_OBJECT_BASIC_UI_RESTRICTIONS_CLASS, &ui as *const _ as *const c_void, std::mem::size_of_val(&ui) as u32) == 0
            || AssignProcessToJobObject(job, pi.hProcess) == 0
        {
            TerminateProcess(pi.hProcess, crate::EXIT_BOX);
            CloseHandle(pi.hThread);
            CloseHandle(pi.hProcess);
            if !job.is_null() { CloseHandle(job); }
            return cleanup("the limits of the command could not be set".into());
        }
        ResumeThread(pi.hThread);
        let waited = WaitForSingleObject(pi.hProcess, req.seconds.saturating_mul(1000));
        let mut code: u32 = crate::EXIT_TIMEOUT;
        if waited == WAIT_TIMEOUT {
            TerminateJobObject(job, crate::EXIT_TIMEOUT);
        } else {
            GetExitCodeProcess(pi.hProcess, &mut code);
        }
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
        CloseHandle(job); // ends what the command left running
        if !net_sid.is_null() { LocalFree(net_sid); }
        for &s in &reg_sids { LocalFree(s); }
        FreeSid(sid);
        Ok(code)
    }
}

pub fn run(req: &Request) -> Result<u32, String> {
    match req.action {
        Action::Open => {
            // real paths first: an alias, a link, a system, home or private folder opens nothing
            let read = winpath::check(&req.folder, &req.temp, &req.read)?;
            for sub in ["home", "appdata", "localappdata"] {
                std::fs::create_dir_all(format!(r"{}\{sub}", req.temp)).map_err(|e| format!("the temp folder cannot be prepared: {e}"))?;
            }
            let sid = container_sid(&req.task, true)?;
            let r = rights(req, &read, sid, true);
            if let Err(e) = r {
                // all or nothing: what was given is taken back and the container removed, so no command runs on half
                let back = rights(req, &req.read, sid, false);
                unsafe { FreeSid(sid); }
                unsafe { DeleteAppContainerProfile(profile_name(&req.task).as_ptr()); }
                return Err(match back {
                    Ok(()) => format!("{e}; everything given was taken back"),
                    Err(b) => format!("{e}; and taking back: {b}"),
                });
            }
            unsafe { FreeSid(sid); }
            Ok(0)
        }
        Action::Run => run_command(req),
        Action::Close => {
            // every listed folder, also a tool folder open left out: taking back is always safe. The container is
            // removed even when a right could not be taken back; its SID stays known from the name, so a later close
            // (the sweep at the next start) can finish
            let r = container_sid(&req.task, false).and_then(|sid| {
                let x = rights(req, &req.read, sid, false);
                unsafe { FreeSid(sid); }
                x
            });
            let hr = unsafe { DeleteAppContainerProfile(profile_name(&req.task).as_ptr()) };
            r?;
            const NOT_FOUND: [HRESULT; 2] = [0x8007_0002u32 as i32, 0x8007_0490u32 as i32];
            if hr != 0 && !NOT_FOUND.contains(&hr) {
                return Err(format!("the container could not be removed (0x{hr:08x})"));
            }
            Ok(0)
        }
    }
}
