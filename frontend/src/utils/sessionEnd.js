// The engine refused the session of this page (401), in the middle of the work: the desktop app has a new one
// (utils/renewSession.js), or the sign-in page is shown. A question that was on its way goes back into the message box of
// the same account, and the page says what happened. In the memory of this page only; gone after signing out by hand or
// when another account signs in. No imports: the tests run this file in Node.

// The name in a session, only to compare two of them ('' when it cannot be read); the engine decides what one may do.
export function accountOf(session) {
  try {
    const body = atob(String(session).split('.')[1].replace(/-/g, '+').replace(/_/g, '/'));
    return JSON.parse(new TextDecoder().decode(Uint8Array.from(body, (c) => c.charCodeAt(0)))).sub || '';
  } catch { return ''; }
}

//   stored(): the session in use, or null; renew(session): a new one for it, or null; signIn(session); signOut()
//   waiting(): the questions without an answer yet; typed(): the question in the open message box, or null
//   tell({ question } or { upload }): says what was not sent; drafts: utils/drafts.js; preview(file): a url of it
// A question is { text, file, workspaceId, chatId }.
export function createSessionEnd({ stored, renew, signIn, signOut, waiting = () => [], typed = () => null, tell, drafts, boxOf, preview = (file) => URL.createObjectURL(file) }) {
  let held = null;       // { refused, account, questions } until a chat is open in a session that works
  let open = null;       // { session, workspaceId, chatId, chatIds } the chat that was opened last
  let shown = null;      // the session whose end brought the sign-in page
  const taken = new WeakSet();

  const giveBack = () => {
    if (!held || !open || open.session === held.refused) return;
    const { account, questions } = held;
    held = null;
    if (accountOf(open.session) !== account) return;
    for (const q of questions.reverse()) {
      // a restored backup may not have its chat: then the open one
      const box = boxOf(open.workspaceId, open.chatIds.includes(q.chatId) ? q.chatId : open.chatId);
      if (q.text) drafts.setText(box, (now) => [q.text, now].filter(Boolean).join('\n'));
      if (q.file && !drafts.get(box).image) drafts.setImage(box, { file: q.file, url: preview(q.file) });
    }
  };
  const hold = (session, questions) => {
    const fresh = questions.filter((q) => q && (q.text || q.file) && !taken.has(q));
    if (!fresh.length || !accountOf(session)) return false;
    fresh.forEach((q) => taken.add(q));
    held = { refused: session, account: accountOf(session), questions: [...(held ? held.questions : []), ...fresh] };
    giveBack();
    return true;
  };

  return {
    // lost: what was refused with it, { question } or { upload: name of the file }
    async ended(session, lost = {}) {
      const next = stored() === session ? await renew(session) : null;
      const now = stored();
      if (now && now !== session) {
        signIn(now);                                                 // signed in again meanwhile
        if (accountOf(now) !== accountOf(session)) return;           // somebody else: nothing is shown to them
      } else if (!now) {
        if (shown !== session) return;                               // signed out by hand
      } else if (next) {
        signIn(next);
      } else {
        const asked = waiting();
        const written = typed();
        signOut();
        shown = session;
        if (hold(session, asked)) tell({ question: true });
        hold(session, [written]);
      }
      if (lost.question && hold(session, [lost.question])) tell({ question: true });
      if (lost.upload) tell({ upload: lost.upload });
    },
    // a chat was read with this session and is on the screen
    opened(place) { open = place; giveBack(); },
    // signed out by hand
    forget() { held = null; open = null; shown = null; },
  };
}
