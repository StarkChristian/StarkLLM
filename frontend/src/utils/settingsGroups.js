// Design study (owner, 7 Dec): the settings list had about 19 pages, each with an icon. Three calmer ways to show them
// are built behind a temporary switch so the owner can choose; nothing of this is the default yet.
// localStorage starkllm_settings_design: 'A' grouped list, 'B' overview cards, 'C' tabs on top; anything else: today's list.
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
  { id: 'ai', items: ['instructions', 'workspace-prompt', 'model'] },
  { id: 'documents', items: ['rag', 'kb', 'ocr', 'watch', 'mail', 'letters'] },
  { id: 'safety', items: ['privacy', 'protection', 'system'] },
  { id: 'connections', items: ['connections', 'phone', 'mcp', 'dev-api'] },
  { id: 'about', items: ['about'] },
];

export const SETTINGS_DESIGNS = ['A', 'B', 'C'];
const DESIGN_KEY = 'starkllm_settings_design';

/** The design chosen with the temporary switch, or '' for today's list. */
export function settingsDesign() {
  try {
    const v = localStorage.getItem(DESIGN_KEY);
    return SETTINGS_DESIGNS.includes(v) ? v : '';
  } catch (_) { return ''; }
}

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

/** Pages whose name (or group name) contains the words searched for, in the order of the list. */
export function searchSections(groups, groupLabel, query) {
  const q = (query || '').trim().toLocaleLowerCase();
  if (!q) return null;
  const words = q.split(/\s+/);
  const hits = [];
  for (const g of groups) {
    for (const s of g.sections) {
      const hay = `${s.label} ${groupLabel(g.id)}`.toLocaleLowerCase();
      if (words.every((w) => hay.includes(w))) hits.push({ group: g.id, section: s });
    }
  }
  return hits;
}
