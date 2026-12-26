// "You are talking to an AI" in Talk mode (EU AI Act Art. 50(1); docs/design/live-voice.md §10.1, wording from
// the AI Act notes for 2.10, 26 December): the whole sentence is said when a Talk session starts, a short reminder when
// the user talks after a pause of about ten minutes or after the window was in the background. Pure, so it can be tested.

// The texts under their names in docs/design/ai-notices-wording.json (line S), so both say the same in every language
// (tests/aiNotice.test.mjs compares them). The hook and the panel write each of them out in a t() call for the language check.
import { isolate } from './bidi.js';

export const NOTICE_WORDING = {
  spoken_start: 'Hello, this is StarkLLM. I am a computer voice, not a person. I run on your computer.',
  talk_panel: 'You are talking to a computer program (AI). Your voice stays on this computer.',      // always true: speech is written down here
  talk_reminder: 'This is still StarkLLM, a computer program.',
  voice_badge: 'Computer voice',
  // with an online AI provider chosen in the settings (utils/cloud.js): speech is still written down and spoken on
  // this computer, but the answer comes from that provider, as for a typed message
  spoken_start_online: 'Hello, this is StarkLLM. I am a computer voice, not a person. My answers come from an online AI service.',
  talk_panel_online: 'Your words go to {list} and the answers come from there.',      // shown after talk_panel
};

/** Every place on the internet the words of a spoken question can reach in this chat, for the panel (no place is left
 *  out): the online provider or Ollama cloud model of the chat, the cloud model of a comparison, the cloud model that
 *  read the image the next question is about, web search and web tasks. Each place once; [] when all stays here.
 *  where: { cloudHost, cloudModel, compareCloud, imageCloudHost, webSearch, webTask } */
export function onlineDestinations(where = {}) {
  const hosts = [];
  const add = (host) => { if (host && !hosts.includes(host)) hosts.push(host); };
  add(answeredOnline(where.cloudHost, where.cloudModel));
  if (where.compareCloud) add('ollama.com');
  add(where.imageCloudHost || null);
  const out = hosts.map((host) => ({ host }));
  if (where.webSearch) out.push({ kind: 'search' });
  if (where.webTask) out.push({ kind: 'task' });
  return out;
}

/** Whether an AI model on the internet makes the answer (not only web search or a web task): the spoken start says so. */
export const answerMadeOnline = (where = {}) => Boolean(answeredOnline(where.cloudHost, where.cloudModel) || where.compareCloud || where.imageCloudHost);

/** The places as one list in the language of the page ("a, b and c"); every host name is isolated (utils/bidi.js). */
export function destinationList(items, t, lang) {
  const names = items.map((item) => (item.host ? isolate(item.host)
    : item.kind === 'search' ? t('a web search service') : t('the websites of the web task')));
  try {
    return new Intl.ListFormat(lang, { type: 'conjunction' }).format(names);
  } catch {
    return names.join(', ');
  }
}

/** The online provider that answers, or null when the answer is made on this computer (cloudHost: utils/cloud.js;
 * cloudModel: the chat's model is one of Ollama's cloud models, which run on Ollama's servers). */
export const answeredOnline = (cloudHost, cloudModel = false) => cloudHost || (cloudModel ? 'ollama.com' : null);

export const NOTICE_PAUSE_MS = 10 * 60 * 1000;

// said: when the sentence was last said (null: not yet in this session); active: the last talk (press, answer heard
// or spoken); away: the window went to the background since then.
export function noticeDue({ said, active, away }, now) {
  if (said == null || away) return true;
  return now - active >= NOTICE_PAUSE_MS;
}

// the whole sentence when a session starts, the short reminder when it comes again after a pause or the background
export const noticeKind = ({ said }) => (said == null ? 'start' : 'reminder');

export const freshNotice = (now) => ({ said: null, active: now, away: false });

export const noticeSaid = (state, now) => ({ ...state, said: now, active: now, away: false });

export const talked = (state, now) => ({ ...state, active: now });

export const wentAway = (state) => ({ ...state, away: true });
