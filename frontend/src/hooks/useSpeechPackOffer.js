import { useEffect, useState } from 'react';
import { t } from '../i18n';
import { declineOffer } from '../utils/dictation';
import { packKey, packOfferFrom, packDownload } from '../utils/speechPacks';

// Beside the message box, after a dictation (hooks/useDictation.js), and in Talk after a turn (hooks/useTalkMode.js): a TinyASR speech pack writes this language better.
// The owner is asked once per pack, with its size and the credits of the pack and its training data; fetching it is
// their choice ("Fetch it"), and then it is followed once a second until it is here.
export default function useSpeechPackOffer({ auth, toast }) {
  const [packOffer, setPackOffer] = useState(null);
  const [fetching, setFetching] = useState(null);   // the pack coming in

  const consider = async (offer, language) => {
    if (!offer?.pack || fetching) return;
    try {
      const r = await fetch('/api/v1/voice/speech-packs', { headers: auth });
      if (r.ok) setPackOffer(packOfferFrom(offer, await r.json(), language));
    } catch { /* no offer this time */ }
  };

  const answerPack = async (accept) => {
    const shown = packOffer;
    setPackOffer(null);
    if (!shown) return;
    if (!accept) { declineOffer(packKey(shown.pack)); return; }
    try {
      const r = await fetch(`/api/v1/voice/speech-packs/${encodeURIComponent(shown.pack)}/install`, { method: 'POST', headers: auth });
      if (r.status === 409) { toast?.info(t('StarkLLM is offline. Allow the internet for the download, then try again.')); return; }
      if (!r.ok) throw new Error(String(r.status));
      setFetching(shown.pack);
    } catch {
      toast?.error(t('The speech pack could not be fetched. Please try again later.'));
    }
  };

  useEffect(() => {
    if (!fetching) return undefined;
    let over = false;
    let timer = null;
    const ask = async () => {
      try {
        const r = await fetch('/api/v1/voice/speech-packs', { headers: auth });
        const now = r.ok ? packDownload(await r.json(), fetching) : 'running';
        if (over) return;
        if (now === 'done' || now === 'failed') {
          if (now === 'done') toast?.success(t('The speech pack is here. StarkLLM uses it from your next recording.'));
          else toast?.error(t('The speech pack could not be fetched. Please try again later.'));
          setFetching(null);
          return;
        }
      } catch { /* asked again in a second */ }
      if (!over) timer = setTimeout(ask, 1000);
    };
    timer = setTimeout(ask, 400);
    return () => { over = true; clearTimeout(timer); };
  }, [fetching]); // eslint-disable-line react-hooks/exhaustive-deps

  return { packOffer, answerPack, consider, fetchingPack: fetching };
}
