// Settings > Phone, "Copy link": the same starkllm://pair link the QR code holds (desktop/phonelink.js, pairingUri).
// It works once and only until the pairing expires (PAIR_MS there, 5 minutes); the app copies it only when the user
// clicks the button and never logs it. In confidential mode the clipboard guard (privacyLevel.js) refuses the copy.

/** The whole minutes the pairing still has (rounded up; 0 once it expired). */
export function minutesLeft(expiresAt, now) {
  const ms = Number(expiresAt) - Number(now);
  return ms > 0 ? Math.ceil(ms / 60000) : 0;
}

/** Only a StarkLLM pairing link is copied, nothing else the page holds. */
export const isPairLink = (uri) => typeof uri === 'string' && uri.startsWith('starkllm://pair?');

/** Writes the link to the clipboard; true when it was copied. The link itself goes nowhere else. */
export async function copyPairLink(clipboard, uri) {
  if (!isPairLink(uri) || !clipboard || typeof clipboard.writeText !== 'function') return false;
  try {
    await clipboard.writeText(uri);
    return true;
  } catch {
    return false;
  }
}
