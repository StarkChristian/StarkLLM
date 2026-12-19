// The settings pages in groups (owner, 7 Dec: the one list of about 19 pages with an icon each was too busy).
// Settings opens on an overview of these groups as cards (SettingsNav.jsx); a card opens its group.
//
// The groups follow what a page is for, not where its code lives:
//  general      how the app looks and is used: appearance, language, keyboard, the account
//  ai           how the assistant answers: the instructions (all and this workspace) and the model
//  documents    everything that brings documents in and finds them again: search, knowledge base, scans, letters
//  safety       what may leave this PC and what keeps the data safe: privacy, the lock, backups
//  connections  StarkLLM talking to other programs and devices: connections, phone, local tools, other apps
//  about        the version and licences
export const SETTINGS_GROUPS = [
  { id: 'general', items: ['ui', 'language', 'shortcuts', 'account'] },
  { id: 'ai', items: ['instructions', 'workspace-prompt', 'model', 'chat'] },
  { id: 'documents', items: ['rag', 'kb', 'ocr', 'watch', 'mail', 'letters'] },
  { id: 'safety', items: ['privacy', 'protection', 'system'] },
  { id: 'connections', items: ['connections', 'phone', 'mcp', 'dev-api'] },
  { id: 'about', items: ['about'] },
];

/** The groups with the pages that are shown on this machine (a page left out of the list is left out of its group;
 *  a group left without pages is left out). sections: [{ id, label, icon }] */
export function groupSections(sections) {
  const byId = new Map(sections.map((s) => [s.id, s]));
  const placed = new Set(SETTINGS_GROUPS.flatMap((g) => g.items));
  const groups = SETTINGS_GROUPS.map((g) => ({ id: g.id, sections: g.items.filter((id) => byId.has(id)).map((id) => byId.get(id)) }));
  // a page added later without a group still shows: in General, so it is never lost
  const loose = sections.filter((s) => !placed.has(s.id));
  if (loose.length) groups[0].sections.push(...loose);
  return groups.filter((g) => g.sections.length > 0);
}

/** The group a page belongs to. */
export function groupOf(groups, sectionId) {
  return groups.find((g) => g.sections.some((s) => s.id === sectionId)) || groups[0];
}

/** What the search looks through: every single setting (utils/settingsRegister.js) and the pages themselves.
 *  texts: { id: [name, words, technical words] }. Each item has page (the one to open) and setting (the row to show). */
export function searchItems(groups, groupLabel, settings, texts) {
  const items = [];
  for (const g of groups) {
    for (const s of g.sections) {
      const own = settings.filter((x) => x.old === s.id);
      const names = own.map((x) => texts[x.id][0]);
      if (!names.includes(s.label)) items.push({ id: `page-${s.id}`, page: s.id, label: s.label, place: groupLabel(g.id), words: '' });
      for (const x of own) {
        const [label, words, technical = ''] = texts[x.id];
        items.push({ id: x.id, page: s.id, setting: x.id, label, place: s.label === label ? groupLabel(g.id) : s.label, words: `${words} ${technical} ${groupLabel(g.id)}`, expert: Boolean(x.expert) });
      }
    }
  }
  return items;
}
