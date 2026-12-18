// Web tasks: the day and the time a task asks for, as guards of the loop (webtask-core.js; moved out of it for its line
// budget). The dates come from webtask-dates.js. Each guard returns the note to the model when a step is refused, else ''.
//  * other: a slot, a typed value or a send on another date than the task asks for (MSI test 16 Dec 2026), or at another
//    time (MSI round 12, zh W02: "下周二 14:30", and after "I have no more information" the model booked 29.12. 08:30 itself);
//  * shown: the page's form shows another day after a click (MSI round 6, en W01), told once per day;
//  * move: a step back to a week already looked at (MSI round 8, W03), and a step to the next week while the page shows the
//    day and the time the task asks for, once per page (MSI round 12, zh W02: "Nächste Woche" at once, 22.12. 14:30 was free on the first page).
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
  const wantedDays = () => dates.taskDates(dateTexts, todayDay);
  const listed = (days) => days.map(dates.iso).join(' or ');
  const pageDays = (snap) => [...dates.datesIn(`${snap.text} ${snap.elements.map((e) => `${e.context || ''} ${e.label}`).join(' ')}`, todayDay), ...dates.shortDates(snap.text, todayDay)];
  return {
    // text: what names the day (a slot with its column, the form of a send, a typed value); timeText: what names its time
    other(el, text, timeText = text) {
      if (!sendTask) return '';
      const label = short(el.label, 60);
      const days = wantedDays();
      const other = dates.otherDate(text, days, todayDay);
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
        // once per page, and only when it shows the wanted day and the wanted time too: a full day may send the model on
        const times = dates.taskTimes(dateTexts);
        const here = times.length && dates.timesIn(`${snap.text} ${snap.elements.map((e) => e.label).join(' ')}`).some((x) => times.includes(x.time));
        if (!sendTask || !here || skipped.has(snap.url) || !days.some((d) => shown.includes(d)) || days.some((d) => d > Math.max(...shown))) { lastMove = dir; return ''; }
        skipped.add(snap.url);
        history.push(`refused: "${short(el.label, 40)}" goes past ${listed(days)}, which this page shows`);
        return `"${short(el.label, 40)}" was NOT clicked: this page shows ${listed(days)} and ${times.join(' or ')}, the day and the time the task asks for. Look at that slot here first and choose it if it is free. If it is not free, call ask_user and say so; never choose another day or time yourself.`;
      }
      if (lastMove !== 'forward' || (days.length && shown.length && days.some((d) => d < Math.min(...shown)))) { lastMove = dir; return ''; }
      history.push(`refused: "${short(el.label, 40)}" goes back to a week already looked at`);
      return `"${short(el.label, 40)}" was NOT clicked: you came from that week already${days.length ? `, and the task asks for ${dates.iso(days[0])}${days.length > 1 ? ` to ${dates.iso(days[days.length - 1])}` : ''}` : ''}. Stay on this page: look at its days and slots, or call ask_user if none fits, or finish and say what you found.`;
    },
  };
}

module.exports = { createWhen };
