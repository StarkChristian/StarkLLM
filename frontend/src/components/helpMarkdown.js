// The markdown of the help (HelpCentre.jsx, HelpAsk.jsx): rendered without HTML, "## Title {#id}" gets its id, help:
// links open another article (data-help), nothing else is a link (the help never sends anyone to the internet).
import MarkdownIt from 'markdown-it';
import { headingAnchor } from '../utils/help';
import { cjkEmphasis } from '../utils/markdownCjk';

// The help text is ours, but it is still rendered without HTML; "## Title {#id}" gets the id, help: links open
// another article, nothing else is a link (the help never sends anyone to the internet).
export function helpMarkdown() {
  const md = cjkEmphasis(new MarkdownIt({ html: false, linkify: false, typographer: false }));
  md.core.ruler.push('help_anchors', (state) => {
    const tokens = state.tokens;
    for (let i = 0; i < tokens.length; i++) {
      const tok = tokens[i];
      if (tok.type !== 'heading_open') continue;
      // the article title is a heading of the dialog's level 3, so "##" in the file is a level 4 here
      const level = Math.min(6, Number(tok.tag.slice(1)) + 2);
      tok.tag = `h${level}`;
      const close = tokens.slice(i).find((x) => x.type === 'heading_close');
      if (close) close.tag = `h${level}`;
      const inline = tokens[i + 1];
      const { id } = headingAnchor(inline.content);
      if (!id) continue;
      tok.attrSet('id', `help-sec-${id}`);
      tok.attrSet('tabindex', '-1');
      const last = inline.children[inline.children.length - 1];
      if (last && last.type === 'text') last.content = headingAnchor(last.content).text.trimEnd();
    }
  });
  const renderToken = (tokens, idx, options, env, self) => self.renderToken(tokens, idx, options);
  md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
    const tok = tokens[idx];
    const href = tok.attrGet('href') || '';
    if (href.startsWith('help:')) {
      tok.attrs = [['href', '#'], ['data-help', href.slice(5)]];
      return renderToken(tokens, idx, options, env, self);
    }
    tok.attrs = [];
    tok.tag = 'span';
    return renderToken(tokens, idx, options, env, self);
  };
  md.renderer.rules.link_close = (tokens, idx, options, env, self) => {
    const open = [...tokens.slice(0, idx)].reverse().find((x) => x.type === 'link_open');
    if (open && open.tag === 'span') tokens[idx].tag = 'span';
    return renderToken(tokens, idx, options, env, self);
  };
  return md;
}
