// Names the app itself gives. They are stored in English ("New Chat", "Workspace 3"), because one PC can be used in
// several languages (accounts, phones), and shown in the language of the user. A name the user wrote is never changed:
// only a name that is, letter for letter, one the app gives is translated.
// No import of the i18n module here: the page passes t, so node can test this file.

const WORKSPACE = /^Workspace (\d{1,4})$/;

/** Whether a chat has no title of its own yet. */
export const isGivenTitle = (title) => !title || title === 'New Chat' || title === 'Untitled Chat';

export function shownChatTitle(title, t) {
  if (title === 'New Chat') return t('New Chat');
  return isGivenTitle(title) ? t('Untitled Chat') : title;
}

export function shownWorkspaceName(name, t) {
  const given = WORKSPACE.exec(name || '');
  return given ? `${t('Workspace')} ${given[1]}` : name;
}

/** Workspaces of the engine with the names the user sees. */
export const withShownNames = (workspaces, t) => (Array.isArray(workspaces) ? workspaces : [])
  .map((w) => ({ ...w, name: shownWorkspaceName(w.name, t) }));

const plain = (s) => String(s || '').normalize('NFKC').toLocaleLowerCase();
const has = (text, q) => plain(text).includes(plain(q).trim());

/** The English names to look for as well when the user searches for a name as it is shown ("Neuer Chat"). */
export function storedNames(query, t) {
  const q = String(query || '').trim();
  if (!q) return [];
  const found = ['New Chat'].filter((name) => t(name) !== name && has(t(name), q));
  const word = t('Workspace');
  if (word !== 'Workspace') {
    const number = plain(q).startsWith(`${plain(word)} `) ? q.slice(word.length).trim() : '';
    if (/^\d{1,4}$/.test(number)) found.push(`Workspace ${number}`);
    else if (has(word, q)) found.push('Workspace');
  }
  return found;
}

const merged = (lists) => [...new Map(lists.flat().map((x) => [x.id, x])).values()];

/** A search for chats: ask(query) gives a list, or null when the engine did not answer. */
export async function searchChats(query, t, ask) {
  const first = await ask(query);
  if (!first || !storedNames(query, t).includes('New Chat')) return first;
  const more = (await ask('New Chat')) || [];
  return merged([first, more.filter((c) => c.title === 'New Chat')]);
}

/** The search over everything: ask(query) gives { workspaces, chats, documents }; the names come back as shown. */
export async function searchEverything(query, t, ask) {
  const first = await ask(query);
  const more = await Promise.all(storedNames(query, t).map(ask));
  const q = String(query).trim();
  const workspaces = merged([first.workspaces || [], ...more.map((r) => r.workspaces || [])
    .map((list) => list.filter((w) => shownWorkspaceName(w.name, t) !== w.name && has(shownWorkspaceName(w.name, t), q)))]);
  const chats = merged([first.chats || [], ...more.map((r) => r.chats || [])
    .map((list) => list.filter((c) => c.title === 'New Chat' && has(t('New Chat'), q)))]);
  const place = (item) => ({ ...item, workspace_name: shownWorkspaceName(item.workspace_name, t) });
  return {
    ...first,
    workspaces: withShownNames(workspaces, t),
    chats: chats.map((c) => place({ ...c, title: shownChatTitle(c.title, t) })),
    documents: (first.documents || []).map(place),
  };
}

/** The name of a file the app saves: "StarkLLM Fristen 2026-12-20.ics". Windows does not allow some signs. */
export function savedFileName(what, ext, day = '') {
  const base = `StarkLLM ${what}${day ? ` ${day}` : ''}`.replace(/[<>:"/\\|?*\u0000-\u001f]/g, '').replace(/\s+/g, ' ').trim();
  return `${base}.${ext}`;
}

/** The title of an exported chat: one without a title of its own is named after its first question. */
export function exportedTitle(title, messages, t) {
  if (!isGivenTitle(title)) return title;
  const question = (messages.find((m) => m.role === 'user')?.content || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  return question || (title ? shownChatTitle(title, t) : 'StarkLLM');
}
