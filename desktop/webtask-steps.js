// Lucy's line in the bar page: the step she is at, the time, and the last steps when the user opens them. The list lies
// between the line and the page, in space webtask.js gives it (webtask-frame.js, STEPS): never over the page. What it
// says comes from webtask-line.js. Uses el, words, $ and bar of webtask-bar.js, built with textContent.
/* global el, words, $, bar */

let lineStart = 0; // when the task began, by the clock of this page
let lineTimer = null;
const clock = (ms) => { const s = Math.max(0, Math.floor(ms / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
const localDigits = (text) => { try { const f = new Intl.NumberFormat(document.documentElement.lang); return text.replace(/\d/g, (d) => f.format(Number(d))); } catch { return text; } };
function tick() { $('aiTime').textContent = localDigits(clock(Date.now() - lineStart)); }

function showSteps(s) {
  const on = Boolean(s.line) && s.frame.mode !== 'off';
  const open = on && s.frame.steps > 0;
  $('aiMore').classList.toggle('hide', !on);
  $('aiMore').setAttribute('aria-expanded', String(open));
  $('aiMore').title = open ? words.hideSteps : words.showSteps;
  $('aiTime').classList.toggle('hide', !on);
  $('aiTime').title = words.runningFor;
  $('aiSteps').classList.toggle('hide', !open);
  clearInterval(lineTimer);
  if (!on) return;
  lineStart = Date.now() - s.line.since;
  tick();
  // a second is drawn only while the window is seen
  lineTimer = setInterval(() => { if (!document.hidden) tick(); }, 1000);
  if (!open) return;
  $('aiSteps').style.height = `${s.frame.steps}px`;
  $('aiSteps').classList.toggle('user', s.frame.mode === 'user');
  $('aiSteps').style.top = `${$('aiStrip').offsetTop + $('aiStrip').offsetHeight}px`;
  $('aiSteps').setAttribute('aria-label', words.lastSteps);
  $('aiSteps').replaceChildren(...(s.line.steps.length
    ? s.line.steps.map((x) => el('li', { title: x.text }, el('i', {}, localDigits(String(x.n))), el('span', { dir: 'auto' }, x.text)))
    : [el('li', {}, words.noSteps)]));
}
window.showSteps = showSteps; // webtask-bar.js calls it with every state
document.getElementById('aiMore').onclick = () => bar.act('task-steps');
