// The formatted text of a message. Its HTML is set again only when the text itself changed: React writes it anew with
// every drawing of the chat otherwise, and while an answer grew, a selection in an older answer was lost with each word.
import React from 'react';

const RenderedText = React.memo(function RenderedText({ md, text, ...attributes }) {
  return <div {...attributes} className="bidi-text" dangerouslySetInnerHTML={{ __html: md.render(text) }} />;
});

export default RenderedText;
