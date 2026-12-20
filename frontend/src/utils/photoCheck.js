// The line "Read from a picture: please check …" (backend services/photo_check.py). The engine keeps with an answer the
// pictures its figures may come from (photo_check); the line stands at the first answer of the chat about a picture, not
// under every further one, except an answer with a number that was hard to read (photo_unsure): it is named each time. The sources window says it for each answer that used a photo or scan.

const PICTURE = /\((?:OCR|Vision)\)\)?$/;

// the positions of the answers that show the line
export function photoCheckRows(messages) {
  const told = new Set();
  const rows = new Set();
  (messages || []).forEach((m, i) => {
    const fresh = (m.role === 'assistant' && Array.isArray(m.photoCheck) ? m.photoCheck : []).filter((p) => !told.has(p));
    if (!fresh.length && !(m.role === 'assistant' && m.photoUnsure?.length)) return;
    fresh.forEach((p) => told.add(p));
    rows.add(i);
  });
  return rows;
}

const MANY = '*'; // services/ocr_numbers.py: many numbers of that page are uncertain
const MOST_NAMED = 30;

// what the line says about numbers that were hard to read: their names, and whether they are many. Too many to name
// them all: only that they are many.
export function unsureParts(numbers) {
  const named = (numbers || []).filter((n) => n !== MANY);
  const tooMany = named.length > MOST_NAMED;
  return { named: tooMany ? [] : named, many: tooMany || named.length < (numbers || []).length };
}

// the numbers as a list, each with its own direction (an account number in a Persian sentence)
export function listed(numbers) {
  return numbers.map((n) => `\u2068${n}\u2069`).join(' · ');
}

// the numbers of these passages that were hard to read (evidence of api/chat.py)
export function unsureIn(evidence) {
  return [...new Set((evidence || []).flatMap((e) => e.unsure || []))];
}

// one of these source labels was read from a picture ("bill.jpg (Image (OCR))")
export function readFromPicture(labels) {
  return (labels || []).some((l) => PICTURE.test(String(l || '').trim()));
}
