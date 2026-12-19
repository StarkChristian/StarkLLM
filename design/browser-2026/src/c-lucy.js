// Draft C "With Lucy": the address is the open tab, Lucy has a line of her own at the bottom
const onStart = VIEW === 'start';
const panel = VIEW === 'panel';
const chip = (s, title) => `<a class="chip">${icon(s)}<span>${t(title)}</span></a>`;
const field = () => {
  if (onStart) return `${ic('search', 17)}<span class="ph">${t('Search or enter a web address')}</span>`;
  if (panel) return `${ic('stack', 17)}<span class="ph">${t('Library')}</span>`;
  return `${ic('lock', 16)}${address(...BAHN)}${btn('star', 'Add to favourites', 'fav', 17)}`;
};
const line = () => `<div class="line">${btn('back', 'Back', onStart ? 'off' : '')}<span class="wide">${btn('fwd', 'Forward', 'off')}</span>${btn('reload', 'Reload', onStart ? 'off' : '')}${chip('post', 'Postkasten Mail')}${chip('rezept', 'Lentil soup with lemon')}
  <div class="omni">${field()}${btn('x', 'Close tab', '', 15)}</div>${chip('wetter', 'Nordlicht Weather')}
  ${btn('plus', 'New tab')}<span class="count" title="${t('Tabs')}">${n(4)}</span>${btn('stack', 'Library', panel ? 'lit' : '')}${btn('dots', 'Menu')}${caption()}</div>`;
const rest = () => `<div class="rest">${lucy(34)}<span class="ph">${t('Give Lucy a task, for example: find a train to Cologne')}</span><em>${t('opens in the chat')}</em><i>${ic('send', 18)}</i></div>`;
const dock = () => `<div class="dock">${task ? strip(`<span class="dots">${'<i></i>'.repeat(6)}</span>`) : rest()}</div>`;
const start = () => `<div class="start"><div class="hero">${lucy(176)}<div><h1>${t('Hello! Search yourself, or tell me what to do on the web.')}</h1><div class="modes"><a class="on">${t('Search myself')}</a><a>${t('Let Lucy do it')}</a></div><div class="big-search">${ic('search', 22)}<span class="ph">${t('Search or enter a web address')}</span></div><p class="hint">${t('Enter searches with DuckDuckGo. Nothing is sent while you type.')}</p></div></div>
  <div class="shelf"><h2>${t('Favourites')}</h2><div class="round">${['post', 'bahn', 'wetter', 'lesen', 'rezept', 'garten', 'karte', 'kino'].map((s) => `<a>${icon(s, 46)}${t(SITES[s].name)}</a>`).join('')}</div></div>
  <div class="pair"><section><h2>${t('Often used')}</h2><div class="pills">${['velo', 'chor', 'wetter', 'post', 'lesen'].map((s) => `<a>${icon(s, 22)}${t(SITES[s].name)}</a>`).join('')}</div></section><section class="done"><h2>${t('Last done by Lucy')}</h2>${["Saturday's weather in Aachen", 'Library hours on Monday'].map((x) => `<a>${ic('check', 17)}${t(x)}</a>`).join('')}</section></div>${kept(LOCAL)}</div>`;
const library = () => `<div class="lib"><nav><h2>${t('Library')}</h2><a>${ic('star')}${t('Favourites')}</a><a class="on">${ic('clock')}${t('History')}</a><a>${ic('down')}${t('Downloads')}</a></nav><div class="list"><div class="searchline">${ic('search', 16)}${t('Search the history')}</div><div class="scroll">${historyRows(true)}</div>${kept(KEPT)}</div></div>`;
const middle = () => { if (onStart) return start(); return panel ? library() : pageBox(); };
show(VIEW === 'app'
  ? app({ low: `<div class="lc">${lucy(44)}<b>${t("Lucy's browser")}</b><small>${t('Lucy has a question for you')}</small><button>${ic('ext', 16)}${t('Open')}</button></div>` })
  : `${line()}<div class="mid">${middle()}</div>${onStart ? '' : dock()}`, 'c');
