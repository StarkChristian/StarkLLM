// Opening and reading web pages from the chat (docs/open-website-from-chat.md): the messages with the buttons, and what
// the buttons do. The recogniser is utils/openSite.js, the buttons are components/SiteOffer.jsx. Nothing is opened, read
// or sent before the click on a button.
import { useEffect, useRef, useState } from 'react';
import { openAddress, searchAddress, siteWish } from '../utils/openSite';
import { webTaskBridge } from '../utils/webTask';
import { t } from '../i18n';

const PAGE_CHARS = 60000; // services/web_page.py, MAX_TEXT

const code = (site) => `\`${site}\``; // as code: no link, also where StarkLLM does not offer to open the address

// The message under the question, for the engine's verdict ("ok", "offline", "confidential", "suspicious")
export function offerText(wish, verdict) {
  const site = code(wish.host);
  switch (verdict.code) {
    case 'offline': return t('StarkLLM is in Offline mode and opens no web page. Switch to Connected, then ask again.');
    case 'confidential': return t('StarkLLM is in Confidential mode and opens no web page. Switch to Connected, then ask again.');
    case 'suspicious': return verdict.file
      ? t('{site} is named in a letter that looks like a scam: {file}. StarkLLM does not offer to open it. If you want to check the letter, use a phone number or website of the sender that you already know.', { site, file: verdict.file })
      : t('{site} comes from a message that looks like a scam. StarkLLM does not offer to open it.', { site });
    default: return wish.kind === 'read'
      ? t('StarkLLM can read {site} and answer from it. Nothing is opened before you click.', { site })
      : t('StarkLLM can open {site} for you. Nothing is opened before you click.', { site });
  }
}

export function pageProblemText(problem, host) {
  switch (problem) {
    case 'offline': case 'confidential': case 'suspicious': return offerText({ host }, { code: problem }).replaceAll('`', '');
    case 'unreachable': return t('{site} did not answer. Try again later, or open the page yourself.', { site: host });
    case 'no_text': return t('StarkLLM found no text to read on {site}. You can open the page yourself.', { site: host });
    case 'busy': return t('A web task is already running. Wait for it or stop it.');
    case 'no-page': case 'no-window': return t('The browser window shows no page that StarkLLM can read.');
    default: return t('The page could not be opened.');
  }
}

export function useSiteOffers({ offline, privacyLevel, workspaceId, chatId, getHeaders, setMessages, send }) {
  const post = (path, body) => fetch(`/api/v1/web-pages/${path}`, {
    method: 'POST', headers: getHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ workspace_id: workspaceId, chat_id: chatId || null, ...body }),
  });

  // Is the message a wish for a web page? Then the chat shows the offer (or why not) and true comes back.
  const offer = async (text) => {
    const wish = siteWish(text);
    if (!wish) return false;
    const id = `site-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    setMessages((prev) => [...prev.filter((m) => !m.greeting), { role: 'user', content: text, siteTurn: id, timestamp: new Date() }]);
    let verdict = null;
    if (offline) verdict = { code: privacyLevel === 'confidential' ? 'confidential' : 'offline' };
    else {
      try { const r = await post('check', { url: wish.url, message: text }); if (r.ok) verdict = await r.json(); } catch { verdict = null; }
    }
    if (!verdict || !['ok', 'offline', 'confidential', 'suspicious'].includes(verdict.code)) {
      // not checked, so not offered: an ordinary question
      setMessages((prev) => prev.filter((m) => m.siteTurn !== id));
      return false;
    }
    setMessages((prev) => [...prev, { role: 'assistant', content: offerText(wish, verdict), siteTurn: id, timestamp: new Date(),
      ...(verdict.code === 'ok' ? { siteOffer: { ...wish, id, question: text } } : {}) }]);
    return true;
  };

  // Offline and Confidential win over every button, also over one that was shown before the switch was changed
  const refused = offline ? { error: privacyLevel === 'confidential' ? 'confidential' : 'offline' } : null;
  const actions = {
    open: (url) => (refused ? Promise.resolve(refused) : openAddress(url, webTaskBridge())),
    searchUrl: searchAddress,
    // "Read ... and answer": the engine reads the page, then the question goes to the model with its text
    read: async (o) => {
      if (refused) return refused;
      let r = null;
      try { r = await post('read', { url: o.url, message: o.question }); } catch { return { error: 'failed' }; }
      const body = await r.json().catch(() => null);
      if (!r.ok) return { error: (body && body.detail && body.detail.code) || 'failed' };
      setMessages((prev) => prev.filter((m) => m.siteTurn !== o.id));
      send(o.question, { page: body });
      return { ok: true };
    },
    // "Use this page for the answer": the text of the page that StarkLLM's own browser window shows now
    usePage: async (question) => {
      if (refused) return refused; // the engine would leave the page out of the answer without a word
      const bridge = webTaskBridge();
      const page = bridge && bridge.pageText ? await bridge.pageText() : { error: 'no-window' };
      if (!page || page.error) return { error: (page && page.error) || 'failed' };
      if (String(page.text || '').trim().length < 30) return { error: 'no-page' };
      send(question, { page: { url: String(page.url).slice(0, 2000), title: String(page.title || '').slice(0, 300), text: page.text.slice(0, PAGE_CHARS) } });
      return { ok: true };
    },
  };
  // the same object for every render, so the messages of the chat are not drawn again for it
  const latest = useRef(actions);
  useEffect(() => { latest.current = actions; });
  const [steady] = useState(() => Object.fromEntries(Object.keys(actions).map((name) => [name, (...args) => latest.current[name](...args)])));
  return { offer, actions: steady };
}
