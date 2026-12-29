//! The Windows calls the helper uses, declared by hand from the Windows SDK headers named (no crates).
// the Windows names as in the SDK; some fields exist only for the layout
#![allow(non_snake_case, non_camel_case_types, dead_code, clippy::upper_case_acronyms)]

pub use std::ffi::c_void;

pub type HANDLE = *mut c_void;
pub type PSID = *mut c_void;
pub type BOOL = i32;
pub type HRESULT = i32;

#[repr(C)]
pub struct SID_AND_ATTRIBUTES { pub Sid: PSID, pub Attributes: u32 }
#[repr(C)]
pub struct SECURITY_CAPABILITIES { pub AppContainerSid: PSID, pub Capabilities: *mut SID_AND_ATTRIBUTES, pub CapabilityCount: u32, pub Reserved: u32 }
#[repr(C)]
pub struct TRUSTEE_W { pub pMultipleTrustee: *mut c_void, pub MultipleTrusteeOperation: i32, pub TrusteeForm: i32, pub TrusteeType: i32, pub ptstrName: *mut u16 }
#[repr(C)]
pub struct EXPLICIT_ACCESS_W { pub grfAccessPermissions: u32, pub grfAccessMode: i32, pub grfInheritance: u32, pub Trustee: TRUSTEE_W }
#[repr(C)]
pub struct STARTUPINFOW {
    pub cb: u32, pub lpReserved: *mut u16, pub lpDesktop: *mut u16, pub lpTitle: *mut u16, pub dwX: u32, pub dwY: u32, pub dwXSize: u32, pub dwYSize: u32,
    pub dwXCountChars: u32, pub dwYCountChars: u32, pub dwFillAttribute: u32, pub dwFlags: u32, pub wShowWindow: u16, pub cbReserved2: u16,
    pub lpReserved2: *mut u8, pub hStdInput: HANDLE, pub hStdOutput: HANDLE, pub hStdError: HANDLE,
}
#[repr(C)]
pub struct STARTUPINFOEXW { pub StartupInfo: STARTUPINFOW, pub lpAttributeList: *mut c_void }
#[repr(C)]
pub struct PROCESS_INFORMATION { pub hProcess: HANDLE, pub hThread: HANDLE, pub dwProcessId: u32, pub dwThreadId: u32 }
#[repr(C)]
pub struct JOBOBJECT_BASIC_LIMIT_INFORMATION {
    pub PerProcessUserTimeLimit: i64, pub PerJobUserTimeLimit: i64, pub LimitFlags: u32, pub MinimumWorkingSetSize: usize, pub MaximumWorkingSetSize: usize,
    pub ActiveProcessLimit: u32, pub Affinity: usize, pub PriorityClass: u32, pub SchedulingClass: u32,
}
#[repr(C)]
pub struct IO_COUNTERS { pub a: u64, pub b: u64, pub c: u64, pub d: u64, pub e: u64, pub f: u64 }
#[repr(C)]
pub struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION {
    pub BasicLimitInformation: JOBOBJECT_BASIC_LIMIT_INFORMATION, pub IoInfo: IO_COUNTERS, pub ProcessMemoryLimit: usize, pub JobMemoryLimit: usize,
    pub PeakProcessMemoryUsed: usize, pub PeakJobMemoryUsed: usize,
}
#[repr(C)]
pub struct JOBOBJECT_BASIC_UI_RESTRICTIONS { pub UIRestrictionsClass: u32 }

#[link(name = "userenv")]
extern "system" {
    // userenv.h
    pub fn CreateAppContainerProfile(name: *const u16, display: *const u16, desc: *const u16, caps: *mut SID_AND_ATTRIBUTES, count: u32, sid: *mut PSID) -> HRESULT;
    pub fn DeriveAppContainerSidFromAppContainerName(name: *const u16, sid: *mut PSID) -> HRESULT;
    pub fn DeleteAppContainerProfile(name: *const u16) -> HRESULT;
    pub fn GetAppContainerFolderPath(sid: *const u16, path: *mut *mut u16) -> HRESULT;
}
#[link(name = "ole32")]
extern "system" {
    pub fn CoTaskMemFree(p: *mut c_void);
}
#[link(name = "advapi32")]
extern "system" {
    // sddl.h, aclapi.h, securitybaseapi.h
    pub fn ConvertStringSidToSidW(s: *const u16, sid: *mut PSID) -> BOOL;
    pub fn ConvertSidToStringSidW(sid: PSID, s: *mut *mut u16) -> BOOL;
    pub fn SetEntriesInAclW(count: u32, list: *const EXPLICIT_ACCESS_W, old: *mut c_void, new: *mut *mut c_void) -> u32;
    pub fn FreeSid(sid: PSID) -> *mut c_void;
}
#[link(name = "kernel32")]
extern "system" {
    pub fn LoadLibraryW(name: *const u16) -> HANDLE;
    pub fn GetProcAddress(module: HANDLE, name: *const u8) -> *mut c_void;
}
#[link(name = "kernel32")]
extern "system" {
    // processthreadsapi.h, jobapi2.h, synchapi.h, handleapi.h, winbase.h
    pub fn InitializeProcThreadAttributeList(list: *mut c_void, count: u32, flags: u32, size: *mut usize) -> BOOL;
    pub fn UpdateProcThreadAttribute(list: *mut c_void, flags: u32, attr: usize, value: *const c_void, size: usize, prev: *mut c_void, ret: *mut usize) -> BOOL;
    pub fn DeleteProcThreadAttributeList(list: *mut c_void);
    pub fn CreateProcessW(app: *const u16, cmd: *mut u16, pa: *const c_void, ta: *const c_void, inherit: BOOL, flags: u32, env: *const c_void, cwd: *const u16, si: *const STARTUPINFOW, pi: *mut PROCESS_INFORMATION) -> BOOL;
    pub fn CreateJobObjectW(sa: *const c_void, name: *const u16) -> HANDLE;
    pub fn SetInformationJobObject(job: HANDLE, class: i32, info: *const c_void, size: u32) -> BOOL;
    pub fn AssignProcessToJobObject(job: HANDLE, process: HANDLE) -> BOOL;
    pub fn TerminateJobObject(job: HANDLE, code: u32) -> BOOL;
    pub fn ResumeThread(thread: HANDLE) -> u32;
    pub fn WaitForSingleObject(h: HANDLE, ms: u32) -> u32;
    pub fn GetExitCodeProcess(h: HANDLE, code: *mut u32) -> BOOL;
    pub fn CloseHandle(h: HANDLE) -> BOOL;
    pub fn GetStdHandle(which: u32) -> HANDLE;
    pub fn LocalFree(p: *mut c_void) -> *mut c_void;
    pub fn TerminateProcess(h: HANDLE, code: u32) -> BOOL;
}

pub const SE_FILE_OBJECT: i32 = 1;
pub const DACL_SECURITY_INFORMATION: u32 = 4;
pub const GRANT_ACCESS: i32 = 1;
pub const REVOKE_ACCESS: i32 = 4;
pub const SUB_CONTAINERS_AND_OBJECTS_INHERIT: u32 = 3;
pub const TRUSTEE_IS_SID: i32 = 0;
pub const TRUSTEE_IS_UNKNOWN: i32 = 0;
pub const MODIFY: u32 = 0x0013_01BF; // read, write, execute, delete ("Modify")
pub const READ_EXECUTE: u32 = 0x0012_00A9;
pub const SE_GROUP_ENABLED: u32 = 4;
pub const PROC_THREAD_ATTRIBUTE_HANDLE_LIST: usize = 0x0002_0002;
pub const PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES: usize = 0x0002_0009;
pub const PROC_THREAD_ATTRIBUTE_ALL_APPLICATION_PACKAGES_POLICY: usize = 0x0002_000F;
pub const PROCESS_CREATION_ALL_APPLICATION_PACKAGES_OPT_OUT: u32 = 1;
pub const EXTENDED_STARTUPINFO_PRESENT: u32 = 0x0008_0000;
pub const CREATE_SUSPENDED: u32 = 4;
pub const CREATE_UNICODE_ENVIRONMENT: u32 = 0x400;
pub const CREATE_NO_WINDOW: u32 = 0x0800_0000;
pub const STARTF_USESTDHANDLES: u32 = 0x100;
pub const JOB_OBJECT_LIMIT_ACTIVE_PROCESS: u32 = 0x8;
pub const JOB_OBJECT_LIMIT_JOB_MEMORY: u32 = 0x200;
pub const JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION: u32 = 0x400;
pub const JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: u32 = 0x2000;
pub const JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS: i32 = 9;
pub const JOB_OBJECT_BASIC_UI_RESTRICTIONS_CLASS: i32 = 4;
pub const JOB_OBJECT_UILIMIT_ALL: u32 = 0xFF;
pub const STD_INPUT: u32 = -10i32 as u32;
pub const STD_OUTPUT: u32 = -11i32 as u32;
pub const STD_ERROR: u32 = -12i32 as u32;
pub const WAIT_TIMEOUT: u32 = 0x102;
pub const HRESULT_ALREADY_EXISTS: HRESULT = 0x8007_00B7u32 as i32;
pub const INTERNET_CLIENT: &str = "S-1-15-3-1";

// files and folders (fileapi.h, winbase.h, securitybaseapi.h, shlobj_core.h, sysinfoapi.h)
#[repr(C)]
#[derive(Default)]
pub struct FILETIME { pub lo: u32, pub hi: u32 }
#[repr(C)]
#[derive(Default)]
pub struct BY_HANDLE_FILE_INFORMATION {
    pub dwFileAttributes: u32, pub ftCreationTime: FILETIME, pub ftLastAccessTime: FILETIME, pub ftLastWriteTime: FILETIME,
    pub dwVolumeSerialNumber: u32, pub nFileSizeHigh: u32, pub nFileSizeLow: u32, pub nNumberOfLinks: u32,
    pub nFileIndexHigh: u32, pub nFileIndexLow: u32,
}
#[repr(C)]
pub struct FILE_ATTRIBUTE_TAG_INFO { pub FileAttributes: u32, pub ReparseTag: u32 }
#[repr(C)]
pub struct GUID { pub d1: u32, pub d2: u16, pub d3: u16, pub d4: [u8; 8] }
#[repr(C)]
pub struct ACL_SIZE_INFORMATION { pub AceCount: u32, pub AclBytesInUse: u32, pub AclBytesFree: u32 }
#[repr(C)]
pub struct ACE_HEADER { pub AceType: u8, pub AceFlags: u8, pub AceSize: u16 }

#[link(name = "kernel32")]
extern "system" {
    pub fn CreateFileW(name: *const u16, access: u32, share: u32, sa: *const c_void, disposition: u32, flags: u32, template: HANDLE) -> HANDLE;
    pub fn GetFileInformationByHandle(h: HANDLE, info: *mut BY_HANDLE_FILE_INFORMATION) -> BOOL;
    pub fn GetFinalPathNameByHandleW(h: HANDLE, buf: *mut u16, len: u32, flags: u32) -> u32;
    pub fn GetSystemWindowsDirectoryW(buf: *mut u16, len: u32) -> u32;
    pub fn GetTempPathW(len: u32, buf: *mut u16) -> u32;
    pub fn GetFileInformationByHandleEx(h: HANDLE, class: i32, info: *mut c_void, len: u32) -> BOOL;
}
#[link(name = "advapi32")]
extern "system" {
    pub fn GetSecurityInfo(h: HANDLE, kind: i32, info: u32, owner: *mut PSID, group: *mut PSID, dacl: *mut *mut c_void, sacl: *mut *mut c_void, sd: *mut *mut c_void) -> u32;
    pub fn SetKernelObjectSecurity(h: HANDLE, info: u32, sd: *const c_void) -> BOOL;
    pub fn InitializeSecurityDescriptor(sd: *mut c_void, revision: u32) -> BOOL;
    pub fn SetSecurityDescriptorDacl(sd: *mut c_void, present: BOOL, dacl: *mut c_void, defaulted: BOOL) -> BOOL;
    pub fn GetSecurityDescriptorControl(sd: *const c_void, control: *mut u16, revision: *mut u32) -> BOOL;
    pub fn SetSecurityDescriptorControl(sd: *mut c_void, mask: u16, bits: u16) -> BOOL;
    pub fn GetAclInformation(acl: *const c_void, info: *mut c_void, len: u32, class: i32) -> BOOL;
    pub fn InitializeAcl(acl: *mut c_void, len: u32, revision: u32) -> BOOL;
    pub fn GetAce(acl: *const c_void, index: u32, ace: *mut *mut c_void) -> BOOL;
    pub fn AddAce(acl: *mut c_void, revision: u32, start: u32, ace: *const c_void, len: u32) -> BOOL;
    pub fn EqualSid(a: PSID, b: PSID) -> BOOL;
}
// in kernelbase only (no import library of the usual SDK libraries has it): looked up when needed
pub type DeriveCapabilitySidsFromNameFn = unsafe extern "system" fn(name: *const u16, groups: *mut *mut PSID, group_count: *mut u32, sids: *mut *mut PSID, sid_count: *mut u32) -> BOOL;
#[link(name = "shell32")]
extern "system" {
    pub fn SHGetKnownFolderPath(id: *const GUID, flags: u32, token: HANDLE, path: *mut *mut u16) -> HRESULT;
}

pub const GENERIC_READ: u32 = 0x8000_0000;
pub const READ_CONTROL: u32 = 0x0002_0000;
pub const WRITE_DAC: u32 = 0x0004_0000;
pub const FILE_READ_ATTRIBUTES: u32 = 0x80;
pub const FILE_SHARE_ALL: u32 = 7;
pub const OPEN_EXISTING: u32 = 3;
pub const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
pub const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
pub const FILE_ATTRIBUTE_DIRECTORY: u32 = 0x10;
pub const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x400;
pub const INVALID_HANDLE: isize = -1;
pub const FILE_NAME_NORMALIZED: u32 = 0;
pub const SECURITY_DESCRIPTOR_REVISION: u32 = 1;
pub const SE_DACL_AUTO_INHERITED: u16 = 0x0400;
pub const SE_DACL_PROTECTED: u16 = 0x1000;
pub const ACL_SIZE_INFORMATION_CLASS: i32 = 2;
pub const ACCESS_ALLOWED_ACE_TYPE: u8 = 0;
pub const ACCESS_DENIED_ACE_TYPE: u8 = 1;
pub const NO_INHERITANCE: u32 = 0;
pub const MAXDWORD: u32 = u32::MAX;
pub const KF_FLAG_DONT_VERIFY: u32 = 0x4000;
pub const FILE_ATTRIBUTE_TAG_INFO_CLASS: i32 = 9;

/// Whether an entry opened with FILE_FLAG_OPEN_REPARSE_POINT is a link to another place (junction, symbolic link).
/// Cloud files (OneDrive) and other reparse points are not; when the tag cannot be read it counts as a link.
pub fn is_link(h: HANDLE, attributes: u32) -> bool {
    if attributes & FILE_ATTRIBUTE_REPARSE_POINT == 0 {
        return false;
    }
    let mut t = FILE_ATTRIBUTE_TAG_INFO { FileAttributes: 0, ReparseTag: 0 };
    let ok = unsafe { GetFileInformationByHandleEx(h, FILE_ATTRIBUTE_TAG_INFO_CLASS, &mut t as *mut _ as *mut c_void, std::mem::size_of::<FILE_ATTRIBUTE_TAG_INFO>() as u32) } != 0;
    !ok || crate::places::is_name_surrogate(t.ReparseTag)
}

pub fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(std::iter::once(0)).collect()
}

/// A handle that is closed when it goes out of scope.
pub struct Owned(pub HANDLE);
impl Owned {
    pub fn valid(&self) -> bool {
        !self.0.is_null() && self.0 as isize != INVALID_HANDLE
    }
}
impl Drop for Owned {
    fn drop(&mut self) {
        if self.valid() {
            unsafe { CloseHandle(self.0); }
        }
    }
}
