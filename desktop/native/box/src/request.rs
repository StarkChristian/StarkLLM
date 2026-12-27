//! The request from StarkLLM (desktop/sandbox-core.js `encodeRequest`): fields separated by NUL, lists with their
//! length first. Everything is checked here again; the helper trusts nothing it is given.

#[derive(Debug, PartialEq, Eq, Clone, Copy)]
pub enum Action {
    Open,
    Run,
    Close,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Request {
    pub action: Action,
    pub task: String,
    pub folder: String,
    pub temp: String,
    pub network: bool,
    pub seconds: u32,
    pub memory_mb: u32,
    pub processes: u32,
    pub read: Vec<String>,
    pub cmd: String,
    pub args: Vec<String>,
}

pub const MAX_INPUT: usize = 1 << 20;
const MAX_READ: usize = 32;
const MAX_ARGS: usize = 64;
const MAX_TEXT: usize = 32767;

/// An absolute Windows path on a drive (`C:\...`), without `..`, `.` parts, NUL or line breaks, and not a device path.
pub fn plain_path(p: &str) -> bool {
    let b = p.as_bytes();
    if p.is_empty() || p.len() > MAX_TEXT || b.len() < 3 || !b[0].is_ascii_alphabetic() || b[1] != b':' || b[2] != b'\\' {
        return false;
    }
    if p.chars().any(|c| c == '\0' || c == '\r' || c == '\n' || c == '/' || c == '*' || c == '?' || c == '"' || c == '<' || c == '>' || c == '|') {
        return false;
    }
    if p[2..].contains(':') {
        return false; // alternate data streams
    }
    !p.split('\\').skip(1).any(|part| part == ".." || part == ".")
}

fn lower(p: &str) -> String {
    p.trim_end_matches('\\').to_lowercase()
}

/// A folder the helper never opens for writing: a drive root, the system folders and everything in them, the folder
/// of all users, or a user's home folder itself (`C:\Users\<name>`).
pub fn unsafe_folder(folder: &str, windir: &str) -> bool {
    let f = lower(folder);
    if f.len() <= 2 {
        return true;
    }
    let whole = [lower(windir), "c:\\program files".into(), "c:\\program files (x86)".into(), "c:\\programdata".into()];
    if whole.iter().any(|w| f == *w || f.starts_with(&format!("{w}\\"))) {
        return true;
    }
    if f == "c:\\users" {
        return true;
    }
    // C:\Users\<name> itself
    if let Some(rest) = f.strip_prefix("c:\\users\\") {
        if !rest.contains('\\') {
            return true;
        }
    }
    false
}

fn number(s: &str, lo: u32, hi: u32, name: &str) -> Result<u32, String> {
    let n: u32 = s.parse().map_err(|_| format!("{name} is not a number"))?;
    if n < lo || n > hi {
        return Err(format!("{name} out of range"));
    }
    Ok(n)
}

pub fn parse(input: &[u8], windir: &str) -> Result<Request, String> {
    if input.len() > MAX_INPUT {
        return Err("request too large".into());
    }
    let text = std::str::from_utf8(input).map_err(|_| "request is not UTF-8".to_string())?;
    let body = text.strip_suffix('\0').ok_or("request does not end with NUL")?;
    let f: Vec<&str> = body.split('\0').collect();
    let mut i = 0;
    let mut next = |name: &str| -> Result<&str, String> {
        let v = f.get(i).copied().ok_or(format!("{name} is missing"))?;
        i += 1;
        Ok(v)
    };
    if next("magic")? != "starkllm-box" || next("version")? != "1" {
        return Err("not a request of this version".into());
    }
    let action = match next("action")? {
        "open" => Action::Open,
        "run" => Action::Run,
        "close" => Action::Close,
        _ => return Err("bad action".into()),
    };
    let task = next("task")?.to_string();
    if task.is_empty() || task.len() > 32 || !task.chars().all(|c| c.is_ascii_alphanumeric()) {
        return Err("bad task".into());
    }
    let folder = next("folder")?.to_string();
    let temp = next("temp")?.to_string();
    for (name, p) in [("folder", &folder), ("temp", &temp)] {
        if !plain_path(p) || unsafe_folder(p, windir) {
            return Err(format!("{name} cannot be walled off"));
        }
    }
    let network = match next("network")? {
        "1" => true,
        "0" => false,
        _ => return Err("bad network".into()),
    };
    let seconds = number(next("seconds")?, 1, 3600, "seconds")?;
    let memory_mb = number(next("memory")?, 256, 65536, "memory")?;
    let processes = number(next("processes")?, 1, 1024, "processes")?;
    let n_read = number(next("read count")?, 0, MAX_READ as u32, "read count")? as usize;
    let mut read = Vec::with_capacity(n_read);
    for _ in 0..n_read {
        let r = next("read")?;
        if !plain_path(r) {
            return Err("bad read path".into());
        }
        read.push(r.to_string());
    }
    let n_cmd = number(next("argument count")?, 1, (MAX_ARGS + 1) as u32, "argument count")? as usize;
    let cmd = next("cmd")?.to_string();
    if !plain_path(&cmd) {
        return Err("bad program path".into());
    }
    let mut args = Vec::with_capacity(n_cmd - 1);
    for _ in 1..n_cmd {
        let a = next("argument")?;
        if a.len() > MAX_TEXT {
            return Err("argument too long".into());
        }
        args.push(a.to_string());
    }
    if i != f.len() {
        return Err("extra fields".into());
    }
    Ok(Request { action, task, folder, temp, network, seconds, memory_mb, processes, read, cmd, args })
}

#[cfg_attr(not(windows), allow(dead_code))]
/// One argument quoted for a Windows command line, so that the C runtime's parser reads it back unchanged.
pub fn quote_arg(a: &str) -> String {
    if !a.is_empty() && !a.chars().any(|c| c == ' ' || c == '\t' || c == '"' || c == '\n' || c == '\x0b') {
        return a.to_string();
    }
    let mut out = String::from("\"");
    let mut slashes = 0;
    for c in a.chars() {
        match c {
            '\\' => slashes += 1,
            '"' => {
                out.push_str(&"\\".repeat(slashes * 2 + 1));
                out.push('"');
                slashes = 0;
            }
            _ => {
                out.push_str(&"\\".repeat(slashes));
                out.push(c);
                slashes = 0;
            }
        }
    }
    out.push_str(&"\\".repeat(slashes * 2));
    out.push('"');
    out
}

#[cfg_attr(not(windows), allow(dead_code))]
pub fn command_line(cmd: &str, args: &[String]) -> String {
    std::iter::once(quote_arg(cmd)).chain(args.iter().map(|a| quote_arg(a))).collect::<Vec<_>>().join(" ")
}

/// Whether the command is a PowerShell (Windows PowerShell or PowerShell 7, by the name of its program): it runs in a
/// normal app container, because a PowerShell cannot start in the restricted kind (it needs event logging and the
/// registry settings that only normal app containers may use). Any other program, such as one StarkLLM starts directly
/// (a plain call allowed online: git, node, pip), runs in the restricted kind, and so do the programs it starts.
#[cfg_attr(not(windows), allow(dead_code))]
pub fn is_shell(cmd: &str) -> bool {
    cmd.rsplit(['\\', '/']).next().is_some_and(|name| name.eq_ignore_ascii_case("powershell.exe") || name.eq_ignore_ascii_case("pwsh.exe"))
}

/// The environment variables a walled command gets from the helper's own (the same list as desktop/sandbox-core.js
/// `minimalEnv`); everything else, secrets included, stays outside.
#[cfg_attr(not(windows), allow(dead_code))]
pub fn passes_env(name: &str) -> bool {
    const EXACT: [&str; 24] = [
        "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "SYSTEMDRIVE", "OS", "PROCESSOR_ARCHITECTURE", "PROCESSOR_IDENTIFIER",
        "NUMBER_OF_PROCESSORS", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)",
        "COMMONPROGRAMW6432", "PROGRAMDATA", "LANG", "TZ", "NODEFAULTCURRENTDIRECTORYINEXEPATH", "PAGER", "CI", "NO_COLOR", "FORCE_COLOR",
    ];
    const PREFIX: [&str; 2] = ["LC_", "GIT_"];
    const PROXY: [&str; 4] = ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"];
    let up = name.to_ascii_uppercase();
    EXACT.contains(&up.as_str()) || PREFIX.iter().any(|p| up.starts_with(p)) || PROXY.contains(&up.as_str())
        || up == "NPM_CONFIG_PROXY" || up == "NPM_CONFIG_HTTPS_PROXY"
}

#[cfg(test)]
mod tests {
    use super::*;
    const WIN: &str = "C:\\Windows";

    #[test]
    fn only_a_powershell_runs_in_a_normal_container() {
        for cmd in [r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\PowerShell.EXE", r"C:\Program Files\PowerShell\7\pwsh.exe"] {
            assert!(is_shell(cmd), "{cmd}");
        }
        for cmd in [r"C:\Program Files\Git\cmd\git.exe", r"C:\node\node.exe", r"C:\Windows\System32\cmd.exe", r"C:\x\powershell.exe.bat", r"C:\x\notpwsh.exe", ""] {
            assert!(!is_shell(cmd), "{cmd}");
        }
    }

    fn req(fields: &[&str]) -> Vec<u8> {
        format!("{}\0", fields.join("\0")).into_bytes()
    }
    fn good() -> Vec<&'static str> {
        vec!["starkllm-box", "1", "run", "T1", "C:\\proj", "C:\\proj-tmp\\box", "0", "600", "4096", "64", "1", "C:\\Users\\u\\.nvm", "3", "C:\\Windows\\System32\\cmd.exe", "/c", "npm test"]
    }

    #[test]
    fn reads_the_request_of_sandbox_core() {
        let r = parse(&req(&good()), WIN).unwrap();
        assert_eq!(r.action, Action::Run);
        assert_eq!(r.folder, "C:\\proj");
        assert!(!r.network);
        assert_eq!(r.read, vec!["C:\\Users\\u\\.nvm".to_string()]);
        assert_eq!(r.cmd, "C:\\Windows\\System32\\cmd.exe");
        assert_eq!(r.args, vec!["/c".to_string(), "npm test".to_string()]);
    }

    #[test]
    fn refuses_anything_else() {
        let cases: Vec<(usize, &str)> = vec![
            (0, "other"), (1, "2"), (2, "grant"), (3, "a/b"), (3, ""), (4, "proj"), (4, "C:\\"), (4, "C:\\Windows\\Temp"), (4, "C:\\Users"),
            (4, "C:\\Users\\u"), (4, "c:\\program files\\x"), (4, "C:\\proj\\..\\Windows"), (4, "\\\\server\\share"), (4, "C:\\proj:stream"),
            (5, "C:/tmp"), (6, "yes"), (7, "0"), (7, "99999"), (8, "10"), (9, "5000"), (10, "40"), (11, "relative"), (12, "0"), (13, "cmd.exe"),
        ];
        for (k, v) in cases {
            let mut f = good();
            f[k] = v;
            assert!(parse(&req(&f), WIN).is_err(), "field {k} = {v:?}");
        }
        let mut more = good();
        more.push("extra");
        assert!(parse(&req(&more), WIN).is_err(), "extra fields");
        assert!(parse(good().join("\0").as_bytes(), WIN).is_err(), "no NUL at the end");
        assert!(parse(&[0xff, 0xfe, 0], WIN).is_err(), "not UTF-8");
        assert!(parse(&vec![b'a'; MAX_INPUT + 1], WIN).is_err(), "too large");
    }

    #[test]
    fn home_folders_and_their_projects() {
        assert!(unsafe_folder("C:\\Users\\u", WIN));
        assert!(unsafe_folder("C:\\Users\\u\\", WIN));
        assert!(!unsafe_folder("C:\\Users\\u\\code\\p", WIN));
        assert!(!unsafe_folder("D:\\work", WIN));
        assert!(unsafe_folder("D:", WIN));
        assert!(unsafe_folder("d:\\WINDOWS\\x", "D:\\Windows"));
    }

    #[test]
    fn only_listed_variables_pass() {
        for k in ["PATH", "Path", "SystemRoot", "ComSpec", "LC_ALL", "GIT_PAGER", "GIT_CONFIG_COUNT", "https_proxy", "NO_PROXY", "CI"] {
            assert!(passes_env(k), "{k}");
        }
        for k in ["GITHUB_TOKEN", "OPENAI_API_KEY", "USERPROFILE", "APPDATA", "HOME", "SSH_AUTH_SOCK", "AWS_SECRET_ACCESS_KEY", "ELECTRON_RUN_AS_NODE", "NODE_OPTIONS"] {
            assert!(!passes_env(k), "{k}");
        }
    }

    #[test]
    fn quotes_like_the_c_runtime_reads() {
        assert_eq!(quote_arg("plain"), "plain");
        assert_eq!(quote_arg(""), "\"\"");
        assert_eq!(quote_arg("a b"), "\"a b\"");
        assert_eq!(quote_arg("say \"hi\""), "\"say \\\"hi\\\"\"");
        assert_eq!(quote_arg("C:\\dir with space\\"), "\"C:\\dir with space\\\\\"");
        assert_eq!(quote_arg("a\\\\\"b"), "\"a\\\\\\\\\\\"b\"");
        assert_eq!(command_line("C:\\p\\x.exe", &["-a".into(), "b c".into()]), "C:\\p\\x.exe -a \"b c\"");
    }
}
