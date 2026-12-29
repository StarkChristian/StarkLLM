#![cfg_attr(not(windows), allow(dead_code))]
//! Which folders the wall may open, decided on real paths: the helper first asks Windows for the final path of each
//! folder (src/winpath.rs: no 8.3 names, no trailing dots or spaces, no subst drives, no links) and for the known
//! folders of this computer, then checks them here. Platform-independent, so it is tested everywhere.

/// The known folders of this computer, as final paths.
#[derive(Debug, Default, Clone)]
pub struct Known {
    /// refused with everything inside: Windows, Program Files (both), ProgramData
    pub system: Vec<String>,
    /// refused only themselves: the folder of all users, the user's profile folder
    pub exact: Vec<String>,
    /// never opened, and no folder above them either: .ssh, .gnupg, the roaming and local app data (browser profiles)
    pub private: Vec<String>,
}

/// The path out of GetFinalPathNameByHandleW (`\\?\C:\x`), as a drive path (`C:\x`). Network paths are refused.
pub fn from_final(p: &str) -> Option<String> {
    let rest = p.strip_prefix(r"\\?\").unwrap_or(p);
    if rest.len() >= 4 && rest[..4].eq_ignore_ascii_case(r"UNC\") {
        return None;
    }
    let b = rest.as_bytes();
    if b.len() < 3 || !b[0].is_ascii_alphabetic() || b[1] != b':' || b[2] != b'\\' {
        return None;
    }
    let trimmed = if rest.len() > 3 { rest.trim_end_matches('\\') } else { rest };
    Some(trimmed.to_string())
}

fn key(p: &str) -> String {
    let t = if p.len() > 3 { p.trim_end_matches('\\') } else { p };
    t.to_lowercase()
}

/// `child` is `parent` or lies inside it (whole names only: `C:\ab` is not inside `C:\a`).
pub fn inside(child: &str, parent: &str) -> bool {
    let (c, p) = (key(child), key(parent));
    if c == p {
        return true;
    }
    let p = if p.ends_with('\\') { p } else { format!("{p}\\") };
    c.starts_with(&p)
}

/// Why this folder may not be opened, or None. `requested` is the path StarkLLM sent, `real` its final path: they
/// must be the same (an alias of any kind is refused rather than resolved). A folder that is only read (a tool folder
/// from PATH, such as nvm in the roaming app data) may lie inside a private folder, never above one.
pub fn refused(requested: &str, real: &str, known: &Known, read_only: bool) -> Option<&'static str> {
    if key(requested) != key(real) {
        return Some("the folder is not named by its real path");
    }
    if real.len() <= 3 {
        return Some("a drive root");
    }
    if known.system.iter().any(|s| inside(real, s)) {
        return Some("a system folder");
    }
    if known.exact.iter().any(|s| key(real) == key(s)) {
        return Some("a home folder");
    }
    if known.private.iter().any(|s| inside(s, real) || (!read_only && inside(real, s))) {
        return Some("a private folder of the user");
    }
    None
}

/// The task's own temp folder: `starkllm-box-T<letters and digits>` directly in this computer's temp folder (which lies
/// in the local app data). It is the one folder there the wall may open, and only while new and empty (src/winpath.rs),
/// so nothing of the user's is in it.
pub fn own_temp(real: &str, system_temp: &str) -> bool {
    let k = key(real);
    let Some(cut) = k.rfind('\\') else { return false };
    let (parent, name) = (&k[..cut], &k[cut + 1..]);
    let parent = if parent.len() == 2 { format!("{parent}\\") } else { parent.to_string() };
    let id = name.strip_prefix("starkllm-box-t").unwrap_or("");
    parent == key(system_temp) && !id.is_empty() && id.len() <= 32 && id.chars().all(|c| c.is_ascii_alphanumeric())
}

/// Why the task's temp folder may not be opened, or None: as any project folder, except that its own folder in the
/// system temp folder is allowed although that lies in the local app data.
pub fn refused_temp(requested: &str, real: &str, known: &Known, system_temp: &str) -> Option<&'static str> {
    if !own_temp(real, system_temp) {
        return refused(requested, real, known, false);
    }
    if key(requested) != key(real) {
        return Some("the folder is not named by its real path");
    }
    if known.system.iter().any(|s| inside(real, s)) {
        return Some("a system folder");
    }
    None
}

/// A reparse point that names another place (junction, symbolic link: IsReparseTagNameSurrogate). Others, such as the
/// files on demand of OneDrive or deduplicated files, are ordinary files and folders for the wall.
pub fn is_name_surrogate(tag: u32) -> bool {
    tag & 0x2000_0000 != 0
}

#[cfg(test)]
mod tests {
    use super::*;

    fn known() -> Known {
        Known {
            system: vec![r"C:\Windows".into(), r"C:\Program Files".into(), r"C:\Program Files (x86)".into(), r"C:\ProgramData".into()],
            exact: vec![r"C:\Users".into(), r"C:\Users\u".into()],
            private: vec![r"C:\Users\u\.ssh".into(), r"C:\Users\u\.gnupg".into(), r"C:\Users\u\AppData\Roaming".into(), r"C:\Users\u\AppData\Local".into()],
        }
    }

    #[test]
    fn final_paths() {
        assert_eq!(from_final(r"\\?\C:\Users\u\code\p").as_deref(), Some(r"C:\Users\u\code\p"));
        assert_eq!(from_final(r"\\?\D:\").as_deref(), Some(r"D:\"));
        assert_eq!(from_final(r"\\?\UNC\server\share\x"), None);
        assert_eq!(from_final(r"\\?\Volume{1234}\x"), None);
        assert_eq!(from_final(r"C:\x\").as_deref(), Some(r"C:\x"));
    }

    #[test]
    fn whole_names_only() {
        assert!(inside(r"C:\Program Files\x", r"C:\Program Files"));
        assert!(inside(r"c:\program files", r"C:\Program Files\"));
        assert!(!inside(r"C:\Program Files Extra\x", r"C:\Program Files"));
        assert!(inside(r"C:\x", r"C:\"));
    }

    #[test]
    fn refuses_aliases_system_home_and_what_holds_private_folders() {
        let k = known();
        assert_eq!(refused(r"C:\Users\u\code\p", r"C:\Users\u\code\p", &k, false), None);
        assert_eq!(refused(r"D:\work", r"D:\work", &k, false), None);
        let nvm = r"C:\Users\u\AppData\Roaming\nvm";
        assert!(refused(nvm, nvm, &k, false).is_some(), "no project inside the roaming app data");
        assert_eq!(refused(nvm, nvm, &k, true), None, "a tool folder there may be read");
        assert!(refused(r"C:\Users\u\AppData", r"C:\Users\u\AppData", &k, true).is_some(), "never above a private folder");
        for (req, real) in [
            (r"C:\PROGRA~1\x", r"C:\Program Files\x"),
            (r"C:\Program Files.", r"C:\Program Files"),
            (r"S:\Windows", r"C:\Windows"),
            (r"C:\Users\u\link", r"D:\elsewhere"),
            (r"C:\", r"C:\"),
            (r"D:\", r"D:\"),
            (r"C:\Windows\Temp", r"C:\Windows\Temp"),
            (r"C:\ProgramData\x", r"C:\ProgramData\x"),
            (r"C:\Users", r"C:\Users"),
            (r"C:\Users\u", r"C:\Users\u"),
            (r"C:\Users\u\AppData", r"C:\Users\u\AppData"),
            (r"C:\Users\u\.ssh", r"C:\Users\u\.ssh"),
        ] {
            assert!(refused(req, real, &k, false).is_some(), "{req} -> {real}");
            assert!(refused(req, real, &k, true).is_some(), "read: {req} -> {real}");
        }
    }

    #[test]
    fn the_task_temp_folder_in_the_system_temp_folder() {
        let k = known();
        let t = r"C:\Users\u\AppData\Local\Temp";
        let own = r"C:\Users\u\AppData\Local\Temp\starkllm-box-Tk3x9a";
        assert!(own_temp(own, t));
        assert_eq!(refused_temp(own, own, &k, t), None);
        assert!(refused(own, own, &k, false).is_some(), "as a project folder it stays refused");
        for bad in [r"C:\Users\u\AppData\Local\Temp\other", r"C:\Users\u\AppData\Local\Temp\starkllm-box-T", r"C:\Users\u\AppData\Local\Temp\x\starkllm-box-Tab",
            r"C:\Users\u\AppData\Local\Temp\starkllm-box-Ta.b", r"C:\Users\u\AppData\Local\Temp"] {
            assert!(refused_temp(bad, bad, &k, t).is_some(), "{bad}");
        }
        assert!(refused_temp(r"C:\Users\u\AppData\Local\Temp\STARKL~1", own, &k, t).is_some(), "only by its real name");
        assert_eq!(refused_temp(r"D:\work\tmp", r"D:\work\tmp", &k, t), None, "elsewhere as before");
        assert!(refused_temp(r"C:\Windows\Temp\starkllm-box-Tab", r"C:\Windows\Temp\starkllm-box-Tab", &k, r"C:\Windows\Temp").is_some(), "never in a system folder");
    }

    #[test]
    fn only_name_surrogates_are_links() {
        assert!(is_name_surrogate(0xA000_0003), "junction");
        assert!(is_name_surrogate(0xA000_000C), "symbolic link");
        assert!(!is_name_surrogate(0x9000_001A), "OneDrive file on demand");
        assert!(!is_name_surrogate(0x9000_601A), "OneDrive folder");
        assert!(!is_name_surrogate(0x8000_0013), "deduplicated file");
    }
}
