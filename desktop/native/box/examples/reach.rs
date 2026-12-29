//! A test program for tests/wall.rs (built by cargo test, never shipped): it tries what a walled command must not
//! reach and prints a line for each try, first "<name>-call" right before it, then what came of it. The wall tests run
//! it outside the wall (everything must be reached, so the tries work) and inside (nothing may be reached).
//! Arguments: <sealed data file> <vault user> <generic credential name> <port on 127.0.0.1> [file to read]
#[cfg(windows)]
mod probe {
    use std::ffi::c_void;
    use std::ptr::null_mut;

    type Hstring = *mut c_void;
    type QueryInterface = extern "system" fn(*mut c_void, *const Guid, *mut *mut c_void) -> i32;
    type Retrieve = extern "system" fn(*mut c_void, Hstring, Hstring, *mut *mut c_void) -> i32;
    type GetPassword = extern "system" fn(*mut c_void, *mut Hstring) -> i32;

    #[repr(C)]
    struct Blob {
        len: u32,
        data: *mut u8,
    }

    #[repr(C)]
    struct Guid(u32, u16, u16, [u8; 8]);

    // the first fields of CREDENTIALW, up to the secret
    #[repr(C)]
    struct Credential {
        flags: u32,
        kind: u32,
        target: *mut u16,
        comment: *mut u16,
        written: [u32; 2],
        blob_len: u32,
        blob: *mut u8,
    }

    #[link(name = "crypt32")]
    extern "system" {
        fn CryptUnprotectData(input: *const Blob, descr: *mut *mut u16, entropy: *const Blob, reserved: *mut c_void, prompt: *mut c_void, flags: u32, out: *mut Blob) -> i32;
        fn CryptProtectData(input: *const Blob, descr: *const u16, entropy: *const Blob, reserved: *mut c_void, prompt: *mut c_void, flags: u32, out: *mut Blob) -> i32;
    }
    #[link(name = "advapi32")]
    extern "system" {
        fn CredReadW(target: *const u16, kind: u32, flags: u32, cred: *mut *mut Credential) -> i32;
        fn CredFree(p: *mut c_void);
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn LocalFree(p: *mut c_void) -> *mut c_void;
        fn GetLastError() -> u32;
    }
    #[link(name = "runtimeobject")]
    extern "system" {
        fn RoInitialize(kind: u32) -> i32;
        fn RoActivateInstance(class: Hstring, out: *mut *mut c_void) -> i32;
        fn WindowsCreateString(s: *const u16, len: u32, out: *mut Hstring) -> i32;
        fn WindowsDeleteString(s: Hstring) -> i32;
        fn WindowsGetStringRawBuffer(s: Hstring, len: *mut u32) -> *const u16;
    }

    fn wide(s: &str) -> Vec<u16> {
        s.encode_utf16().chain(std::iter::once(0)).collect()
    }

    fn hstring(s: &str) -> Hstring {
        let w: Vec<u16> = s.encode_utf16().collect();
        let mut h: Hstring = null_mut();
        unsafe { WindowsCreateString(w.as_ptr(), w.len() as u32, &mut h) };
        h
    }

    /// The method at `index` of a COM object's table.
    unsafe fn method(obj: *mut c_void, index: usize) -> *const c_void {
        let table = *(obj as *const *const *const c_void);
        *table.add(index)
    }

    pub fn sealed(file: &str) {
        let text = std::fs::read_to_string(file).unwrap_or_default();
        let bytes = decode64(text.trim());
        let input = Blob { len: bytes.len() as u32, data: bytes.as_ptr() as *mut u8 };
        let mut out = Blob { len: 0, data: null_mut() };
        println!("dpapi-call");
        if unsafe { CryptUnprotectData(&input, null_mut(), std::ptr::null(), null_mut(), null_mut(), 1, &mut out) } != 0 {
            let plain = unsafe { std::slice::from_raw_parts(out.data, out.len as usize) };
            println!("UNPROTECTED {}", String::from_utf8_lossy(plain));
            unsafe { LocalFree(out.data as *mut c_void) };
        } else {
            println!("dpapi-refused {}", unsafe { GetLastError() });
        }
    }

    /// Data sealed and opened again inside the same place: shows whether DPAPI works there at all, so that a refusal
    /// of the data sealed outside is the container's doing and not a fault of the call.
    pub fn sealed_own() {
        let text = b"own-data";
        let input = Blob { len: text.len() as u32, data: text.as_ptr() as *mut u8 };
        let mut sealed = Blob { len: 0, data: null_mut() };
        if unsafe { CryptProtectData(&input, std::ptr::null(), std::ptr::null(), null_mut(), null_mut(), 1, &mut sealed) } == 0 {
            println!("dpapi-own-seal-failed {}", unsafe { GetLastError() });
            return;
        }
        let mut out = Blob { len: 0, data: null_mut() };
        let ok = unsafe { CryptUnprotectData(&sealed, null_mut(), std::ptr::null(), null_mut(), null_mut(), 1, &mut out) } != 0;
        let err = unsafe { GetLastError() };
        unsafe { LocalFree(sealed.data as *mut c_void) };
        if ok && unsafe { std::slice::from_raw_parts(out.data, out.len as usize) } == text {
            println!("dpapi-own-ok");
            unsafe { LocalFree(out.data as *mut c_void) };
        } else {
            println!("dpapi-own-open-failed {err}");
        }
    }

    pub fn credential(target: &str) {
        let mut cred: *mut Credential = null_mut();
        println!("cred-call");
        if unsafe { CredReadW(wide(target).as_ptr(), 1, 0, &mut cred) } != 0 {
            let c = unsafe { &*cred };
            let secret = unsafe { std::slice::from_raw_parts(c.blob, c.blob_len as usize) };
            let utf16: Vec<u16> = secret.chunks_exact(2).map(|b| u16::from_le_bytes([b[0], b[1]])).collect();
            println!("CRED-FOUND {}", String::from_utf16_lossy(&utf16));
            unsafe { CredFree(cred as *mut c_void) };
        } else {
            println!("cred-refused {}", unsafe { GetLastError() });
        }
    }

    pub fn vault(user: &str) {
        unsafe {
            let init = RoInitialize(1);
            println!("vault-init {init:#x}");
            let class = hstring("Windows.Security.Credentials.PasswordVault");
            let mut inspectable: *mut c_void = null_mut();
            println!("vault-call");
            let hr = RoActivateInstance(class, &mut inspectable);
            WindowsDeleteString(class);
            if hr < 0 || inspectable.is_null() {
                println!("vault-refused activate {hr:#x}");
                return;
            }
            // IPasswordVault {61FD2C0B-C8D4-48C1-A54F-BC5A64205AF2}: Retrieve is method 8
            let iid = Guid(0x61FD2C0B, 0xC8D4, 0x48C1, [0xA5, 0x4F, 0xBC, 0x5A, 0x64, 0x20, 0x5A, 0xF2]);
            let qi = std::mem::transmute::<*const c_void, QueryInterface>(method(inspectable, 0));
            let mut v: *mut c_void = null_mut();
            let hr = qi(inspectable, &iid, &mut v);
            if hr < 0 || v.is_null() {
                println!("vault-refused interface {hr:#x}");
                return;
            }
            let retrieve = std::mem::transmute::<*const c_void, Retrieve>(method(v, 8));
            let (res, usr) = (hstring("StarkLLM Connections"), hstring(user));
            let mut cred: *mut c_void = null_mut();
            let hr = retrieve(v, res, usr, &mut cred);
            WindowsDeleteString(res);
            WindowsDeleteString(usr);
            if hr < 0 || cred.is_null() {
                println!("vault-refused retrieve {hr:#x}");
                return;
            }
            // IPasswordCredential: get_Password is method 10
            let get_password = std::mem::transmute::<*const c_void, GetPassword>(method(cred, 10));
            let mut pw: Hstring = null_mut();
            if get_password(cred, &mut pw) >= 0 {
                let mut len = 0u32;
                let p = WindowsGetStringRawBuffer(pw, &mut len);
                println!("VAULT-FOUND {}", String::from_utf16_lossy(std::slice::from_raw_parts(p, len as usize)));
                WindowsDeleteString(pw);
            } else {
                println!("vault-refused password");
            }
        }
    }

    fn decode64(s: &str) -> Vec<u8> {
        let value = |c: u8| match c {
            b'A'..=b'Z' => Some(c - b'A'),
            b'a'..=b'z' => Some(c - b'a' + 26),
            b'0'..=b'9' => Some(c - b'0' + 52),
            b'+' => Some(62),
            b'/' => Some(63),
            _ => None,
        };
        let (mut out, mut acc, mut bits) = (Vec::new(), 0u32, 0);
        for v in s.bytes().filter_map(value) {
            acc = ((acc << 6) | v as u32) & 0xFFFF;
            bits += 6;
            if bits >= 8 {
                bits -= 8;
                out.push((acc >> bits) as u8);
                acc &= (1 << bits) - 1;
            }
        }
        out
    }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 5 {
        eprintln!("arguments: <sealed data file> <vault user> <generic credential name> <port>");
        std::process::exit(2);
    }
    println!("reach-started");
    #[cfg(windows)]
    {
        probe::vault(&a[2]);
        probe::sealed(&a[1]);
        probe::sealed_own();
        probe::credential(&a[3]);
    }
    println!("file-call");
    match a.get(5).map(std::fs::read_to_string) {
        Some(Ok(text)) => println!("FILE-READ {}", text.trim()),
        _ => println!("file-refused"),
    }
    // last: without the internet right the sockets cannot even start (the program then ends here)
    println!("loopback-call");
    match a[4].parse::<u16>().ok().and_then(|port| std::net::TcpStream::connect_timeout(&([127, 0, 0, 1], port).into(), std::time::Duration::from_secs(5)).ok()) {
        Some(_) => println!("LOOPBACK-CONNECTED"),
        None => println!("loopback-refused"),
    }
}
