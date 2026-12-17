// The n8n tutor (docs/n8n-tutor.md): instead of creating a workflow in the background, StarkLLM can build it in front
// of the user in the normal n8n editor, click by click, and explain each step in the chat (desktop/n8n-tutor*.js).
// The tool card of create_workflow_simple asks the desktop app whether it can; the web task does the rest.
import { t as tUi } from '../i18n';

const n8nBridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.n8n) || null;

// { template, values: { time, url, name }, base } when the tutor has designed steps for this call and the user allowed
// n8n's address for the browser; null otherwise (the card runs as before)
export async function tutorOfferFor(args, asked) {
  const b = n8nBridge();
  if (!b || !b.tutorOffer) return null;
  try {
    const r = await b.tutorOffer(args && typeof args === 'object' ? args : {}, String(asked || ''));
    const o = r && r.offer;
    return o && typeof o.template === 'string' && o.values && typeof o.base === 'string' ? o : null;
  } catch {
    return null;
  }
}

// the task as the chat shows it; it names n8n's address, so the task may work there (desktop/local-allow.js taskOrigin)
export function tutorTaskText(offer, t = tUi) {
  const v = (offer && offer.values) || {};
  return t('Build it in front of me in the n8n editor: every day at {time}, the headlines of {feed} ({address})', { time: String(v.time || ''), feed: String(v.url || ''), address: String((offer && offer.base) || '') });
}
