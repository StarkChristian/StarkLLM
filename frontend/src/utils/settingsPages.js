// The pages of Settings (issue #704, draft A): while Settings is open, this list takes the place of the side bar.
// A page shows its settings as rows; a big topic (a panel: the e-mail accounts, protection, shortcuts ...) opens one
// step below its page. The names of the panels are the old page ids, so every link and button that opened one of them
// still leads to it: placeOf.
//
// here: page ids of 2.8.2 whose settings stand on the page itself. A page without any, with one panel, shows the panel
// directly. To add a page (2.9: routines), add it here and to PAGES in Settings.jsx.
export const SETTINGS_PAGES = [
  { id: 'overview', panels: [] },
  { id: 'look', here: ['ui', 'language'], panels: ['dictation', 'voices', 'shortcuts'] },
  { id: 'answers', here: ['model', 'chat'], panels: ['instructions', 'workspace-prompt'] },
  { id: 'documents', panels: ['ocr', 'kb', 'watch', 'mail', 'letters', 'rag'] },
  { id: 'privacy', panels: ['privacy'] },
  { id: 'safety', panels: ['protection', 'system'] },
  { id: 'apps', panels: ['connections', 'mcp', 'dev-api'] },
  { id: 'phone', panels: ['phone'] },
  { id: 'account', panels: ['account'], apart: true },
  { id: 'about', panels: ['about'], apart: true },
];

/** The pages that exist on this machine, with the panels that exist (panelIds). */
export function pagesHere(panelIds) {
  return SETTINGS_PAGES
    .map((p) => ({ ...p, panels: p.panels.filter((id) => panelIds.includes(id)) }))
    .filter((p) => p.id === 'overview' || p.here || p.panels.length > 0);
}

const direct = (page) => !page.here && page.panels.length === 1;

/** Where an id leads: { page, panel }. id is a page, or a panel (also the page ids of 2.8.2). What does not exist on
 *  this machine leads to the overview, so the list and the page never disagree. */
export function placeOf(pages, id) {
  const page = pages.find((p) => p.id === id);
  if (page) return { page: page.id, panel: null };
  const onPage = pages.find((p) => p.here?.includes(id));
  if (onPage) return { page: onPage.id, panel: null };
  const owner = pages.find((p) => p.panels.includes(id));
  if (!owner) return { page: 'overview', panel: null };
  return { page: owner.id, panel: direct(owner) ? null : id };
}

/** The panel on screen: the one that is open, or the only one of its page ('' when the page shows its rows). */
export function shownPanel(pages, place) {
  if (place.panel) return place.panel;
  const page = pages.find((p) => p.id === place.page);
  return page && direct(page) ? page.panels[0] : '';
}

/** One step up (Esc, the back key): from a panel to its page, from a page to the overview; null: nothing above. */
export function up(place) {
  if (place.panel) return { page: place.page, panel: null };
  return place.page === 'overview' ? null : { page: 'overview', panel: null };
}

/** What the search looks through: every single setting (settingsRegister.js), the panels and the pages.
 *  names: { id: label } of pages and panels; texts: { id: [name, words, technical words] }. Each item has open (the id
 *  to go to), page (for the heading over the results) and, for a single setting, setting (the row to show). */
export function searchItems(pages, names, settings, texts) {
  const items = [];
  for (const p of pages) {
    const pageName = names[p.id];
    const seen = new Set();
    const add = (item) => { if (!seen.has(item.label)) { seen.add(item.label); items.push({ ...item, page: p.id }); } };
    for (const x of settings.filter((s) => s.page === p.id && (p.panels.includes(s.old) || p.here?.includes(s.old)))) {
      const [label, words, technical = ''] = texts[x.id];
      add({ id: x.id, open: x.old, setting: x.id, label, place: p.panels.includes(x.old) && !direct(p) && names[x.old] !== label ? names[x.old] : '', words: `${words} ${technical}`, expert: Boolean(x.expert) });
    }
    if (!direct(p)) for (const id of p.panels) add({ id: `panel-${id}`, open: id, label: names[id], place: '', words: '' });
    add({ id: `page-${p.id}`, open: p.id, label: pageName, place: '', words: '' });
  }
  return items;
}
