// Web tasks: the fixed texts of the task loop (webtask-core.js) in the task's language. The MSI test (16 Dec 2026, second
// round) found the end of a task in English in de/en/ar runs ("The AI model chose the same step three times ...",
// the CAPTCHA stop): the next turn of the chat and a scheduled run read that text as it is. The English text is the key
// of desktop/locales/<code>.json (the same words as the chat's, frontend/src/utils/webTaskText.js); the log stays English.
// No Electron here.
const i18n = require('./i18n');

// the language of the task -> the code of the app's texts, so the app writes its notes under the answer in it (facts.lang)
const LANGUAGE_CODES = { English: 'en', German: 'de', Spanish: 'es', French: 'fr', Portuguese: 'pt', Russian: 'ru', Hindi: 'hi', Indonesian: 'id', Italian: 'it', Turkish: 'tr', Arabic: 'ar', Persian: 'fa', Chinese: 'zh', Japanese: 'ja' };
// a click that did not arrive twice: the window shown (MSI 17 Dec, a covered window) or minimised/hidden
const CLICK_LOST_PLAIN = 'A click did not reach the page twice, so nothing was pressed and the task was ended. Please start the task again.';
const CLICK_LOST_END = 'A click did not reach the page twice, so nothing was pressed and the task was ended. The StarkLLM browser window may be covered or minimised: show it and start the task again.';
// the browser window has no room for the task's tab (webtask.js taskPage, MSI B1), and what an answer only from the
// results of a search engine says above it (snippetText: webtask-replies.js fix, MSI B3)
const TOO_MANY_TABS = 'Too many tabs are open in the StarkLLM browser – please close some tabs and start the task again.';
// the one more try of a task that was to send something and did not (webtask-evidence.js), by what is missing
const SEND_NOTES = {
  notsent: (why) => `StarkLLM found that nothing was sent, booked or ordered in this task (${why}). If the task asks for that and it is still to be done, do it now: click the button that sends, and StarkLLM asks the user before the click. Otherwise call finish and say plainly that it was NOT sent, booked or ordered. Never write that it was sent, booked, reserved or ordered.`,
  nosuccess: (why) => `StarkLLM read the page again: ${why}. Look at the page: if it shows an error or a missing field, say so. Call finish and say plainly that success is NOT confirmed. Never write that it worked.`,
};

// notes to the model (MSI round 6): the page's form shows another day after a click (T1); the user chose one of the
// offered slots in ask_user, and the task is to do it now, not to finish with "if you like, I can book it" (T2)
const NOTES = {
  otherDay: (label, other, wanted) => `The form on this page now shows ${other} ("${label}"), but the task asks for ${wanted}. That is another day: go back and choose a slot on ${wanted}, or call ask_user if that day has no free slot. Never send the form with this date.`,
  noTyping: 'If the field takes no typing, it takes a choice: use select_option for a list, or click it and click the value in what opens.',
  // a click that came back without a press (what is at that place changed at each look) (MSI round 13, de W17)
  notClicked: (label) => `"${label}" was NOT clicked: what is at that place on the page changed at the moment of the press. Look at the page as it is now and choose again; if the same happens again, call finish and say what is missing.`,
  // the final answer drops the time the user named in an answer (MSI round 13, zh W02)
  userTime: (time, days) => `Not finished: the user DID name a time in an answer: ${time}${days ? ` (on ${days})` : ''}. Never write that the user gave no time. If ${time} is free on that day, choose it now and click the button that books (StarkLLM shows the user the confirm card first). If it is not free, call finish and say plainly that ${time} was not available and that nothing else was booked.`,
  noPreference: 'The user has no more to say about this (no preference, or does not know). Do not ask it again. If it was a choice between options the page offers and the task names none, take the first option that fits the task: on the day and at the time the task names, never another day or time (StarkLLM shows the user what will be sent before anything is sent). If no offered option fits, call finish and say plainly what the user asked for was not available and that nothing else was booked; otherwise finish and say what is missing.',
  pickFirst: 'The user already answered this question twice without choosing one, and the task allows any (or a morning) one: take the first offered option that fits the task and go on. Do not ask again.',
  pickSuggestion: 'This field suggests entries as you type: click the fitting one in the list that opened (an option, for example with the airport code). Typing again does not choose it. If no list opened or nothing fits: when the field keeps your text, go on (the other fields, then the button that searches); otherwise finish and say what is missing.',
  // Enter in such a field chose nothing and sent the page off with the old value (MSI beta.3, W17)
  enterNotPressed: (label) => `Enter was NOT pressed in "${label}": in this field it does not choose a suggestion.`,
  notKept: (label, text, shows) => `"${label}" now shows "${shows}", not "${text}": the text you typed did not stay, so the page still works with "${shows}". Do not go on as if "${text}" were set.`,
  cheaper: (label, price) => `Not finished: your answer names a cheapest price, but this page shows a lower one: "${label}". Look at it (click it if that shows the list) and compare. If ${price} does not fit the task (for example another day), call finish and say that a lower price is shown and why you did not choose it.`,
  notAField: (i, label, role, fields) => `Nothing was typed: [${i}] "${label}" is a ${role}, not a field. The numbers change with every look at the page. ${fields.length ? `The fields of the page now: ${fields.join(', ')}.` : 'There is no field on the page now: click what opens one first.'}`,
  stillEmpty: (button, names) => `You pressed "${button}" again. These fields of the page are still empty: ${names.map((x) => `"${x}"`).join(', ')}. If the search needs one of them, fill it with what the task says, or change the form so that it is not needed (for example "One way" instead of "Round trip" when there is no return date). Never make up a value.`,
  clickList: (i, option) => `Nothing was chosen: [${i}] is no list select_option can use. Click [${i}]; its choices then appear as elements of their own: click "${option}" there.`,
  scrollNothing: 'The last scroll showed nothing new, so it was NOT done again. Use what the page shows, open a link or a section, or finish and say what is missing.',
  targetRefused: (url) => `The user did NOT allow going to ${url} (the confirm card for it was declined). It is not opened in any other way: no open_url, no other link to it. Use what you already have, or finish and say that this page was not opened because the user did not allow it.`,
  placeAdded: (place) => `"${place}" was NOT searched: the user did not name this place, and no page showed it. Never add a city or a place the user did not name: search without it, or call ask_user and ask where.`,
  noField: (label) => `"${label}" is no field and no button: it only shows a price or a rating. Nothing was typed and nothing was pressed there. Use the buttons and links of the page.`,
  typedTwice: (label, text) => `"${text}" was typed into "${label}" twice already and the field does not keep it, so it was NOT typed again. This field takes a choice, not typing: use select_option if it is a list, or click it (or the arrows or the options next to it) and click the value in what opens. If that is not possible, finish and say what is missing.`,
  oldChoice: (old, option) => `It was NOT sent: the form still holds "${old}", but the user chose ${option}. Put the user's choice into that field first (select the text in it and type the new value, or choose it), then click the button that sends.`,
  chose: (answer, again, option = '') => `${again ? 'Not finished: the user chose' : 'The user chose'}: "${answer}"${option ? ` (${option})` : ''}. Do it now: choose exactly that on the page (the day and the time the user named); if the form is empty again, fill it in again with that day and time; then click the button that sends. StarkLLM shows the user the confirm card before the send. Do not ask again${again ? ', and finish only after that click or when the page shows that it is not possible' : ' and do not finish before that'}.`,
};

// [the English end text of webtask-core.js, its words in the task's language]
const ENDS = [
  [/^The task took longer than (\d+) minutes and was ended\.$/, (m, t) => t('The task took longer than {minutes} minutes and was ended.', { minutes: m[1] })],
  [/^The AI model did not choose a step three times in a row\.$/, (m, t) => t('The AI model did not choose a step three times in a row.')],
  [/^The AI model repeated the same step without getting further\./, (m, t) => t('The AI model repeated the same step without getting further. Try a larger model or describe the task differently.')],
  [/^The site asked to check that a person is there \(CAPTCHA\)/, (m, t) => t('The site asked to check that a person is there (CAPTCHA). StarkLLM does not answer such checks; you did not either.')],
  [/^The AI model kept trying "(.*)", which the user did not allow, and was stopped\.$/, (m, t) => t('The AI model kept trying “{label}”, which you did not allow, and was stopped.', { label: m[1] })],
  [/^The AI model kept trying "(.*)", which a scheduled task does not do, and was stopped\.$/, (m, t) => t('The AI model kept trying “{label}”, which a scheduled task does not do, and was stopped.', { label: m[1] })],
  [/^The AI model twice chose a step with arguments that do not fit it \((.*)\), so the task was stopped\.$/, (m, t) => t('The AI model twice chose a step with arguments that do not fit it ({step}), so the task was stopped.', { step: m[1] })],
  [/^The AI model kept trying steps the user did not allow, and was stopped\.$/, (m, t) => t('The AI model kept trying steps you did not allow, and was stopped.')],
  [/^The user did not tick "(.*)", which only the user may do, so the task was stopped\.$/, (m, t) => t('You did not tick “{label}”, which only you may do, so the task was stopped.', { label: m[1] })],
  [/^The AI model asked the same question again and again, so it was stopped\.$/, (m, t) => t('The AI model asked the same question again and again, so it was stopped.')],
  [/^The AI model asked more than five times and was stopped\.$/, (m, t) => t('The AI model asked more than five times and was stopped.')],
  // an error page that came back, and the model did not finish (MSI 18 Dec 2026, W17; webtask-trail.js)
  [/^The task was ended early, because (.+?) kept showing an error or the same page\. No complete result was found\.(?: Noted until then: ([\s\S]*))?$/, (m, t) => [
    t('The task was ended early, because {sites} kept showing an error or the same page. No complete result was found.', { sites: m[1] }), m[2] ? t('Noted until then: {notes}', { notes: m[2] }) : ''].filter(Boolean).join(' ')],
  [/^The task was not finished in (\d+) steps\.$/, (m, t) => t('The task was not finished in {steps} steps.', { steps: m[1] })],
  [/^The cookie page of (\S+) did not let the task continue after "(.*)" was clicked\.$/, (m, t) => t('The cookie page of {site} did not let the task continue after “{label}” was clicked.', { site: m[1], label: m[2] })], // MSI round 12, W17
  [/^(\S+) was not opened because you did not allow it\.$/, (m, t) => t('{site} was not opened because you did not allow it.', { site: m[1] })],
  [/^A click did not reach the page twice, so nothing was pressed and the task was ended\. Please start the task again\.$/, (m, t) => t('A click did not reach the page twice, so nothing was pressed and the task was ended. Please start the task again.')],
  [/^A click did not reach the page twice/, (m, t) => t('A click did not reach the page twice, so nothing was pressed and the task was ended. The Lucy by StarkLLM window may be covered or minimised: show it and start the task again.')],
  // [\s\S]: a step may hold a line break (typed text); MSI B1 (4): the loop end in English in a German task
  [/^Too many tabs are open in the StarkLLM browser/, (m, t) => t('Too many tabs are open in the StarkLLM browser – please close some tabs and start the task again.')],
  [/^The same step failed three times \(([\s\S]*?)\): ([\s\S]*)$/, (m, t) => t('The same step failed three times ({step}): {error}', { step: m[1], error: m[2] })],
  [/^The AI model chose the same step three times \(([\s\S]*)\) and the page did not change, so the task was stopped after (\d+) steps on (\S+)\.$/,
    (m, t) => t('StarkLLM stopped this task: the AI model chose the same step three times and the page did not change. The step: {step}. Steps done before: {steps}. It stopped on {site}.', { step: m[1], steps: m[2], site: m[3] })],
  [/^The AI model chose the same step three times \(([\s\S]*)\) and the page did not change, so the task was stopped after (\d+) steps\.$/,
    (m, t) => t('StarkLLM stopped this task: the AI model chose the same step three times and nothing changed. The step: {step}. Steps done before: {steps}.', { step: m[1], steps: m[2] })],
];

// The end text of a task in its language; a text that is not one of these (an error of Ollama, the blocked address of
// this PC, which the chat offers a settings page for) stays as it is.
function endText(language, text) {
  const code = LANGUAGE_CODES[language];
  const s = String(text || '');
  if (!code || code === 'en') return s;
  const t = (key, values) => i18n.tIn(code, key, values);
  for (const [re, say] of ENDS) {
    const m = re.exec(s);
    if (m) return say(m, t);
  }
  return s;
}

// What replaces the sentences of an answer that say it was sent or booked, when it was not (or not confirmed)
function notDoneText(language, kind) {
  const t = (key, values) => i18n.tIn(LANGUAGE_CODES[language] || 'en', key, values);
  return kind === 'nosuccess' ? t('It is NOT confirmed that it went through: the page shows no confirmation.')
    : t('It was NOT sent, booked or ordered: StarkLLM did not press the button that sends it.');
}

// What is put above the answer when a form was sent with a number or a code that no one gave (MSI round 12, W14)
function unsourcedText(language, values) {
  const t = (key, v) => i18n.tIn(LANGUAGE_CODES[language] || 'en', key, v);
  return t('It was sent with a value that you did not give and that no page showed: {values}. Please check it with the site.', { values: values.map((v) => `"${v}"`).join(', ') });
}

// What replaces an answer of a web task that opened no page at all (MSI real-app run: a price table "from Google Flights")
function nothingReadText(language) {
  const t = (key, values) => i18n.tIn(LANGUAGE_CODES[language] || 'en', key, values);
  return t('Nothing was looked up: no page was opened in this task, so the figures the AI model wrote are not from any site.');
}

// What stands above an answer that said "not open yet", "sold out" or "no flights" though no page did (webtask-claims.js)
function unseenClaimText(language) {
  const t = (key) => i18n.tIn(LANGUAGE_CODES[language] || 'en', key);
  return t('The AI model wrote that something is not open yet, sold out or not offered, but no page of this task said so. Please check that on the site.');
}

function snippetText(language) {
  const t = (key) => i18n.tIn(LANGUAGE_CODES[language] || 'en', key);
  return t('From a search result snippet: the page itself was not opened, so please check these details on the site before you rely on them.');
}

// What stands in an answer where a phone number was that no page of the task showed (MSI round 13, zh W07: a crisis line
// named as the "pharmacy hotline"); in brackets of the answer's script, unless the number already stood in brackets
function phoneRemovedText(language, bracketed = false) {
  const code = LANGUAGE_CODES[language] || 'en';
  const t = (key) => i18n.tIn(code, key);
  const say = t('number removed: no page showed it');
  return bracketed ? say : ['zh', 'ja'].includes(code) ? `\uff08${say}\uff09` : `(${say})`;
}

module.exports = { LANGUAGE_CODES, CLICK_LOST_END, CLICK_LOST_PLAIN, TOO_MANY_TABS, SEND_NOTES, NOTES, endText, notDoneText, unsourcedText, nothingReadText, snippetText, unseenClaimText, phoneRemovedText };
