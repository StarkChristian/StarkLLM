// The search of Settings: it finds single settings and pages by their name, their place and everyday words for them
// ("dark" finds the colour theme, "BitLocker" the drive encryption). Pure, so the tests need no build tool.

// The same letters, however they are typed: no accents, capitals or joining marks; Arabic yeh, kaf and digits as in Persian.
export function fold(text) {
  return String(text || '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
    .replace(/\u0131/g, 'i').replace(/\u00df/g, 'ss')
    .replace(/[\u064a\u0649]/g, '\u06cc').replace(/\u0643/g, '\u06a9')
    .replace(/[\u0660-\u0669]/g, (d) => String(d.charCodeAt(0) - 0x660)).replace(/[\u06f0-\u06f9]/g, (d) => String(d.charCodeAt(0) - 0x6f0))
    .replace(/[\u200b-\u200f\u2066-\u2069\u0640]/g, '').replace(/\s+/g, ' ').trim();
}

/** items: [{ id, label, place, words }], in the order of the pages. Every word typed has to be in the item; items that
 *  have them in their name come first. null: nothing typed. */
export function searchSettings(items, query) {
  const words = fold(query).split(' ').filter(Boolean);
  if (!words.length) return null;
  const byName = [];
  const others = [];
  for (const item of items) {
    const name = fold(item.label);
    if (words.every((w) => name.includes(w))) byName.push(item);
    else {
      const all = `${name} ${fold(item.place)} ${fold(item.words)}`;
      if (words.every((w) => all.includes(w))) others.push(item);
    }
  }
  return [...byName, ...others];
}
