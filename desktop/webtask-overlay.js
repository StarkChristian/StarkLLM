// The transparent view above the page while the AI works (webtask.js): the user's clicks and scrolling end here and the
// strip asks "Do you want to take over?". The task's own input goes straight to the page below.
for (const name of ['pointerdown', 'wheel', 'contextmenu', 'dragover', 'drop']) {
  window.addEventListener(name, (e) => {
    e.preventDefault();
    window.starkllmOverlay.input();
  }, { passive: false, capture: true });
}
