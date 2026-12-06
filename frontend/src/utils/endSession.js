// Signing out: first the desktop app (it asks the engine whose session it was: the phones paired with the account are no
// longer paired), then the engine ends the session itself. Nothing here may hold up the sign-out on the screen.
export async function endSession(token, phoneLink, fetchImpl = fetch) {
  try { await phoneLink?.signedOut?.(token); } catch (e) { /* not the desktop app */ }
  try { await fetchImpl('/api/v1/auth/logout', { method: 'POST', headers: { Authorization: `Bearer ${token}` }, keepalive: true }); } catch (e) { /* it runs out by itself */ }
}
