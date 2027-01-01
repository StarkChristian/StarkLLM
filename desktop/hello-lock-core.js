// The app lock with Windows Hello (Touch ID on a Mac): the rules, without Electron, so the tests can load them.
// Off by default. When on, StarkLLM is locked at the start, at once when the PC is locked or goes to sleep, and after the
// chosen minutes without use of the PC or with the window minimised or closed to the tray. While it is locked, the window shows only the
// lock page and phones are refused. StarkLLM keeps no PIN, password or fingerprint: Windows (or macOS) checks the person and
// only says yes or no.

const MINUTES = [1, 5, 15, 60];
const DEFAULT_MINUTES = 5;

function normalSettings(s) {
  const o = s && typeof s === 'object' ? s : {};
  const minutes = Number(o.minutes);
  const out = { enabled: o.enabled === true, minutes: MINUTES.includes(minutes) ? minutes : DEFAULT_MINUTES };
  // Mac: Touch ID was there when the lock was turned on (then only a removal of every finger, which needs the Mac
  // password, switches the lock off by itself)
  if (out.enabled && o.touchIdAtEnable === true) out.touchIdAtEnable = true;
  return out;
}

// The answers of Windows (UserConsentVerifierAvailability / UserConsentVerificationResult) and of macOS, in our words:
// ok, canceled, not-set-up, busy, too-many, blocked, failed
const WINDOWS_WORDS = {
  Available: 'available', Verified: 'ok', Canceled: 'canceled',
  DeviceNotPresent: 'not-set-up', NotConfiguredForUser: 'not-set-up', DisabledByPolicy: 'blocked',
  DeviceBusy: 'busy', RetriesExhausted: 'too-many',
};

// the helper prints one line "R:<word of Windows>"; anything else (no WinRT, a blocked PowerShell) is a failure
function helloResult(stdout) {
  const m = String(stdout || '').match(/^R:(\w+)\s*$/m);
  return (m && WINDOWS_WORDS[m[1]]) || 'failed';
}

// The Windows Hello helper: Windows PowerShell 5.1 (part of every Windows 10/11) calls UserConsentVerifier through WinRT.
// No file is written and nothing is installed. The message comes in the environment (STARKLLM_HELLO_MSG), so no text of
// the user's language passes through the command line. Mode "check" only asks whether Windows Hello is set up.
function helloScript(mode) {
  return [
    "$ErrorActionPreference = 'Stop'",
    'Add-Type -AssemblyName System.Runtime.WindowsRuntime',
    "$as = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1",
    'function Wait-Op($op, [Type]$type) { $task = $as.MakeGenericMethod($type).Invoke($null, @($op)); [void]$task.Wait(-1); $task.Result }',
    '$v = [Windows.Security.Credentials.UI.UserConsentVerifier, Windows.Security.Credentials.UI, ContentType = WindowsRuntime]',
    '$a = Wait-Op ($v::CheckAvailabilityAsync()) ([Windows.Security.Credentials.UI.UserConsentVerifierAvailability])',
    mode === 'check'
      ? 'Write-Output "R:$a"'
      : "if (\"$a\" -ne 'Available') { Write-Output \"R:$a\" } else { $r = Wait-Op ($v::RequestVerificationAsync([string]$env:STARKLLM_HELLO_MSG)) ([Windows.Security.Credentials.UI.UserConsentVerificationResult]); Write-Output \"R:$r\" }",
  ].join('; ');
}

/**
 * The state of the lock. settings: { enabled, minutes }; save(settings): writes them; now(): the time in ms.
 * verify(): asks Windows Hello / Touch ID, resolves to 'ok' or a word of WINDOWS_WORDS; available(): 'available' or why not.
 */
// Windows Hello cannot be asked at all (removed, turned off by a policy, or the helper fails): then signing in to Windows
// again opens StarkLLM (Windows checks the person). Never after a wrong or cancelled try, or too many tries.
const NO_HELLO = new Set(['not-set-up', 'blocked', 'failed']);

function createLockState({ settings, save = () => {}, now = () => Date.now() } = {}) {
  let s = normalSettings(settings);
  let locked = s.enabled;          // asked at the start of the app
  let asking = false;              // one question at a time
  let awaySince = null;            // the window is minimised or closed, the PC is locked or asleep
  let noHelloAt = null;            // when Windows Hello last could not be asked (the way out by signing in is open)
  let screenLockedAt = null;       // when the computer was last locked
  const opened = () => { locked = false; awaySince = null; noHelloAt = null; screenLockedAt = null; };
  const limit = () => s.minutes * 60 * 1000;

  function lock() {
    if (!s.enabled || locked) return false;
    locked = true;
    return true;
  }

  async function ask(verify) {
    if (asking) return 'busy';
    asking = true;
    try {
      const r = await verify();
      return typeof r === 'string' ? r : 'failed';
    } catch {
      return 'failed';
    } finally {
      asking = false;
    }
  }

  return {
    settings: () => ({ ...s }),
    isLocked: () => locked,
    isAsking: () => asking,
    // the user left: from now on the minutes count
    away(at = now()) { if (awaySince === null) awaySince = at; },
    // the user is back; true when StarkLLM is (now) locked
    back(at = now()) {
      if (awaySince !== null && at - awaySince >= limit()) lock();
      awaySince = null;
      return locked;
    },
    // every few seconds: idleSeconds is the time since the last key or mouse use on the whole PC; true when it locked now
    tick(idleSeconds, at = now()) {
      if (!s.enabled || locked) return false;
      const idle = Number(idleSeconds) * 1000 >= limit();
      const gone = awaySince !== null && at - awaySince >= limit();
      return idle || gone ? lock() : false;
    },
    lockNow: lock,
    // reach (Mac): can Touch ID be asked? 'available'; 'absent' (truly not there: no finger enrolled, or no Touch ID at
    // all on a Mac where it was not there when the lock was turned on): the lock switches itself off and StarkLLM opens,
    // so there is never a dead end; anything else ('locked-out', or an error): StarkLLM stays locked. Too many wrong
    // fingers never switch the lock off: macOS allows Touch ID again after the Mac is unlocked with its password.
    // signIn (Windows): when Windows Hello cannot be asked, the answer says so ({ error, signIn: true }), and locking the
    // computer and signing in to Windows again opens StarkLLM (screenLocked, signedInAgain)
    async unlock(verify, { reach = null, signIn = false } = {}) {
      if (!locked) return { ok: true };
      if (reach && !asking) {
        let a = 'locked-out';
        try { a = await reach({ ...s }); } catch { /* not known: stays locked */ }
        if (a === 'absent') {
          s = { enabled: false, minutes: s.minutes };
          save({ ...s });
          locked = false;
          awaySince = null;
          return { ok: true, switchedOff: true };
        }
        if (a !== 'available') return { error: 'locked-out' };
      }
      const r = await ask(verify);
      if (r !== 'ok') {
        if (signIn && NO_HELLO.has(r)) {
          noHelloAt = now();
          return { error: r, signIn: true };
        }
        return { error: r };
      }
      opened();
      return { ok: true };
    },
    // the computer was locked (powerMonitor 'lock-screen')
    screenLocked(at = now()) { screenLockedAt = at; },
    // the user signed in to Windows again (powerMonitor 'unlock-screen'): StarkLLM opens when Windows Hello could not be
    // asked before the computer was locked; true when it opened now
    signedInAgain() {
      if (!locked || noHelloAt === null || screenLockedAt === null || screenLockedAt < noHelloAt) return false;
      opened();
      return true;
    },
    // turning the lock on or off needs a yes of Windows Hello; while locked nothing changes from the page
    async setEnabled(on, { available, verify, touchId = false }) {
      if (locked) return { error: 'locked' };
      const want = Boolean(on);
      if (want === s.enabled) return { ok: true, settings: { ...s } };
      if (want) {
        const a = await available();
        if (a !== 'available') return { error: a === 'failed' ? 'not-set-up' : a };
      }
      const r = await ask(verify);
      if (r !== 'ok') return { error: r };
      s = want ? { ...s, enabled: true, ...(touchId ? { touchIdAtEnable: true } : {}) } : { enabled: false, minutes: s.minutes };
      save({ ...s });
      return { ok: true, settings: { ...s } };
    },
    setMinutes(minutes) {
      if (locked) return { error: 'locked' };
      if (!MINUTES.includes(Number(minutes))) return { error: 'bad-minutes' };
      s = { ...s, minutes: Number(minutes) };
      save({ ...s });
      return { ok: true, settings: { ...s } };
    },
  };
}

module.exports = { MINUTES, DEFAULT_MINUTES, NO_HELLO, normalSettings, helloResult, helloScript, createLockState };
