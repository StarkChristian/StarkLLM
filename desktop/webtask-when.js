// Web tasks: the day and the time a task asks for, as guards of the loop (webtask-core.js; moved out of it for its line
// budget). The dates come from webtask-dates.js. Each guard returns the note to the model when a step is refused, else ''.
//  * other: a slot, a typed value or a send on another date than the task asks for (MSI test 16 Dec 2026), or at another
//    time (MSI round 12, zh W02: "下周二 14:30", and after "I have no more information" the model booked 29.12. 08:30 itself);
//  * shown: the page's form shows another day after a click (MSI round 6, en W01), told once per day;
//  * move: a step back to a week already looked at (MSI round 8, W03), and a step to the next week while the page shows the
//    day and the time the task asks for, once per page (MSI round 12, zh W02: "Nächste Woche" at once, 22.12. 14:30 was free on the first page);
//    a task that names the day but no exact time ("下周二上午"): while the page shows a slot on that day (MSI round 13, zh W02),
//    also when only the page's text puts the free times under the day;
//  * a slot that names only its weekday or its time is on the page's day, not on "a Tuesday" (MSI round 13, zh W02).
// No Electron here.
const dates = require('./webtask-dates');
const checks = require('./webtask-checks');
const { NOTES } = require('./webtask-texts');
const { isPersonalField } = require('./webtask-words');
const { short } = require('./webtask-replies');

// sendTask: the task books or sends; dateTexts: the task and the user's answers (the loop adds to it); history: the log
function createWhen({ sendTask, todayDay, dateTexts, history }) {
  let refusals = 0;
  let lastMove = ''; // the last step through a calendar: 'back' or 'forward'
  const shownOther = new Set();
  const skipped = new Set(); // pages whose step to the next week was refused once
  const answered = []; // exact times the user named in answers to ask_user (MSI round 13, zh W02: "Tuesday 14:30")
  let toldLost = false;
  const wantedDays = () => dates.taskDates(dateTexts, todayDay);
  const listed = (days) => days.map(dates.iso).join(' or ');
  const pageDays = (snap) => [...dates.datesIn(`${snap.text} ${snap.elements.map((e) => `${e.context || ''} ${e.label}`).join(' ')}`, todayDay), ...dates.shortDates(snap.text, todayDay)];
  // a slot of the page on one of the days: a button with a time, in that day's column or naming the day (a full day
  // shows none: its times are gone or cannot be pressed; MSI de1 F3 "Fr 18.12. ausgebucht" moves on)
  const SLOT_ROLES = new Set(['button', 'link', 'gridcell', 'option', 'radio']);
  const slotOn = (snap, days) => snap.elements.some((e) => SLOT_ROLES.has(e.role) && dates.timesIn(e.label).length && !checks.movesOnly(e.label)
    && [...dates.datesIn(`${e.context || ''} ${e.label}`, todayDay), ...dates.shortDates(`${e.context || ''} ${e.label}`, todayDay)].some((d) => days.includes(d)));
  // The day in a slot's own address ("...?slot=2026-12-23T08:30", its label only "08:30 frei"), when the slot writes no
  // date: one ISO date, no more (an address may hold today or the week too) -> the day, else null (MSI 18 Dec 2026, W02:
  // Wednesday 23.12. was clicked for Tuesday, because the page showed the wanted day as well)
  const linkDay = (el, text) => {
    if (!el.href || !SLOT_ROLES.has(el.role) || !dates.timesIn(el.label).length || dates.datesIn(text, todayDay).length || dates.shortDates(text, todayDay).length) return null;
    const found = [...new Set((String(el.href).match(/(?<!\d)20\d{2}-\d{2}-\d{2}(?!\d)/g) || []).flatMap((x) => dates.datesIn(x, todayDay)))];
    return found.length === 1 ? found[0] : null;
  };
  // A slot that names no date of its own, only its weekday ("Dienstag 08:30") or only its time ("08:30" under "Di", the date
  // in a heading the slot does not carry), on a page whose dates are all of another week: the page's day of the wanted
  // weekday (MSI round 13, zh W02: 29.12. 08:30 passed as "a Tuesday" for "下周二" = 22.12., and the form was filled in).
  // -> that date, else ''
  const undated = (el, text, days, snap) => {
    const linked = days.length ? linkDay(el, text) : null;
    if (linked != null) return days.includes(linked) ? '' : dates.iso(linked);
    if (!snap || !days.length || dates.datesIn(text, todayDay).length || dates.shortDates(text, todayDay).length) return '';
    const named = dates.weekdaysIn(text, todayDay, days).filter((d) => days.includes(d));
    const slot = SLOT_ROLES.has(el.role) && dates.timesIn(text).length > 0; // a slot, or a send whose form holds one
    const shown = [...new Set(pageDays(snap))].sort((a, b) => a - b);
    if (!(named.length || slot) || !shown.length || shown.some((d) => days.includes(d))) return '';
    const same = shown.find((d) => days.some((w) => dates.weekdayOf(w) === dates.weekdayOf(d)));
    return same != null ? dates.iso(same) : named.length ? '' : dates.iso(shown[0]);
  };
  // The page's text writes the day and its free times after it ("Di 22.12. 14:30 frei | Mi 23.12."), its slot buttons only
  // the time (MSI round 13, zh W02: "Nächste Woche" was not refused, the buttons had no date): a time after the wanted day,
  // before the next date, that is not marked as taken. Each time has its own mark ("08:00 belegt 14:30 frei", MSI 18 Dec
  // 2026: one "belegt" made the whole day count as full); a range is one time, a mark before the first time is the day's.
  const TAKEN = /ausgebucht|belegt|besetzt|vergeben|booked|full|taken|unavailable|complet|esaurit|agotad|dolu|\u5df2\u6ee1|\u7ea6\u6ee1|\u5df2\u7ea6|\u6e80\u5e2d|\u0645\u062d\u062c\u0648\u0632/iu;
  const DATE_AT = /\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[./]\d{1,2}\.?(?:\d{2,4})?|\d{1,2}\u6708\d{1,2}[\u65e5\u53f7]/gu;
  const RANGE = /\d{1,2}[:.]\d{2}\s*(?:-|\u2013|~|\u81f3|\bbis\b|\bto\b)\s*(?=\d{1,2}[:.]\d{2})/giu;
  const textSlotOn = (snap, days) => {
    const t = String(snap.text || '');
    const at = [...t.matchAll(DATE_AT)];
    return at.some((m, k) => {
      const day = [...dates.datesIn(m[0], todayDay), ...dates.shortDates(m[0], todayDay)];
      if (!day.some((d) => days.includes(d))) return false;
      const part = t.slice(m.index + m[0].length, k + 1 < at.length ? at[k + 1].index : t.length);
      const [head, ...slots] = part.replace(RANGE, '').split(/(?<!\d)(?=\d{1,2}[:.]\d{2}(?!\d))/);
      if (!slots.length) return dates.timesIn(head).length > 0 && !TAKEN.test(head);
      return !TAKEN.test(head) && slots.some((x) => dates.timesIn(x).length > 0 && !TAKEN.test(x));
    });
  };
  return {
    // an answer of the user to ask_user: its exact times (they are wanted from now on through dateTexts too)
    answer(text) { for (const x of dates.timesIn(text)) if (!x.ranged && !answered.includes(x.time)) answered.push(x.time); },
    // The final answer of a task that books, while nothing was sent, says none of the times the user named: told once
    // (MSI round 13, zh W02: "you gave no other acceptable time", though the user had said 14:30 and it was free).
    lost(answer, sent) {
      if (!sendTask || sent || toldLost || !answered.length || dates.timesIn(answer).some((x) => answered.includes(x.time))) return '';
      toldLost = true;
      history.push(`refused: the answer leaves out the time the user named (${answered.join(', ')})`);
      return NOTES.userTime(answered.join(' or '), listed(wantedDays()));
    },
    // text: what names the day (a slot with its column, the form of a send, a typed value); timeText: what names its time
    // snap: the page, for a slot that names no date of its own
    other(el, text, timeText = text, snap = null) {
      if (!sendTask) return '';
      const label = short(el.label, 60);
      const days = wantedDays();
      const other = dates.otherDate(text, days, todayDay) || undated(el, text, days, snap);
      if (other) {
        history.push(`refused: "${label}" is on ${other}, not on the date the task asks for`);
        return `"${label}" is on ${other}, but the task asks for ${listed(days)}. It was NOT chosen. Going back to the wanted day or week is allowed. If the date the user asked for is not available, list the nearest available options and call ask_user to ask which one the user wants. Never choose another date yourself.${++refusals >= 2 ? ' Call ask_user now.' : ''}`;
      }
      const times = dates.taskTimes(dateTexts);
      const at = dates.otherTime(timeText, times);
      if (!at) return '';
      history.push(`refused: "${label}" is at ${at}, not at the time the task asks for`);
      return `"${label}" is at ${at}, but the task asks for ${times.join(' or ')}${days.length ? ` on ${listed(days)}` : ''}. It was NOT chosen. If that time is not free, call ask_user and list the free times; if the user chooses none, call finish and say plainly that ${times.join(' or ')} was not available and that nothing else was booked. Never choose another time yourself.${++refusals >= 2 ? ' Call ask_user now.' : ''}`;
    },
    shown(page) {
      const days = sendTask ? wantedDays() : [];
      if (!days.length) return '';
      for (const e of page.elements) {
        if (!e.chosen && !(e.form && e.value && !isPersonalField(e))) continue;
        const other = dates.otherDate(`${e.context || ''} ${e.label} ${e.value || ''}`, days, todayDay);
        if (!other || shownOther.has(other)) continue;
        shownOther.add(other);
        history.push(`the form shows ${other}, not the date the task asks for`);
        return NOTES.otherDay(short(e.value || e.label, 60), other, listed(days));
      }
      return '';
    },
    // A step back right after a step forward: allowed only when a wanted day is earlier than every day the page shows. A
    // step forward in a task that books: not while the page shows a wanted day and none is later than its days.
    move(el, snap) {
      const dir = checks.moveDirection(el.label);
      if (!dir) return '';
      const days = wantedDays();
      const shown = pageDays(snap);
      if (dir === 'forward') {
        // once per page, and only when it shows the wanted day and the wanted time too: a full day may send the model on;
        // without an exact time, a slot on the wanted day (MSI round 13, zh W02: "上午" only)
        const times = dates.taskTimes(dateTexts);
        const here = times.length ? dates.timesIn(`${snap.text} ${snap.elements.map((e) => e.label).join(' ')}`).some((x) => times.includes(x.time)) : slotOn(snap, days) || textSlotOn(snap, days);
        if (!sendTask || !here || skipped.has(snap.url) || !days.some((d) => shown.includes(d)) || days.some((d) => d > Math.max(...shown))) { lastMove = dir; return ''; }
        skipped.add(snap.url);
        history.push(`refused: "${short(el.label, 40)}" goes past ${listed(days)}, which this page shows`);
        return `"${short(el.label, 40)}" was NOT clicked: this page shows ${listed(days)}${times.length ? ` and ${times.join(' or ')}, the day and the time` : ' with free times, the day'} the task asks for. Look at ${times.length ? 'that slot' : 'the slots of that day'} here first and choose ${times.length ? 'it if it is free' : 'one that fits the task'}. If none fits, call ask_user and say so; never choose another day or time yourself.`;
      }
      if (lastMove !== 'forward' || (days.length && shown.length && days.some((d) => d < Math.min(...shown)))) { lastMove = dir; return ''; }
      history.push(`refused: "${short(el.label, 40)}" goes back to a week already looked at`);
      return `"${short(el.label, 40)}" was NOT clicked: you came from that week already${days.length ? `, and the task asks for ${dates.iso(days[0])}${days.length > 1 ? ` to ${dates.iso(days[days.length - 1])}` : ''}` : ''}. Stay on this page: look at its days and slots, or call ask_user if none fits, or finish and say what you found.`;
    },
  };
}

module.exports = { createWhen };
