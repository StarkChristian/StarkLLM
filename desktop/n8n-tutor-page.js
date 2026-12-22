// The n8n tutor (docs/n8n-tutor.md): the part that runs inside the page of n8n's editor in StarkLLM's browser window.
// It only finds things by n8n's own marks (data-test-id) as the data file of the n8n version names them
// (n8n-tutor/n8n-<version>.json), and reads what n8n shows. It never clicks or types: a found element gets a number of
// the web-task page script (webtask-page.js, window.__starkllmNumber), and webtask.js clicks and types there with
// real input events, with the AI's pointer, like every web task. It runs in the same isolated world as the web-task
// page script: n8n's page sees neither. Plain browser JavaScript, no Node, no network.
//
// A target (one entry of "targets" in the data file, with the text of the step):
//   id      the element's data-test-id
//   text    its own text, exactly (an option "7am")
//   name    { id }: an element inside it with this data-test-id has exactly the step's text ("Schedule Trigger")
//   inside  { id, has }: it is inside an element with that data-test-id (whose text contains the step's `has`)
//   input   the input field inside it
// Exactly one visible element must match; none or more than one is an honest "not found" (never a guess).

function tutorPage() {
  if (window.__starkllmTutor) return;
  const clean = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  const shown = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const byId = (root, id) => [...root.querySelectorAll(`[data-test-id="${String(id).replace(/["\\]/g, '')}"]`)];
  const within = (el, outer) => { for (let p = el; p; p = p.parentElement) if (p === outer) return true; return false; };

  // spec: { id, text?, name?: { id }, inside?: { id }, input? }; want: the step's text for `text`, `name` or `inside`
  function matches(spec, want) {
    if (!spec || typeof spec.id !== 'string') return [];
    let all = byId(document, spec.id).filter(shown);
    if (spec.text) all = all.filter((el) => clean(el.innerText) === clean(want));
    if (spec.name) all = all.filter((el) => byId(el, spec.name.id).some((n) => clean(n.innerText) === clean(want)));
    if (spec.inside) {
      const outers = byId(document, spec.inside.id).filter((o) => !spec.inside.has || clean(o.innerText).includes(clean(want)));
      all = all.filter((el) => outers.some((o) => o !== el && within(el, o)));
    }
    if (spec.input) all = all.map((el) => el.querySelector('input,textarea')).filter((x) => x && shown(x));
    return all;
  }

  // the one element of a target, numbered for a click or typing: { n } | { missing: true } | { many: k }
  function find(spec, want) {
    const all = matches(spec, want);
    if (all.length !== 1) return all.length ? { many: all.length } : { missing: true };
    return { n: window.__starkllmNumber(all[0]) };
  }

  const count = (spec, want) => matches(spec, want).length;
  const text = (spec, want) => { const all = matches(spec, want); return all.length === 1 ? String(all[0].innerText || '').slice(0, 20000) : ''; };
  // what the one field of a target holds now (read back after the typing); null when there is not exactly one field
  const value = (spec, want) => { const all = matches(spec, want); return all.length === 1 && typeof all[0].value === 'string' ? all[0].value : null; };

  // the version of this n8n as its own page says it (the release in n8n's error-report setting, "n8n@3.5.4"), the
  // path, and whether a sign-in form is shown
  function state(signinId) {
    let version = '';
    const meta = document.querySelector('meta[name="n8n:config:sentry"]');
    try {
      const release = JSON.parse(window.atob(meta ? meta.getAttribute('content') || '' : '')).release;
      const m = /^n8n@(\d+\.\d+\.\d+)/.exec(String(release || ''));
      if (m) version = m[1];
    } catch { /* not said */ }
    const signin = Boolean(signinId && byId(document, signinId).some(shown));
    return { version, path: String(window.location.pathname || ''), signin, title: String(document.title || '').slice(0, 150) };
  }

  window.__starkllmTutor = { find, count, text, value, state };
}

const TUTOR_SCRIPT = `(${tutorPage.toString()})();`;

module.exports = { TUTOR_SCRIPT, tutorPage };
