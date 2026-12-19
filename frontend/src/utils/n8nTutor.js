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

// a malformed call of create_workflow_simple; its name may come after a step's "name", so the whole text is searched
export const isBrokenCreate = (raw) => /"name"\s*:\s*"(?:ext__[^_"]+__)?create_workflow_simple"/.test(String(raw || ''));

// a malformed create_workflow_simple the app can build from the user's message: the same offer first, as for a good call
// (19 Dec 2026: it was created in the background without the choice). bridge: utils/mcpBridge.js; show: the card shows
// the choice; create: the background creation, which then runs only on the user's click. -> 'offered' | 'created'
export async function offerOrCreate({ bridge, chatId, content, asked, show, create }) {
  const name = 'ext__n8n__create_workflow_simple';
  const r = bridge && bridge.check ? await Promise.resolve(bridge.check(name, chatId, {}, content)).catch(() => null) : null;
  const offer = r && r.ok ? await tutorOfferFor({}, asked) : null;
  if (offer) { show(offer); return 'offered'; }
  await create();
  return 'created';
}

// the task as the chat shows it; it names n8n's address, so the task may work there (desktop/local-allow.js taskOrigin)
export function tutorTaskText(offer, t = tUi) {
  const v = (offer && offer.values) || {};
  return t('Build it in front of me in the n8n editor: every day at {time}, the headlines of {feed} ({address})', { time: String(v.time || ''), feed: String(v.url || ''), address: String((offer && offer.base) || '') });
}
