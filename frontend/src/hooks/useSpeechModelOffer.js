import { useEffect, useRef, useState } from 'react';
import { t, language } from '../i18n';
import { beforeTalk, declineOffer, poorKey } from '../utils/dictation';

// For Talk, what dictation says before its first recording (hooks/useDictation.js): the speech model in use writes one
// of the user's languages with many mistakes, and a better one can be fetched. Asked when the Talk panel opens, once
// per model and language. Fetching it is the user's choice ("Fetch it"); nothing is fetched by itself. The same
// texts as beside the message box (ModelOfferText.jsx); the same "no" (utils/dictation.js), so a user who said no
// there is not asked here again.

export default function useSpeechModelOffer({ token, toast }) {
  const [offer, setOffer] = useState(null);
  const [download, setDownload] = useState(null);   // { model, state, received_mb, size_mb } while it comes in
  const wanted = useRef(null);                       // the model the user asked for
  const auth = token ? { Authorization: `Bearer ${token}` } : {};

  const look = () => {
    fetch(`/api/v1/voice/languages?ui_language=${encodeURIComponent(language())}`, { headers: auth })
      .then((r) => (r.ok ? r.json() : null))
      .then((now) => { if (!wanted.current) setOffer(beforeTalk(now?.models)); })
      .catch(() => {});
  };

  const answer = async (accept) => {
    const shown = offer;
    setOffer(null);
    if (!shown) return;
    if (!accept) { declineOffer(poorKey(shown.before)); declineOffer(shown.model); return; }
    try {
      const r = await fetch('/api/v1/voice/model/download', {
        method: 'POST', headers: { ...auth, 'Content-Type': 'application/json' }, body: JSON.stringify({ model: shown.model }),
      });
      if (r.status === 409) { toast.info(t('StarkLLM is offline. Allow the internet for the download, then try again.')); return; }
      if (!r.ok) throw new Error(String(r.status));
      wanted.current = shown.model;
      setDownload({ model: shown.model, state: 'running', received_mb: 0, size_mb: shown.size_mb });
    } catch {
      toast.error(t('The speech model could not be fetched. Please try again later.'));
    }
  };

  // how far the download is, asked once a second until it is done or failed
  const following = Boolean(download);
  useEffect(() => {
    if (!following) return undefined;
    let over = false;
    let timer = null;
    const ask = async () => {
      try {
        const r = await fetch('/api/v1/voice/progress', { headers: auth });
        const now = r.ok ? (await r.json())?.download : null;
        if (over) return;
        if (now && now.model === wanted.current && now.state !== 'running') {
          if (now.state === 'done') toast.success(t('The speech model is here. Talk uses it from your next turn.'));
          else toast.error(t('The speech model could not be fetched. Please try again later.'));
          wanted.current = null;
          setDownload(null);
          return;
        }
        if (now && now.state === 'running') setDownload(now);
      } catch { /* asked again in a second */ }
      if (!over) timer = setTimeout(ask, 1000);
    };
    timer = setTimeout(ask, 400);
    return () => { over = true; clearTimeout(timer); };
  }, [following]); // eslint-disable-line react-hooks/exhaustive-deps

  return { offer, download, look, answer };
}
