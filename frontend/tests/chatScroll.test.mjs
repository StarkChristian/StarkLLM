// 2.8.3: the chat stands still while the user reads a growing answer, and follows again at the end (utils/chatScroll.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AT_END_PX, distanceToEnd, followsAfterScroll, messageElement, scrollToEnd, scrollToMessage, topFor } from '../src/utils/chatScroll.js';

// a scroll box like the browser's: scrollTop stays inside it
function makeBox({ height = 500, content = 2000, top = 0 } = {}) {
  const box = {
    clientHeight: height, scrollHeight: content, calls: [],
    get scrollTop() { return top; },
    set scrollTop(v) { top = Math.max(0, Math.min(v, this.scrollHeight - this.clientHeight)); },
    scrollTo({ top: to, behavior }) { this.calls.push(behavior); this.scrollTop = to; },
    getBoundingClientRect: () => ({ top: 100, height }),
  };
  return box;
}
// the chat as useChatFollow drives it: the answer grows, the reader scrolls
function reader(box) {
  let following = true, last = box.scrollTop;
  const look = () => { following = followsAfterScroll(following, last, box); last = box.scrollTop; };
  return {
    grow(px) { box.scrollHeight += px; look(); if (following) { scrollToEnd(box); last = box.scrollTop; } },
    scroll(px) { box.scrollTop += px; look(); },
    scrollUnseen(px) { box.scrollTop += px; }, // the browser has not reported it yet when the next word comes
    get following() { return following; },
  };
}

test('at the end the answer is followed', () => {
  const box = makeBox({ top: 1500 }); const r = reader(box);
  for (let i = 0; i < 20; i++) r.grow(30);
  assert.equal(distanceToEnd(box), 0);
});

test('a reader further up is never moved, however much is written', () => {
  const box = makeBox({ top: 1500 }); const r = reader(box);
  r.scroll(-600);
  const at = box.scrollTop;
  for (let i = 0; i < 200; i++) r.grow(30);
  assert.equal(box.scrollTop, at);
});

test('the first small step up is enough, also when the next word comes before the browser reports it', () => {
  for (const step of ['scroll', 'scrollUnseen']) {
    const box = makeBox({ top: 1500 }); const r = reader(box);
    r[step](-5);
    const at = box.scrollTop;
    r.grow(30); r.grow(30);
    assert.equal(box.scrollTop, at, step);
  }
});

test('back near the end it follows again; a step down in the middle is not the end', () => {
  const box = makeBox({ top: 1500 }); const r = reader(box);
  r.scroll(-600);
  r.scroll(200);
  assert.equal(r.following, false);
  r.scroll(400 - AT_END_PX);
  assert.equal(r.following, true);
  r.grow(100);
  assert.equal(distanceToEnd(box), 0);
});

test('when text goes away at the end (a note of the answer), the chat still follows', () => {
  const box = makeBox({ top: 1500 }); const r = reader(box);
  box.scrollHeight -= 80; box.scrollTop += 0; // the browser keeps it inside the box
  r.grow(0);
  assert.equal(r.following, true);
});

test('one message is found by its key and comes into view; an unknown key moves nothing', () => {
  const box = makeBox({ top: 800 });
  const message = { getBoundingClientRect: () => ({ top: 100 - 300, height: 60 }) };
  const anchor = { getAttribute: () => 'id-7', firstElementChild: message };
  box.querySelectorAll = () => [anchor];
  assert.equal(messageElement(box, 'id-7'), message);
  assert.equal(topFor(box, message), 800 - 300 - 16);
  assert.equal(topFor(box, message, { center: true }), 800 - 300 - 220);
  assert.equal(scrollToMessage(box, 'id-7'), true);
  assert.equal(box.scrollTop, 484);
  assert.equal(scrollToMessage(box, 'id-8'), false);
  assert.equal(box.scrollTop, 484);
});

test('less motion: jumps, no gliding', () => {
  const saved = globalThis.window;
  try {
    for (const [matches, behavior] of [[true, 'instant'], [false, 'smooth']]) {
      globalThis.window = { matchMedia: () => ({ matches }) };
      const box = makeBox();
      scrollToEnd(box, { smooth: true });
      assert.deepEqual(box.calls, [behavior]);
    }
  } finally {
    if (saved === undefined) delete globalThis.window; else globalThis.window = saved;
  }
});

test('the chat page uses it: no jump to the end of its own, every message can be reached, the button is there', () => {
  const src = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /scrollTop\s*=/);
  assert.match(src, /ref=\{follow\.boxRef\}\s+onScroll=\{follow\.onScroll\}/);
  assert.match(src, /data-message-key=\{messageKey\(msg, i\)\}/);
  assert.match(src, /follow\.away && <NewestButton onClick=\{follow\.toNewest\}/);
});

test('an older answer is not written anew with every word: a selection in it stays', () => {
  const chat = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(chat, /dangerouslySetInnerHTML/);
  assert.match(readFileSync(new URL('../src/components/RenderedText.jsx', import.meta.url), 'utf8'), /React\.memo\(/);
});

test('a near message is glided to, a far one is there at once', () => {
  const box = makeBox({ content: 9000, top: 8500 });
  const at = (px) => ({ getAttribute: () => 'k', firstElementChild: { getBoundingClientRect: () => ({ top: 100 + px, height: 50 }) } });
  box.querySelectorAll = () => [at(-1000)];
  scrollToMessage(box, 'k');
  box.querySelectorAll = () => [at(-6000)];
  scrollToMessage(box, 'k');
  assert.deepEqual(box.calls, ['smooth', 'instant']);
});

test('the chat list does not scroll sideways: the title for a screen reader stays inside its row', () => {
  const css = readFileSync(new URL('../src/components/Sidebar.module.css', import.meta.url), 'utf8');
  const rule = css.match(/\n\.chatTitleText \{([^}]*)\}/)[1];
  // .sr-only is placed freely (position: absolute): only a row that is its reference and hides what is too long keeps it
  assert.match(rule, /position: relative;/);
  assert.match(rule, /overflow: hidden;/);
});
