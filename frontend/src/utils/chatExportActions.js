// The export buttons of the chat page: the whole chat, or one question with its answer (App.jsx).
import { exportChat } from './chatExport';
import { exportItems, exportTitle, saveAsWord, saveAsPdf } from './exportDocs';
import { readableSource } from './sources';
import { UI_LOCALE } from './locale';
import { serverDate } from './time';
import { t, language } from '../i18n';

export function chatExportActions({ messages, chats, activeChatId, getHeaders, toast }) {
  // Word and PDF (docs/roadmap-2026-12.md, R1): a whole chat, or one question with its answer
  const exportAsDocument = async (format, title, msgs) => {
    const items = exportItems(msgs, UI_LOCALE, serverDate, readableSource); // engine times are UTC: shown in local time like the chat
    if (!items.length) return;
    const args = {
      title: exportTitle(title), items, headers: getHeaders(), lang: language(), dir: document.documentElement.dir || 'ltr',
      words: { user: t('You'), assistant: 'StarkLLM', sources: t('Sources'), exported: t('Exported from StarkLLM'), ai_note: t('Created with AI assistance (StarkLLM)') },
      dateText: new Date().toLocaleDateString(UI_LOCALE),
    };
    try {
      const ok = format === 'docx' ? await saveAsWord(args) : await saveAsPdf(args);
      if (ok === false) toast.error(t('The export did not work.'));
    } catch (e) {
      console.error('Export failed:', e);
      toast.error(t('The export did not work.'));
    }
  };

  const handleExportChat = (format = 'md') => {
    if (format === 'docx' || format === 'pdf') {
      const found = chats.find(c => c.id === activeChatId)?.title;
      // a chat whose title is not written yet is named after its first question
      const firstQuestion = (messages.find(m => m.role === 'user')?.content || '').replace(/\s+/g, ' ').trim().slice(0, 60);
      const title = (!found || found === 'New Chat') ? (firstQuestion || (found ? t('New Chat') : 'StarkLLM')) : found;
      return exportAsDocument(format, title, messages);
    }
    exportChat(messages, chats, activeChatId, format, { locale: UI_LOCALE, aiNote: t('Created with AI assistance (StarkLLM)') });
  };

  const handleExportAnswer = (index, format) => {
    const answer = messages[index];
    if (!answer) return;
    const question = index > 0 && messages[index - 1].role === 'user' ? messages[index - 1] : null;
    const title = String((question ? question.content : answer.content) || 'StarkLLM').replace(/\s+/g, ' ').trim().slice(0, 60);
    return exportAsDocument(format, title, question ? [question, answer] : [answer]);
  };

  return { handleExportChat, handleExportAnswer };
}
