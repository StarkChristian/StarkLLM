//! Real paths on Windows: the final path of a folder (opened without following a link), and the known folders of this
//! computer, so that src/places.rs decides on what the folder really is, not on how it was written.
use crate::places::{from_final, refused, refused_temp, Known};
use crate::winapi::*;
use std::ptr::null_mut;

/// The folder opened as itself (a link is not followed): Err when it is missing, not a folder, or a link.
fn open_folder(path: &str) -> Result<Owned, String> {
    let w = wide(path);
    let h = Owned(unsafe {
        CreateFileW(w.as_ptr(), FILE_READ_ATTRIBUTES, FILE_SHARE_ALL, std::ptr::null(), OPEN_EXISTING,
            FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT, null_mut())
    });
    if !h.valid() {
        return Err(format!("{path} cannot be opened"));
    }
    let mut info = BY_HANDLE_FILE_INFORMATION::default();
    if unsafe { GetFileInformationByHandle(h.0, &mut info) } == 0 {
        return Err(format!("{path} cannot be read"));
    }
    if is_link(h.0, info.dwFileAttributes) {
        return Err(format!("{path} is a link"));
    }
    if info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY == 0 {
        return Err(format!("{path} is not a folder"));
    }
    Ok(h)
}

fn final_path_of(h: &Owned) -> Option<String> {
    let mut buf = vec![0u16; 32768];
    let n = unsafe { GetFinalPathNameByHandleW(h.0, buf.as_mut_ptr(), buf.len() as u32, FILE_NAME_NORMALIZED) } as usize;
    if n == 0 || n >= buf.len() {
        return None;
    }
    from_final(&String::from_utf16_lossy(&buf[..n]))
}

/// The final path of a folder that is not a link, as a drive path.
pub fn real_path(path: &str) -> Result<String, String> {
    let h = open_folder(path)?;
    final_path_of(&h).ok_or_else(|| format!("{path} has no drive path"))
}

/// A known folder's final path; a folder that does not exist on this computer is left out. Its own final path is
/// used when it can be opened (a known folder may itself be a link, such as a moved profile).
/// The final path of a file, links followed, as a drive path; None when it cannot be opened or lies on the network.
pub fn real_file(path: &str) -> Option<String> {
    let w = wide(path);
    let h = Owned(unsafe {
        CreateFileW(w.as_ptr(), FILE_READ_ATTRIBUTES, FILE_SHARE_ALL, std::ptr::null(), OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, null_mut())
    });
    if !h.valid() {
        return None;
    }
    final_path_of(&h)
}

fn known_folder(id: &GUID) -> Option<String> {
    let mut p: *mut u16 = null_mut();
    let hr = unsafe { SHGetKnownFolderPath(id, KF_FLAG_DONT_VERIFY, null_mut(), &mut p) };
    if hr != 0 || p.is_null() {
        if !p.is_null() {
            unsafe { CoTaskMemFree(p as *mut c_void) };
        }
        return None;
    }
    let mut n = 0;
    while unsafe { *p.add(n) } != 0 {
        n += 1;
    }
    let s = String::from_utf16_lossy(unsafe { std::slice::from_raw_parts(p, n) });
    unsafe { CoTaskMemFree(p as *mut c_void) };
    let w = wide(&s);
    let h = Owned(unsafe { CreateFileW(w.as_ptr(), FILE_READ_ATTRIBUTES, FILE_SHARE_ALL, std::ptr::null(), OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, null_mut()) });
    if h.valid() {
        if let Some(f) = final_path_of(&h) {
            return Some(f);
        }
    }
    from_final(&s)
}

/// This computer's temp folder (GetTempPathW), as its real path.
fn system_temp() -> Option<String> {
    let mut buf = vec![0u16; 1024];
    let n = unsafe { GetTempPathW(buf.len() as u32, buf.as_mut_ptr()) } as usize;
    if n == 0 || n >= buf.len() {
        return None;
    }
    let s = String::from_utf16_lossy(&buf[..n]);
    real_path(if s.len() > 3 { s.trim_end_matches('\\') } else { &s }).ok()
}

fn windows_folder() -> Option<String> {
    let mut buf = vec![0u16; 1024];
    let n = unsafe { GetSystemWindowsDirectoryW(buf.as_mut_ptr(), buf.len() as u32) } as usize;
    if n == 0 || n >= buf.len() {
        return None;
    }
    real_path(&String::from_utf16_lossy(&buf[..n])).ok()
}

const fn guid(d1: u32, d2: u16, d3: u16, d4: [u8; 8]) -> GUID {
    GUID { d1, d2, d3, d4 }
}
// knownfolders.h
const FOLDERID_WINDOWS: GUID = guid(0xF38BF404, 0x1D43, 0x42F2, [0x93, 0x05, 0x67, 0xDE, 0x0B, 0x28, 0xFC, 0x23]);
const FOLDERID_PROGRAM_FILES: GUID = guid(0x905e63b6, 0xc1bf, 0x494e, [0xb2, 0x9c, 0x65, 0xb7, 0x32, 0xd3, 0xd2, 0x1a]);
const FOLDERID_PROGRAM_FILES_X86: GUID = guid(0x7C5A40EF, 0xA0FB, 0x4BFC, [0x87, 0x4A, 0xC0, 0xF2, 0xE0, 0xB9, 0xFA, 0x8E]);
const FOLDERID_PROGRAM_DATA: GUID = guid(0x62AB5D82, 0xFDC1, 0x4DC3, [0xA9, 0xDD, 0x07, 0x0D, 0x1D, 0x49, 0x5D, 0x97]);
const FOLDERID_USER_PROFILES: GUID = guid(0x0762D272, 0xC50A, 0x4BB0, [0xA3, 0x82, 0x69, 0x7D, 0xCD, 0x72, 0x9B, 0x80]);
const FOLDERID_PROFILE: GUID = guid(0x5E6C858F, 0x0E22, 0x4760, [0x9A, 0xFE, 0xEA, 0x33, 0x17, 0xB6, 0x71, 0x73]);
const FOLDERID_ROAMING_APP_DATA: GUID = guid(0x3EB685DB, 0x65F9, 0x4CF6, [0xA0, 0x3A, 0xE3, 0xEF, 0x65, 0x72, 0x9F, 0x3D]);
const FOLDERID_LOCAL_APP_DATA: GUID = guid(0xF1B32785, 0x6FBA, 0x4FCF, [0x9D, 0x55, 0x7B, 0x8E, 0x7F, 0x15, 0x70, 0x91]);

/// The real paths of the Windows folder and the Program Files folders, where a PowerShell is installed
/// (crate::request::is_shell); None when Windows cannot be found (then no command counts as a PowerShell).
pub fn shell_folders() -> Option<(String, Vec<String>)> {
    let windows = windows_folder().or_else(|| known_folder(&FOLDERID_WINDOWS))?;
    let pf = [&FOLDERID_PROGRAM_FILES, &FOLDERID_PROGRAM_FILES_X86].into_iter().filter_map(known_folder).collect();
    Some((windows, pf))
}

/// The known folders of this computer; Err when Windows or the profile cannot be found (then nothing is opened).
pub fn known() -> Result<Known, String> {
    let windows = windows_folder().or_else(|| known_folder(&FOLDERID_WINDOWS)).ok_or("the Windows folder is not known")?;
    let profile = known_folder(&FOLDERID_PROFILE).ok_or("the profile folder is not known")?;
    let mut k = Known { system: vec![windows], exact: vec![profile.clone()], private: Vec::new() };
    for id in [&FOLDERID_PROGRAM_FILES, &FOLDERID_PROGRAM_FILES_X86, &FOLDERID_PROGRAM_DATA] {
        k.system.extend(known_folder(id));
    }
    k.exact.extend(known_folder(&FOLDERID_USER_PROFILES));
    for id in [&FOLDERID_ROAMING_APP_DATA, &FOLDERID_LOCAL_APP_DATA] {
        k.private.extend(known_folder(id));
    }
    k.private.push(format!(r"{profile}\.ssh"));
    k.private.push(format!(r"{profile}\.gnupg"));
    Ok(k)
}

/// Every folder of the request checked on its real path. The project and temp folders must pass; a read folder that
/// does not (missing, a link, a private or system folder) is left out with a line on stderr. Returns the read folders
/// that may be opened.
pub fn check(folder: &str, temp: &str, read: &[String]) -> Result<Vec<String>, String> {
    let k = known()?;
    let real = real_path(folder)?;
    if let Some(why) = refused(folder, &real, &k, false) {
        return Err(format!("{folder} cannot be walled off: {why}"));
    }
    // the task's temp folder: new and empty at every open (desktop/terminal-box.js makes it), so nothing is in it yet
    let real_temp = real_path(temp)?;
    if let Some(why) = refused_temp(temp, &real_temp, &k, &system_temp().unwrap_or_default()) {
        return Err(format!("{temp} cannot be walled off: {why}"));
    }
    if std::fs::read_dir(temp).map(|mut d| d.next().is_some()).unwrap_or(true) {
        return Err(format!("{temp} cannot be walled off: it is not empty"));
    }
    let mut ok = Vec::new();
    for r in read {
        match real_path(r).map(|real| refused(r, &real, &k, true)) {
            Ok(None) => ok.push(r.clone()),
            Ok(Some(why)) => eprintln!("starkllm-box: tool folder left out ({why}): {r}"),
            Err(e) => eprintln!("starkllm-box: tool folder left out: {e}"),
        }
    }
    Ok(ok)
}
