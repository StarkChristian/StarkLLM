// Draft B "Side": the tabs stand in a column at the side
const onStart = VIEW === 'start';
const vt = (inner, title, on) => `<div class="vt ${on ? 'on' : ''}" title="${t(title)}">${inner}<span>${t(title)}</span>${btn('x', 'Close tab', '', 14)}</div>`;
const stepList = () => `<ol>${STEPS.slice(2).map((s, k) => `<li class="${k === 3 ? 'now' : ''}"><i>${k === 3 ? '' : ic('check', 15)}</i>${t(s)}</li>`).join('')}</ol>`;
const job = () => (!task ? '' : `<section class="job ${asking ? 'user' : ''}" role="status"><header><span class="who">${lucy(26)}</span><span class="l">${t(asking ? 'Your turn' : 'Lucy is working')}</span>${asking ? '' : `<time>${n('1:42')}</time>`}</header>
  ${asking ? `<p>${t(QUESTION)}</p>` : stepList()}<div class="bt">${taskButtons()}</div></section>`);
const tool = (name, label) => `<a title="${t(label)}">${ic(name)}${t(label)}</a>`;
const rail = () => `<aside class="rail"><header>${lucy(30)}<span>Lucy</span>${btn('side', 'Hide the side')}</header><h3>${t('Favourites')}</h3><div class="favs">${['post', 'bahn', 'wetter', 'lesen', 'rezept', 'garten', 'karte', 'kino'].map((s) => `<a title="${t(SITES[s].name)}">${icon(s, 26)}</a>`).join('')}</div>
  <h3>${t('Open tabs')}<span>${n(onStart ? 4 : 3)}</span></h3>${vt(icon('post', 20), 'Postkasten Mail')}${vt(icon('rezept', 20), 'Lentil soup with lemon')}${vt(task ? mark(15) : icon('bahn', 20), 'Aachen to Cologne', !onStart)}${onStart ? vt(lucy(21), 'Start page', true) : ''}<div class="vt new">${ic('plus', 19)}<span>${t('New tab')}</span></div><div class="grow"></div>${job()}
  <div class="tools">${tool('star', 'Favourites')}${tool('clock', 'History')}${tool('down', 'Downloads')}</div></aside>`;
const drawer = () => `<aside class="rail drawer"><header>${btn('back', 'Back')}<span>${t('Downloads')}</span><a class="clear">${t('Clear the list')}</a>${caption()}</header><div class="scroll">${fileRows()}</div>${kept(KEPT)}</aside>`;
const bar = () => `<div class="top">${btn('back', 'Back', onStart ? 'off' : '')}${btn('fwd', 'Forward', 'off')}${btn('reload', 'Reload', onStart ? 'off' : '')}<div class="omni">${onStart ? `${ic('search', 16)}<span class="ph">${t('Search or enter a web address')}</span>` : `${ic('lock', 16)}${address(...BAHN)}${btn('star', 'Add to favourites', 'fav', 17)}`}</div><span class="wide">${btn('ext', 'Open in your browser', onStart ? 'off' : '')}</span>${btn('dots', 'Menu')}${caption()}</div>`;
const card = (s) => `<a>${icon(s, 40)}<span><b>${t(SITES[s].name)}</b>${hostLine(s)}</span></a>`;
const recent = ([s, title]) => `<a>${icon(s, 28)}<span><b>${t(title)}</b><small>${hostLine(s)}</small></span></a>`;
const start = () => `<div class="start"><h1>${t('Good morning')}</h1><p class="lead">${t('What are you looking for today?')}</p><div class="big-search">${ic('search', 22)}<span class="ph">${t('Search or enter a web address')}</span></div><p class="hint">${t('Enter searches with DuckDuckGo. Nothing is sent while you type.')}</p>
  <div class="cols"><section><h2>${t('Often used')}</h2><div class="cards">${['velo', 'wetter', 'lesen', 'post', 'kino', 'chor'].map(card).join('')}</div></section>
  <section class="lst"><h2>${t('Pick up where you left off')}</h2>${[['bahn', 'Aachen to Cologne'], ['rezept', 'Lentil soup with lemon'], ['garten', 'When to plant tulips'], ['velo', 'New brake pads: how to']].map(recent).join('')}</section></div>${kept(LOCAL)}</div>`;
show(VIEW === 'app'
  ? app({ top: `<a class="openb">${ic('globe', 20)}<span>${t('Open the browser')}</span><i title="${t('Needs you')}"></i></a>` })
  : `${VIEW === 'panel' ? drawer() : rail()}<div class="main">${bar()}<div class="sheet">${strip()}${onStart ? start() : pageBox()}</div></div>`, 'b');
