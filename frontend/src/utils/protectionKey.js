// Settings > Protection: what to do with an answer of the desktop app that is an error (no texts here, so that it can be
// tested with node --test). "recovery-exists": the key file of this PC is gone and its recovery envelope is there
// (desktop/data-key.js create()); the page asks for the recovery key instead of making a new key.
export const needsRecoveryKey = (r) => Boolean(r && r.error === 'recovery-exists');

// the recovery key field: while the engine is locked, and after a new key was refused
export const showsUnlock = ({ locked, needRecovery }) => Boolean(locked || needRecovery);
