// Settings > Phone: an answer of the desktop app (desktop/phonelink.js status(), setEnabled()) is the phone link's
// status when it says whether the link is on. Such a status may carry `error`, the phone link's own problem
// ('certificate', 'port-busy', 'failed', 'offline', 'public-network'), which the page shows; it is still the status.
// An answer without `enabled` is a call that failed (desktop/main.js allowed(): 'not-allowed', 'failed', …).
export function isPhoneStatus(s) {
  return Boolean(s) && typeof s === 'object' && typeof s.enabled === 'boolean';
}

// The note about a Public network gets a button that opens the Windows network settings (desktop/network-settings.js),
// when the desktop app offers it.
export function offersNetworkSettings(s, api) {
  return isPhoneStatus(s) && s.error === 'public-network' && Boolean(api) && typeof api.openNetworkSettings === 'function';
}
