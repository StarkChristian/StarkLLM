// The transparent view above the page while the AI works (webtask.js): the user's clicks and scrolling end here and the
// strip asks "Do you want to take over?". The task's own input goes straight to the page below.
for (const name of ['pointerdown', 'wheel', 'contextmenu', 'dragover', 'drop']) {
  window.addEventListener(name, (e) => {
    e.preventDefault();
    window.starkllmOverlay.input();
  }, { passive: false, capture: true });
}

// the AI's pointer: 'move' (from where it is, or from a place, in ms), 'click' (a ripple), 'typing' (on, off), 'hide'
const pointer = document.getElementById('pointer');
const ripple = document.getElementById('ripple');
const place = (x, y, ms) => {
  pointer.style.transition = ms ? `transform ${ms}ms cubic-bezier(.35, 0, .2, 1)` : 'none';
  pointer.style.transform = `translate(${x}px, ${y}px)`;
};
window.starkllmOverlay.onPointer((p) => {
  if (p.type === 'typing') { pointer.classList.toggle('typing', Boolean(p.on)); return; }
  if (p.type === 'click') { ripple.classList.remove('on'); void ripple.offsetWidth; ripple.classList.add('on'); return; }
  pointer.classList.remove('typing');
  if (p.type === 'hide') { pointer.classList.add('hide'); ripple.classList.remove('on'); return; }
  if (pointer.classList.contains('hide')) {
    place(p.fromX, p.fromY, 0);
    pointer.classList.remove('hide');
    void pointer.offsetWidth; // the start counts before the glide
  }
  place(p.x, p.y, p.ms);
});
