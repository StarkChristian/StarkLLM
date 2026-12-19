// Draft A "Familiar": a classic window with tabs on top
const onStart = VIEW === 'start';
const tab = (inner, title, on) => `<div class="tab ${on ? 'on' : ''}">${inner}<span class="tt">${t(title)}</span>${btn('x', 'Close tab', '', 13)}</div>`;
const tabs = () => `<div class="tabs">${tab(icon('post'), 'Postkasten Mail')}${tab(icon('rezept'), 'Lentil soup with lemon')}${tab(task ? mark(15) : icon('bahn'), 'Aachen to Cologne', !onStart)}${onStart ? tab(lucy(17), 'Start page', true) : ''}${btn('plus', 'New tab')}${caption()}</div>`;
const bar = () => `<div class="bar">${btn('back', 'Back', onStart ? 'off' : '')}${btn('fwd', 'Forward', 'off')}${btn('reload', 'Reload', onStart ? 'off' : '')}<span class="wide">${btn('home', 'Start page')}</span>
  <div class="omni">${onStart ? `${ic('search', 16)}<span class="ph">${t('Search or enter a web address')}</span>` : `${ic('lock', 16)}${address(...BAHN)}${btn('star', 'Add to favourites', 'fav', 16)}`}</div>
  ${btn('clock', 'History', VIEW === 'panel' ? 'lit' : '')}${btn('down', 'Downloads')}<span class="wide">${btn('ext', 'Open in your browser', onStart ? 'off' : '')}</span>${btn('dots', 'Menu')}</div>`;
const start = () => `<div class="start"><div class="peek">${lucy(148)}</div><div class="big-search">${ic('search', 22)}<span class="ph">${t('Search or enter a web address')}</span></div><p class="hint">${t('Enter searches with DuckDuckGo. Nothing is sent while you type.')}</p>
  <div class="sec"><h2>${t('Favourites')}</h2><div class="tiles">${['post', 'bahn', 'wetter', 'lesen', 'rezept', 'garten', 'karte'].map((s) => `<a class="tile">${icon(s, 52)}${t(SITES[s].name)}</a>`).join('')}<a class="tile"><span class="add">${ic('plus', 22)}</span>${t('Edit')}</a></div></div>
  <div class="sec"><h2>${t('Often used')}</h2><div class="often">${['velo', 'kino', 'chor', 'wetter', 'lesen', 'post'].map((s) => `<a>${icon(s, 34)}<span><b>${t(SITES[s].name)}</b>${hostLine(s)}</span></a>`).join('')}</div></div>${kept(LOCAL)}</div>`;
const history = () => `<aside class="side"><header><h2>${t('History')}</h2>${btn('x', 'Close')}</header><div class="searchline">${ic('search', 16)}${t('Search the history')}</div><div class="scroll">${historyRows()}</div><footer><span class="kept">${t(KEPT)}</span><a class="danger">${t('Clear history')}</a></footer></aside>`;
show(VIEW === 'app'
  ? app({ nav: `<a class="new" title="${t('opens its own window')}">${ic('globe')}${t('Browser')}<i class="need">${t('Needs you')}</i><span class="out">${ic('ext', 15)}</span></a>` })
  : `${tabs()}${bar()}${strip()}<div class="mid">${onStart ? start() : pageBox()}${VIEW === 'panel' ? history() : ''}</div>`, 'a');
