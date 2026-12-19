// Draft B, "Window": Settings opens as a window over the chat, with seven tabs on top; one tab holds everything for experts.
const TABS = [['start', 'General', 'settings'], ['answers', 'AI and answers', 'brain-circuit'], ['documents', 'Documents', 'file-text'], ['privacy', 'Privacy', 'shield-check'], ['safety', 'Backup', 'lock'], ['apps', 'Apps and phone', 'plug'], ['experts', 'For experts', 'sliders-horizontal']];
const view = Q.get('view') || 'start';
PAGES.start = () => sec('', R.language('languages') + R.calendar('calendar') + R.theme() + R.font('type') + R.lucy('bot')
  + more('Keyboard Shortcuts', 'All shortcuts at a glance', '', 'keyboard') + more('Updates and about', 'StarkLLM is up to date.', '', 'info'));
PAGES.privacy = () => modeCards() + permissions();
PAGES.experts = () => sec('Answers', answerExperts()) + sec('Document search', searchExperts());
document.body.insertAdjacentHTML('afterbegin', `
<div class="behind" aria-hidden="true"><div class="s"><div class="brand">${logo(36)}StarkLLM</div>${[['Dashboard', 'layout-dashboard'], ['Inbox', 'inbox'], ['Chat', 'message-square'], ['Knowledge Base', 'database'], ['Settings', 'settings']].map(([n, i]) => `<div>${ic(i, 18)}${T(n)}</div>`).join('')}</div>
<div class="c"><p>When does my phone contract end?</p><p>Your contract runs until 31 March 2027. The notice must arrive one month before.</p><p>Write the notice, please.</p></div></div>
<div class="veil"><div class="win" role="dialog" aria-modal="true" aria-label="${T('Settings')}">
  <div class="top"><h1>${T('Settings')}</h1><div class="find" role="searchbox">${ic('search', 17)}<span>${T('Search settings')}</span></div><button class="x" title="${T('Close')}">${ic('x', 20)}</button></div>
  <div class="tabs" role="tablist">${TABS.map(([id, n, i]) => `<button class="tab" role="tab" aria-selected="${id === view}">${ic(i, 21)}${T(n)}</button>`).join('')}</div>
  <div class="body">${PAGES[view]()}</div>
</div></div>`);
if (Q.get('audit')) audit();
