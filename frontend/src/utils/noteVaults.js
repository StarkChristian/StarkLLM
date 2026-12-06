// Settings > Notes apps and "Save to Obsidian" under an answer (backend: api/note_vaults.py, services/note_vaults.py).

export const NOTE_MAX_CHARS = 200000;
const TITLE_MAX = 80;

// A title for a new note from the answer: its first heading, else its first line, without Markdown marks.
export function noteTitleFrom(content) {
  const lines = String(content || '').split('\n').map((l) => l.trim()).filter(Boolean);
  if (!lines.length) return '';
  const heading = lines.find((l) => /^#{1,6}\s+\S/.test(l));
  let title = (heading || lines[0])
    .replace(/^#{1,6}\s+/, '')
    .replace(/^[-*+>]\s+/, '')
    .replace(/[*_`~]/g, '')
    .replace(/\[\[([^\]|]*)(?:\|([^\]]*))?\]\]/g, (_, a, b) => b || a)
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
  if (title.length > TITLE_MAX) {
    const cut = title.slice(0, TITLE_MAX);
    const space = cut.lastIndexOf(' ');
    title = `${(space > TITLE_MAX / 2 ? cut.slice(0, space) : cut).replace(/[\s.,;:!?]+$/, '')}…`;
  }
  return title;
}

// The engine's answers that the page says in the user's language (the English text is the key; the translations are
// in components/NoteVaults.jsx, vaultErrorText)
export const VAULT_ERRORS = [
  'Please choose the folder of your vault on this PC.',
  'This folder was not found on this PC.',
  "This is StarkLLM's own data folder. Please choose another folder.",
  'This folder, or a folder around or inside it, is already a knowledge source.',
  'Another account of this PC uses this folder or a folder in it.',
  'This can only be done in the StarkLLM window on this PC.',
  'The vault folder is not there right now.',
  'The note would be outside the vault.',
];
