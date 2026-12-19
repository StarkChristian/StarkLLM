// Draft A, "Calm": one list in place of the side bar, a start page with what is used most, pages with plain rows.
const NAV = [['start', 'Overview', 'layout-grid'], ['look', 'Look and language', 'palette'], ['answers', 'Answers and AI model', 'brain-circuit'], ['documents', 'Documents and letters', 'file-text'],
  ['privacy', 'Privacy and permissions', 'shield-check'], ['safety', 'Protection and backup', 'lock'], ['apps', 'Apps and tools', 'plug'], ['phone', 'Phone', 'smartphone'], null, ['account', 'Account', 'user'], ['about', 'Updates and about', 'info']];
const SUB = {
  start: 'The things people change most. Everything else is in the list.',
  look: 'How StarkLLM looks and which language it speaks',
  answers: 'Which AI answers, and how',
  documents: 'What StarkLLM reads and where letters come from',
  privacy: 'What may leave this PC, what StarkLLM may do, and what it did',
};
const view = Q.get('view') || 'start';
const at = view === 'experts' ? 'answers' : view;
const query = view === 'search' ? 'backup' : '';
const tile = (icon, title, text, vars) => `<button class="tile"><span>${ic(icon)}${T(title)}</span><small>${T(text, vars)}</small></button>`;
PAGES.start = () => `<section class="sec"><h2>${T('At a glance')}</h2><div class="three">`
  + tile('globe', 'Privacy mode: Connected', 'The internet features you turned on may work.')
  + tile('lock', 'Protection is on', 'New documents and messages are stored locked.')
  + tile('folder-check', 'Automatic backup is on', 'Last backup: {time}, tested.', { time: lang === 'fa' ? FA['@date'] : '18 December 2026' }) + '</div></section>'
  + sec('Used most', R.model() + R.you() + R.language('languages') + R.theme() + R.font('type') + R.scans('scan-text'));
const find = `<div class="find ${query ? 'used' : ''}" role="searchbox">${ic('search', 17)}<span>${query || T('Search settings')}</span>${query ? ic('x', 16) : ''}</div>`;
const current = NAV.find((n) => n && n[0] === at);
const title = query ? T('Results for \u201c{query}\u201d', { query }) : T(at === 'start' ? 'Settings' : current[1]);
const sub = query ? T('{count} settings on {pages} pages', { count: 7, pages: 3 }) : T(SUB[at]);
document.body.insertAdjacentHTML('afterbegin', `
<nav class="side" aria-label="${T('Settings')}">
  <button class="home">${ic('arrow-left', 18, 'flip')}${logo(30)}<span>${T('Back to StarkLLM')}</span></button>
  ${find}
  ${NAV.map((n) => (n ? `<button class="nav" ${n[0] === at ? 'aria-current="page"' : ''}>${ic(n[2], 19)}<span>${T(n[1])}</span></button>` : '<hr>')).join('')}
</nav>
<main class="main">
  <div class="bar"><button class="back2" title="${T('Back to StarkLLM')}">${ic('arrow-left', 20, 'flip')}</button><button class="ask" title="${T('Help centre')}">?</button>${modes(innerWidth < 760)}</div>
  <div class="pick">${find}<button class="sel">${query ? ic('search', 18) + T('Search settings') : ic(current[2], 18) + T(current[1])}${ic('chevron-down', 18)}</button></div>
  <div class="page"><h1>${title}</h1><p>${sub}</p>${at === 'answers' ? PAGES.answers(view === 'experts') : PAGES[at]()}</div>
</main>`);
if (Q.get('audit')) audit();
