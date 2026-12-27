//! The container's rights on a folder tree, set by the helper's own walk instead of Windows' propagation:
//!  - every entry is opened as itself (FILE_FLAG_OPEN_REPARSE_POINT) and a link (a reparse point that names another
//!    place) is never followed or entered, so a junction to a folder elsewhere gives nothing there;
//!  - a file with more than one name (a hard link, as pnpm's store or a local git clone makes them) is only read: its
//!    rights belong to the file, and another project uses it outside the wall;
//!  - the rights are written with SetKernelObjectSecurity, which changes only that one entry (no propagation);
//!    folders get them as inheritable, so what the command creates inside inherits them;
//!  - taking back removes every entry of the container from every name in the tree, links included, also the ones
//!    that new files inherited.
use crate::winapi::*;
use std::os::windows::ffi::OsStrExt;
use std::path::PathBuf;
use std::ptr::null_mut;

#[derive(Debug, Default)]
pub struct Count {
    pub entries: u64,
    /// files with more than one name: read only
    pub shared: u64,
    /// links: not entered
    pub links: u64,
    /// entries that could not be changed
    pub failed: u64,
}

fn wide_path(p: &PathBuf) -> Vec<u16> {
    p.as_os_str().encode_wide().chain(std::iter::once(0)).collect()
}

/// Writes this DACL onto the entry, keeping its protection and auto-inherit flags; no propagation to anything else.
unsafe fn apply(h: HANDLE, acl: *mut c_void, control: u16) -> bool {
    let mut sd = [0usize; 8]; // SECURITY_DESCRIPTOR is 40 bytes on x64
    let p = sd.as_mut_ptr() as *mut c_void;
    let keep = SE_DACL_AUTO_INHERITED | SE_DACL_PROTECTED;
    InitializeSecurityDescriptor(p, SECURITY_DESCRIPTOR_REVISION) != 0
        && SetSecurityDescriptorDacl(p, 1, acl, 0) != 0
        && SetSecurityDescriptorControl(p, keep, control & keep) != 0
        && SetKernelObjectSecurity(h, DACL_SECURITY_INFORMATION, p) != 0
}

/// The entry's DACL (to be freed with LocalFree(sd)) and its control flags.
unsafe fn dacl_of(h: HANDLE) -> Option<(*mut c_void, *mut c_void, u16)> {
    let mut dacl: *mut c_void = null_mut();
    let mut sd: *mut c_void = null_mut();
    if GetSecurityInfo(h, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, null_mut(), null_mut(), &mut dacl, null_mut(), &mut sd) != 0 {
        return None;
    }
    let mut control = 0u16;
    let mut rev = 0u32;
    GetSecurityDescriptorControl(sd, &mut control, &mut rev);
    Some((dacl, sd, control))
}

unsafe fn grant_on(h: HANDLE, sid: PSID, access: u32, inherit: u32) -> bool {
    let Some((dacl, sd, control)) = dacl_of(h) else { return false };
    let ea = EXPLICIT_ACCESS_W {
        grfAccessPermissions: access,
        grfAccessMode: GRANT_ACCESS,
        grfInheritance: inherit,
        Trustee: TRUSTEE_W { pMultipleTrustee: null_mut(), MultipleTrusteeOperation: 0, TrusteeForm: TRUSTEE_IS_SID, TrusteeType: TRUSTEE_IS_UNKNOWN, ptstrName: sid as *mut u16 },
    };
    let mut new_acl: *mut c_void = null_mut();
    let ok = SetEntriesInAclW(1, &ea, dacl, &mut new_acl) == 0 && apply(h, new_acl, control);
    if !new_acl.is_null() {
        LocalFree(new_acl);
    }
    LocalFree(sd);
    ok
}

/// Removes every allow or deny entry of this SID (explicit or inherited). Ok(false) when there was none.
unsafe fn revoke_on(h: HANDLE, sid: PSID) -> Result<bool, ()> {
    let Some((dacl, sd, control)) = dacl_of(h) else { return Err(()) };
    if dacl.is_null() {
        LocalFree(sd);
        return Ok(false);
    }
    let mut info = ACL_SIZE_INFORMATION { AceCount: 0, AclBytesInUse: 0, AclBytesFree: 0 };
    if GetAclInformation(dacl, &mut info as *mut _ as *mut c_void, std::mem::size_of::<ACL_SIZE_INFORMATION>() as u32, ACL_SIZE_INFORMATION_CLASS) == 0 {
        LocalFree(sd);
        return Err(());
    }
    let rev = *(dacl as *const u8) as u32; // ACL.AclRevision
    let mut buf = vec![0u32; (info.AclBytesInUse as usize).div_ceil(4) + 2];
    let new_acl = buf.as_mut_ptr() as *mut c_void;
    if InitializeAcl(new_acl, (buf.len() * 4) as u32, rev) == 0 {
        LocalFree(sd);
        return Err(());
    }
    let mut removed = false;
    for i in 0..info.AceCount {
        let mut ace: *mut c_void = null_mut();
        if GetAce(dacl, i, &mut ace) == 0 {
            LocalFree(sd);
            return Err(());
        }
        let head = &*(ace as *const ACE_HEADER);
        // ACCESS_ALLOWED_ACE / ACCESS_DENIED_ACE: header (4), mask (4), then the SID
        if (head.AceType == ACCESS_ALLOWED_ACE_TYPE || head.AceType == ACCESS_DENIED_ACE_TYPE) && EqualSid((ace as *mut u8).add(8) as PSID, sid) != 0 {
            removed = true;
            continue;
        }
        if AddAce(new_acl, rev, MAXDWORD, ace, head.AceSize as u32) == 0 {
            LocalFree(sd);
            return Err(());
        }
    }
    let ok = !removed || apply(h, new_acl, control);
    LocalFree(sd);
    if ok { Ok(removed) } else { Err(()) }
}

/// Whether the entry holds any allow or deny entry of this SID, or with `allow_only` an allow entry (needs only
/// READ_CONTROL).
unsafe fn holds(h: HANDLE, sid: PSID, allow_only: bool) -> Result<bool, ()> {
    let Some((dacl, sd, _)) = dacl_of(h) else { return Err(()) };
    let mut found = false;
    if !dacl.is_null() {
        let mut info = ACL_SIZE_INFORMATION { AceCount: 0, AclBytesInUse: 0, AclBytesFree: 0 };
        if GetAclInformation(dacl, &mut info as *mut _ as *mut c_void, std::mem::size_of::<ACL_SIZE_INFORMATION>() as u32, ACL_SIZE_INFORMATION_CLASS) != 0 {
            for i in 0..info.AceCount {
                let mut ace: *mut c_void = null_mut();
                if GetAce(dacl, i, &mut ace) == 0 {
                    continue;
                }
                let head = &*(ace as *const ACE_HEADER);
                let kind = head.AceType == ACCESS_ALLOWED_ACE_TYPE || (!allow_only && head.AceType == ACCESS_DENIED_ACE_TYPE);
                if kind && EqualSid((ace as *mut u8).add(8) as PSID, sid) != 0 {
                    found = true;
                    break;
                }
            }
        }
    }
    LocalFree(sd);
    Ok(found)
}

/// Whether the restricted containers may read this file without a right of the task: an allow entry of ALL
/// RESTRICTED APPLICATION PACKAGES (S-1-15-2-2) on it, its own or inherited, as Windows gives on its own folders.
pub fn open_to_restricted(path: &str) -> bool {
    let h = open_entry(&wide(path), READ_CONTROL);
    if !h.valid() {
        return false;
    }
    let mut sid: PSID = null_mut();
    if unsafe { ConvertStringSidToSidW(wide("S-1-15-2-2").as_ptr(), &mut sid) } == 0 {
        return false;
    }
    let found = unsafe { holds(h.0, sid, true) } == Ok(true);
    unsafe { LocalFree(sid) };
    found
}

fn open_entry(w: &[u16], access: u32) -> Owned {
    Owned(unsafe {
        CreateFileW(w.as_ptr(), access, FILE_SHARE_ALL, std::ptr::null(), OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT, null_mut())
    })
}

/// Gives the container `access` on the tree under `root` (grant), or takes every right of it back (not grant).
/// `root` is a checked drive path that is not a link (src/winpath.rs).
pub fn walk(root: &str, sid: PSID, access: u32, grant: bool) -> Result<Count, String> {
    let mut c = Count::default();
    let mut stack = vec![PathBuf::from(format!(r"\\?\{root}"))];
    let mut first = true;
    while let Some(path) = stack.pop() {
        let w = wide_path(&path);
        let mut h = open_entry(&w, READ_CONTROL | WRITE_DAC | FILE_READ_ATTRIBUTES);
        let writable = h.valid();
        if !writable && !grant {
            // an entry whose rights cannot be changed: fine when it holds nothing of the container (it never got any)
            h = open_entry(&w, READ_CONTROL | FILE_READ_ATTRIBUTES);
        }
        let mut info = BY_HANDLE_FILE_INFORMATION::default();
        if !h.valid() || unsafe { GetFileInformationByHandle(h.0, &mut info) } == 0 {
            if first {
                return Err(format!("{root} cannot be opened"));
            }
            c.failed += 1;
            continue;
        }
        let link = is_link(h.0, info.dwFileAttributes); // a junction or symbolic link; a OneDrive file is a file
        let folder = info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY != 0;
        if first && (link || !folder) {
            return Err(format!("{root} is not a plain folder"));
        }
        first = false;
        c.entries += 1;
        if c.entries % 20000 == 0 {
            eprintln!("starkllm-box: {} entries so far", c.entries);
        }
        if grant {
            if link {
                c.links += 1; // nothing on a link, nothing behind it
                continue;
            }
            let (a, inherit) = if folder {
                (access, SUB_CONTAINERS_AND_OBJECTS_INHERIT)
            } else if info.nNumberOfLinks > 1 {
                c.shared += 1;
                (access & READ_EXECUTE, NO_INHERITANCE)
            } else {
                (access, NO_INHERITANCE)
            };
            if !unsafe { grant_on(h.0, sid, a, inherit) } {
                c.failed += 1;
            }
        } else {
            // the link itself may have inherited the right when the command made it: taken back, not entered
            let done = if writable { unsafe { revoke_on(h.0, sid) }.is_ok() } else { (unsafe { holds(h.0, sid, false) }) == Ok(false) };
            if !done {
                c.failed += 1;
            }
            if link {
                c.links += 1;
                continue;
            }
        }
        if folder {
            drop(h);
            match std::fs::read_dir(&path) {
                Ok(entries) => {
                    for e in entries.flatten() {
                        stack.push(e.path());
                    }
                }
                Err(_) => c.failed += 1,
            }
        }
    }
    Ok(c)
}
