// When a click needs the user's yes, and what is the user's own choice (webtask-core.js): the words of an element and
// what the page says about it. Moved out of webtask-core.js (MSI round 12, its line budget).
const { isRisky } = require('./webtask-sitewords');
const { isPeriod, isDecline, isLeave, isCommit, isAnswer, cookieButton, agreementOf, isOptIn } = require('./webtask-words');
const { changesByAddress } = require('./webtask-rules');
const { needsYesInTool } = require('./local-allow');
const { priceOrRating } = require('./webtask-checks');

// "Send" in Arabic and Persian (as \u escapes, docs/RULES.md R2: whole words, also with the Arabic article), in Chinese
// and in Japanese (no spaces: any place in the label, but not "sent").
const SEND_MORE = /(?<![\p{L}\p{N}])(?:\u0627\u0644)?[\u0627\u0623\u0625]\u0631\u0633\u0627\u0644(?![\p{L}\p{N}])|送信(?!済)|(?<!已)发送|(?<!已)發送/u;

// What is only chosen sends nothing: a checkbox, a radio button, a switch, an option of a list. Its label often has a
// word for sending that means the delivery ("Send by express", "Free shipping": in Persian the word for shipping is
// the word for "send"). Ticking or unticking it is no send, so these words do not count there; the button that sends
// the form still asks. Every other word ("delete", "subscribe", "pay") counts on a choice as before.
const CHOICE_ROLES = new Set(['checkbox', 'radio', 'switch', 'option', 'menuitemcheckbox', 'menuitemradio']);
const SEND_WORDS = ['send', 'post', 'senden', 'absenden', 'enviar', 'envoyer', 'invia', 'gönder'];
const SEND = new RegExp('(?<![\\p{L}\\p{N}])(' + SEND_WORDS.join('|') + ')(?![\\p{L}\\p{N}])', 'giu');
const SEND_MORE_ALL = new RegExp(SEND_MORE.source, 'gu');
const isChoice = (el) => Boolean(el) && CHOICE_ROLES.has(String(el.role || '').toLowerCase());

const withoutSend = (label) => String(label || '').replace(SEND, ' ').replace(SEND_MORE_ALL, ' ');

// "Done. Search for one-way flights, departing on ..." closes a calendar and starts the search (Google Flights, MSI 18 Dec
// 2026, en W17): "Done" alone asks as before, and so does any other risky word in the label ("Done. Search and book").
const doneSearch = (label) => String(label || '').replace(/^\s*done[\s.,:!-]+(?=search (?:for )?\p{L})/iu, '');

// A search only asks for a page: a form that is sent with POST is none, whatever the page calls it.
const isSearch = (el) => Boolean(el.search && !el.post);

// Why a click needs the user's yes, or ''. 'risky': its words; 'leave': logs out or unsubscribes; 'post': sends a POST
// form; 'commit': agrees or stores; 'answer': a yes in a dialog; 'unnamed': a button in a form that says nothing
// (an icon), so its words cannot be judged; 'look': with lookOnly (a scheduled run) everything but a link to another page,
// a tab, something that only expands, and declining cookies in a cookie banner. A search (webtask-page.js: type and form,
// not the label) is exempt from the last two.
// Besides the words: 'pay': a button of a form or page that asks for a card, an account or the like, in whatever language;
// 'unknown': the language of the page or of the label is none whose words are known here, and the button sends a form, names
// a price or stands in a dialog. A switch between billing periods ("Pay yearly") is not a payment (toggle: the page says
// that it is a switch, a tab or a choice).
// localTool: the page is a tool on this PC that the user allowed: what starts, switches on, publishes, deletes or
// brings in something there needs the yes as well (local-allow.js).
function clickNeedsYes(el, { lookOnly = false, localTool = false } = {}) {
  if (!el) return '';
  // an element can be called one thing and show another: each of its names is judged, and the strictest counts
  const names = [el.label, ...(Array.isArray(el.also) ? el.also : [])];
  if (localTool && names.some((label) => needsYesInTool(label))) return 'risky';
  let first = '';
  for (const label of new Set(names)) {
    const why = nameNeedsYes({ ...el, label }, { lookOnly });
    if (why === 'risky' || why === 'leave') return why;
    first = first || why;
  }
  // a link or a form whose address itself does something ("/logout", "?action=delete")
  if (!first && el.href && !el.consent && changesByAddress(el.href)) return 'address';
  if (!first && el.action && !isSearch(el) && changesByAddress(absolute(el.action))) return 'address';
  return first;
}
const absolute = (a) => { try { return new URL(a, `https:${'//'}p/`).href; } catch { return ''; } };

function nameNeedsYes(el, { lookOnly = false } = {}) {
  // a price or a rating as the whole name, outside a form: shows something, sends nothing (MSI round 12, W09)
  if (!el.form && !el.submits && !el.post && !el.pays && priceOrRating(el.label)) return '';
  const switches = el.toggle && !el.submits && !el.pays && isPeriod(el.label);
  // a choice that sends no form and pays nothing: the words for sending mean the delivery there (CHOICE_ROLES)
  const words = isChoice(el) && !el.submits && !el.pays ? withoutSend(el.label) : el.label;
  if (isRisky(el.submits || el.post || el.pays ? words : doneSearch(words)) && !switches) return 'risky';
  if (isLeave(el.label)) return 'leave';
  if (isSearch(el)) return '';
  if (el.form && (el.submits || el.role === 'button') && (el.unnamed || !/[\p{L}\p{N}]/u.test(String(el.label || '')))) return 'unnamed';
  const declines = el.consent && isDecline(el.label);
  if (el.submits && el.post && !declines) return 'post';
  if (el.pays && !declines) return 'pay';
  if (el.foreign && !declines && !el.nav && !el.expands && !el.toggle && (el.submits || (el.role === 'button' && (el.price || (el.dialog && !el.consent))))) return 'unknown';
  if (isCommit(el.label) && !el.nav && !el.consent) return 'commit';
  if (isAnswer(el.label) && el.dialog && !el.consent) return 'answer';
  if (!lookOnly || declines) return '';
  // a link without words (a vote arrow, an icon) cannot be judged
  const named = /[\p{L}\p{N}]/u.test(String(el.label || ''));
  return !el.submits && ((el.nav && named) || el.expands) ? '' : 'look';
}

// A box, a radio button or a switch that is not chosen yet and that the model does not tick (webtask-words.js):
// 'agree': it accepts terms, a contract or a privacy text, or gives consent: the user's own act, handed over like a
// password field; 'optin': it orders a newsletter, offers or advertising that the task (wanted: its words) does not ask
// for: it stays unticked. A button with such words is no choice: it asks as before.
const TICK_ROLES = new Set(['checkbox', 'radio', 'switch', 'menuitemcheckbox', 'menuitemradio']);
function ownChoice(el, wanted = '') {
  if (!el || !TICK_ROLES.has(String(el.role || '').toLowerCase()) || el.checked) return '';
  const names = [el.label, ...(Array.isArray(el.also) ? el.also : [])];
  const kinds = names.map((x) => agreementOf(x));
  if (kinds.includes('legal')) return 'agree';
  if (names.some((x) => isOptIn(x))) return isOptIn(wanted) ? '' : 'optin';
  return kinds.includes('says') ? 'agree' : '';
}

// Cookie banners: the user's own choice decides which button is pressed, not the model. The first time a task meets a
// banner the user is asked once, and the answer is stored for all sites (Settings > Privacy and permissions shows it and can
// change it): 'accept' or 'necessary'; '' is not decided yet. A banner without a fitting button is handed to the user.
const COOKIE_CHOICES = ['accept', 'necessary'];
const cookieSetting = (v) => (COOKIE_CHOICES.includes(v) ? v : '');
// The kind of a button in a cookie banner: 'decline', 'accept' or ''. Its words count first; without words that say
// it, the consent tool's own name for the button (webtask-page.js: cookies).
function cookieKind(el) {
  if (!el || !el.consent) return '';
  const kinds = [el.label, ...(Array.isArray(el.also) ? el.also : [])].map(cookieButton);
  if (kinds.includes('accept')) return 'accept';
  if (kinds.includes('decline')) return 'decline';
  return el.cookies === 'accept' || el.cookies === 'decline' ? el.cookies : '';
}

// A cookie page of its own (consent.google.com, consent.youtube.com, consent.yahoo.com): the whole page is the banner,
// though it is no dialog and nothing on it is fixed (webtask-page.js does not see a banner there). Every button of it
// counts as a button of the banner, in the snapshot and in the last look before the press (MSI round 13, de W17: the
// element read again at the press had no consent, so "Alle ablehnen" in Google's POST form became a send that asks).
const isConsentHost = (host) => /^consent\./i.test(String(host || ''));
const asBannerButton = (el, host) => (el && !el.consent && el.role === 'button' && isConsentHost(host) ? { ...el, consent: true } : el);

module.exports = { isSearch, isChoice, clickNeedsYes, nameNeedsYes, ownChoice, COOKIE_CHOICES, cookieSetting, cookieKind, isConsentHost, asBannerButton };
