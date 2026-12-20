// Names the app itself gives. One PC can be used in several languages (accounts, phones), so they are shown in the
// language of the user, whatever the language they were stored in: "New Chat" and "Workspace 3" are stored in English,
// the first workspace ("My documents") in the language the app had then. A name the user wrote is never changed: only a
// name that is, letter for letter, one the app gives is translated. The phones have the same tables (GivenNames.kt,
// GivenNames.swift; tests/givenNames.test.mjs compares them).
// No import of the i18n module here: the page passes t, so node can test this file.

// Forms that were stored once stay here, also when a translation changes later
export const MY_DOCUMENTS = new Set([
  'My documents', 'Meine Dokumente', 'Mes documents', 'Mis documentos', 'I miei documenti', 'Belgelerim',
  '\u0645\u0633\u062a\u0646\u062f\u0627\u062a\u064a', '\u0627\u0633\u0646\u0627\u062f \u0645\u0646',
  '\u6211\u7684\u6587\u6863', '\u30de\u30a4\u30c9\u30ad\u30e5\u30e1\u30f3\u30c8',
]);
export const NEW_CHAT = new Set([
  'New Chat', 'Neuer Chat', 'Nouvelle conversation', 'Nueva conversaci\u00f3n', 'Nuova chat', 'Yeni Sohbet',
  '\u0645\u062d\u0627\u062f\u062b\u0629 \u062c\u062f\u064a\u062f\u0629',
  '\u06af\u0641\u062a\u06af\u0648\u06cc \u062c\u062f\u06cc\u062f', '\u65b0\u5bf9\u8bdd',
  '\u65b0\u3057\u3044\u30c1\u30e3\u30c3\u30c8',
]);
const WORKSPACE = /^Workspace (\d{1,4})$/;
const ONLY_A_NUMBER = '{n}'; // t() writes a number in the digits of the language, as every count of the app

/** Whether a chat has no title of its own yet. */
export const isGivenTitle = (title) => !title || NEW_CHAT.has(title) || title === 'Untitled Chat';

export function shownChatTitle(title, t) {
  if (NEW_CHAT.has(title)) return t('New Chat');
  if (title === 'Image') return t('Photo'); // a chat that begins with a picture without words (backend, chat.py)
  return isGivenTitle(title) ? t('Untitled Chat') : title;
}

export function shownWorkspaceName(name, t) {
  if (MY_DOCUMENTS.has(name)) return t('My documents');
  const given = WORKSPACE.exec(name || '');
  return given ? `${t('Workspace')} ${t(ONLY_A_NUMBER, { n: Number(given[1]) })}` : name;
}

/** Workspaces of the engine with the names the user sees. */
export const withShownNames = (workspaces, t) => (Array.isArray(workspaces) ? workspaces : [])
  .map((w) => ({ ...w, name: shownWorkspaceName(w.name, t) }));

// for a comparison: Persian and Arabic digits as Latin ones, the user may type either
const plain = (s) => String(s || '').normalize('NFKC').toLocaleLowerCase()
  .replace(/[\u0660-\u0669\u06F0-\u06F9]/g, (d) => String(d.charCodeAt(0) & 15));
const has = (text, q) => plain(text).includes(plain(q).trim());

/** The English names to look for as well when the user searches for a name as it is shown ("Neuer Chat"). */
export function storedNames(query, t) {
  const q = String(query || '').trim();
  if (!q) return [];
  const found = ['New Chat'].filter((name) => t(name) !== name && has(t(name), q));
  const word = t('Workspace');
  if (word !== 'Workspace') {
    const number = plain(q).startsWith(`${plain(word)} `) ? plain(q).slice(plain(word).length).trim() : '';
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

/**
 * The search over everything: ask(query) gives { workspaces, chats, documents }; the names come back as shown.
 * spaces: the workspaces the page has already, with the names as shown ("My documents" may be stored in any language).
 */
export async function searchEverything(query, t, ask, spaces = []) {
  const first = await ask(query);
  const more = await Promise.all(storedNames(query, t).map(ask));
  const q = String(query).trim();
  const workspaces = merged([first.workspaces || [], ...more.map((r) => r.workspaces || [])
    .map((list) => list.filter((w) => shownWorkspaceName(w.name, t) !== w.name && has(shownWorkspaceName(w.name, t), q))),
    spaces.filter((w) => q && has(w.name, q)).map((w) => ({ id: w.id, name: w.name, type: 'workspace' }))]);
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
