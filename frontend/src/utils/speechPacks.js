// 2.11, TinyASR speech packs (docs/tinyasr.md): when whisper wrote a recording in a language a pack writes better, the
// engine's answer has `pack_offer` ({ pack, size }). These are the plain rules of that offer; hooks/useSpeechPackOffer.js
// asks the engine and DictationNotes.jsx shows it. Nothing is fetched by itself.
import { offerDeclined } from './dictation.js';

// the "no, thanks" of a pack is kept with the other declined offers, under its own name
export const packKey = (pack) => `pack:${pack}`;

// The offer to show, from the engine's pack_offer and its list of packs (GET /voice/speech-packs), or null: only for a
// user who may fetch packs, only for a pack that is not here, not coming in and not declined before.
export function packOfferFrom(offer, state, language, store) {
  if (!offer?.pack || !state?.can_manage || !state.library || offerDeclined(packKey(offer.pack), store)) return null;
  const found = (state.packs || []).find(p => p.pack === offer.pack);
  if (!found || found.here || found.download?.state === 'downloading') return null;
  return { pack: found.pack, language, size_mb: Math.max(1, Math.round(found.size / 1e6)), credits: state.credits || found.credits || [] };
}

// how a pack's download stands in the list: 'running', 'done', 'failed' (or null while the list does not have it)
export function packDownload(state, pack) {
  const found = (state?.packs || []).find(p => p.pack === pack);
  if (!found) return null;
  if (found.here) return 'done';
  if (found.download?.state === 'downloading') return 'running';
  return found.download?.error ? 'failed' : null;
}
