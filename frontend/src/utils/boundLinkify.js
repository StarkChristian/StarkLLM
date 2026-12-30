// Looking for addresses in one very long piece of text takes time with the square of its length (8 seconds for 120 KB of
// "http://a.b/(http://a.b/(..."). A piece longer than this stays plain text; Markdown links in it still work.
export const LONGEST = 20000;
const LONGEST_ADDRESS = 2000;

export function boundLinkify(md) {
  const { linkify } = md;
  // linkify-it 6 (markdown-it 15) has no pretest any more; the older one has
  const pretest = typeof linkify.pretest === 'function' ? linkify.pretest.bind(linkify) : null;
  const test = linkify.test.bind(linkify);
  const match = linkify.match.bind(linkify);
  if (pretest) linkify.pretest = (text) => text.length <= LONGEST && pretest(text);
  linkify.test = (text) => text.length <= LONGEST && test(text);
  linkify.match = (text) => (text.length <= LONGEST ? match(text) : null);
  // asked at every "://" with all the rest of the text: an address longer than this is none
  const matchAtStart = linkify.matchAtStart.bind(linkify);
  linkify.matchAtStart = (text) => {
    const m = matchAtStart(text.length > LONGEST_ADDRESS ? text.slice(0, LONGEST_ADDRESS) : text);
    return m && text.length > LONGEST_ADDRESS && m.lastIndex >= LONGEST_ADDRESS ? null : m;
  };
  return md;
}
