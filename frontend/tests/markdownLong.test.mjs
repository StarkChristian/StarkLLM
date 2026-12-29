import test from 'node:test';
import assert from 'node:assert/strict';
import MarkdownIt from 'markdown-it';

// a text of hundreds of KB (a letter, an answer) does not freeze the window
test('long and unclosed Markdown is rendered in a moment', () => {
  const md = new MarkdownIt({ html: false, linkify: true, typographer: true });
  for (const [name, text] of [['reference', '[a' + 'b\n'.repeat(100000)], ['title of a reference', '[a]: b "' + 'c\n'.repeat(100000)], ['brackets', '['.repeat(60000)], ['images', '!['.repeat(30000)], ['quotes', '"a '.repeat(25000)], ['stars', '*a '.repeat(20000)]]) {
    const t0 = Date.now();
    md.render(text);
    assert.ok(Date.now() - t0 < 1500, `${name}: ${Date.now() - t0} ms`);
  }
});

test('very long text with addresses is rendered in a moment, and addresses in normal text are links', async () => {
  const { boundLinkify, LONGEST } = await import('../src/utils/boundLinkify.js');
  const md = new MarkdownIt({ html: false, linkify: true, typographer: true });
  md.linkify.set({ fuzzyLink: false, fuzzyEmail: false });
  boundLinkify(md);
  for (const unit of ['http://a.b/(', 'http://a.b/', 'http://a.b/["', 'mailto:a@', '//a.b/(']) {
    const t0 = Date.now();
    md.render(unit.repeat(Math.floor(240000 / unit.length)));
    md.render((unit.repeat(Math.floor((LONGEST - 10) / unit.length)) + '\n\n').repeat(3));
    assert.ok(Date.now() - t0 < 4000, `${unit}: ${Date.now() - t0} ms`);
  }
  assert.match(md.render('See https://example.org/a and [b](https://example.org/b).'), /href="https:\/\/example\.org\/a".*href="https:\/\/example\.org\/b"/s);
  assert.match(md.render('x'.repeat(30000) + ' [b](https://example.org/b)'), /href="https:\/\/example\.org\/b"/);
});

// newer link finders (linkify-it 6) have no pretest(); older ones do: the limit applies to what exists
test('the length limit works with a link finder that has no pretest', async () => {
  const { boundLinkify, LONGEST } = await import('../src/utils/boundLinkify.js');
  const seen = [];
  const linkify = { test: (t) => { seen.push('test'); return true; }, match: () => [{}], matchAtStart: () => null };
  boundLinkify({ linkify });
  assert.equal('pretest' in linkify, false);
  assert.equal(linkify.test('a'), true);
  assert.equal(linkify.test('a'.repeat(LONGEST + 1)), false);
  assert.equal(linkify.match('a'.repeat(LONGEST + 1)), null);
  const old = { pretest: () => true, test: () => true, match: () => [{}], matchAtStart: () => null };
  boundLinkify({ linkify: old });
  assert.equal(old.pretest('a'.repeat(LONGEST + 1)), false);
});
