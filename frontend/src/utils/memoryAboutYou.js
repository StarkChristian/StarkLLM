// The lines of "Used in all your workspaces" on the memory page (components/MemoryAboutYou.jsx): plain values from
// /auth/me and /letters/profile, shortened for a glance. Empty strings where nothing is set.

export const ABOUT_CHARS = 140;  // the free text "About you" is shown up to this many characters

const clean = (v) => String(v ?? '').replace(/\s+/g, ' ').trim();

export function shorten(text, max = ABOUT_CHARS) {
  const s = clean(text);
  if (s.length <= max) return s;
  return `${s.slice(0, max - 1).trimEnd()}…`;
}

/** {language, callMe, about, address}: languageName(code) gives the name of a fixed answer language. */
export function aboutYouLines(me, profile, languageName = (c) => c) {
  const m = me || {};
  const p = profile || {};
  const code = clean(m.answer_language);
  const place = [clean(p.postal_code), clean(p.city)].filter(Boolean).join(' ');
  return {
    language: code ? languageName(code) : '',
    callMe: clean(m.call_me),
    about: shorten(m.profile_context),
    address: [clean(p.full_name), clean(p.street), place, clean(p.country)].filter(Boolean).join(', '),
  };
}
