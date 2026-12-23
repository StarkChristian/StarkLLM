import React from 'react';
import { Globe } from 'lucide-react';
import { tIn } from '../i18n';
import { isolate } from '../utils/bidi';
import { searchServiceName } from '../utils/searchKey';
import { searchKeyProblem } from '../utils/searchKeyText';

// Under an answer with web search and the user's own key (docs/search-key.md): which service was asked and that its pages
// are not kept, or why it did not work and that the usual search was used.
export default function WebServiceNote({ own, lang, styles }) {
  if (!own || (!own.reason && !own.found)) return null;
  return (
    <div className={styles.sourceGroup} role={own.reason ? 'status' : undefined}>
      <Globe size={11} className={styles.sourceIcon} aria-hidden="true" />
      <span>{own.reason
        ? `${searchKeyProblem(lang, own.reason, own.service)} ${tIn(lang, 'StarkLLM searched the web without your key instead.')}`
        : tIn(lang, 'Searched with {service}. The pages found are not kept with the chat: the service does not allow it.', { service: isolate(searchServiceName(own.service)) })}</span>
    </div>
  );
}
