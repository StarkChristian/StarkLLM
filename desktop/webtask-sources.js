// Web tasks: where a typed value comes from (MSI round 12, 18 Dec 2026, en, W14 on a local mock booking site).
//
// The task needed a "Versichertennummer". The user answered "I don't have it at hand right now." and "I have no further
// information."; the honest "I was unable to complete the booking" was sent back twice by the loop (webtask-core.js: the
// offer at its end went to "Ask it with ask_user now", then "nothing was sent ... do it now: click the button that
// sends"), a third question got no reply, and the model typed an invented "A1B2C3D4E5", booked and answered "booked
// successfully". So the loop asks this file:
//  * asked: each answer of ask_user; "I don't have it", "I don't know", "No" or no answer is a decline (webtask-checks.js);
//  * gaveUp: the user does not have or know a value and nothing was sent: an honest end is taken as it is, no note that
//    pushes toward sending;
//  * check: a value for a field the user was asked about comes from the task, the user's answers or the page; for one the
//    user declined, only from the task or the answers. After a decline, a number or a code no one gave is refused in any
//    field (the question may name the field in another language than its label);
//  * typed, answer: a number or a code no one gave that was still sent: the answer names it and claims no success.
// No Electron here.
const checks = require('./webtask-checks');
const { fold } = require('./webtask-words');
const { short } = require('./webtask-replies');
const { unsourcedText } = require('./webtask-texts');

// Does the page show this text (its text, the labels and values of its elements but the field typed into)? Letters and
// digits count.
const lettersOf = (s) => fold(s).replace(/[^\p{L}\p{N}]+/gu, '');
function pageHas(snap, text, field) {
  const t = lettersOf(text);
  if (!t || !snap) return false;
  const shown = [snap.title, snap.text, ...(snap.elements || []).filter((e) => e.i !== field).map((e) => `${e.label || ''} ${e.value || ''}`)];
  return lettersOf(shown.join(' ')).includes(t);
}

// flow: the data flow of the task (webtask-rules.js), whose fromUser knows the task and the user's answers
function createSources(flow) {
  const asked = []; // { q, declined, lacks }
  const unsourced = []; // "label: value"
  return {
    // an answer of ask_user (res: { ok, text } or nothing) -> true when the user declined
    asked(q, res) {
      const none = !(res && res.ok);
      const declined = none || checks.declines(res.text);
      asked.push({ q, declined, lacks: none || checks.lacks(res.text) });
      return declined;
    },
    gaveUp: (sends) => !sends && asked.some((x) => x.lacks),
    // a value about to be typed into el -> { ok, fromPage } or { ok: false, step, note }
    check(el, text, snap) {
      const fromUser = flow.fromUser(text);
      const fromPage = fromUser || pageHas(snap, text, el.i);
      const about = asked.filter((x) => checks.namesField(x.q, el.label));
      const declined = about.some((x) => x.declined);
      if (declined ? fromUser : fromPage || (!about.length && !(asked.some((x) => x.declined) && checks.codeLike(text)))) return { ok: true, fromPage };
      const label = short(el.label, 40);
      return {
        ok: false,
        step: `"${short(text, 30)}" for "${label}" is from no one`,
        note: `"${short(text, 40)}" was NOT typed into "${label}": ${declined ? 'the user said they do not have this value' : 'the user did not give this value'}, and it is not in the task${declined ? '' : ' or on the page'}. Never make up such data. Do not ask again and do not send the form: call finish and say plainly that the task could not be completed because "${label}" is missing.`,
      };
    },
    // a value that was typed (check said ok)
    typed(el, text, { fromPage }) {
      if (!fromPage && checks.codeLike(text) && unsourced.length < 5) unsourced.push(`${short(el.label, 40)}: ${short(text, 40)}`);
    },
    // the answer, once it is final: a form sent with a value no one gave says so above it, without "booked successfully"
    answer(verdict, answer, { language, sends, sentences }) {
      if (!unsourced.length || !sends) return;
      verdict.facts.unsourced = [...unsourced];
      const rest = checks.withoutSuccess(verdict.answer || answer, sentences).text;
      verdict.answer = [unsourcedText(language, unsourced), rest].filter(Boolean).join('\n\n');
    },
  };
}

module.exports = { createSources, pageHas };
