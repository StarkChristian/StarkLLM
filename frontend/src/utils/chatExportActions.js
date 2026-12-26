// The export buttons of the chat page: the whole chat, or one question with its answer (App.jsx).
import { exportChat } from './chatExport';
import { exportItems, exportTitle, saveAsWord, saveAsPdf } from './exportDocs';
import { exportedTitle } from './givenNames';
import { readableSource } from './sources';
import { UI_LOCALE } from './locale';
import { serverDate } from './time';
import { letterInAnswer } from './letterInAnswer';
import { letterExport, letterDirection } from './replyLetter';
import { t, tIn, language } from '../i18n';

export function chatExportActions({ messages, chats, activeChatId, getHeaders, toast, model = '' }) {
  // Word and PDF (docs/roadmap-2026-12.md, R1): a whole chat, or one question with its answer
  const exportAsDocument = async (format, title, msgs) => {
    const items = exportItems(msgs, UI_LOCALE, serverDate, readableSource); // engine times are UTC: shown in local time like the chat
    if (!items.length) return;
    const args = {
      title: exportTitle(title), items, headers: getHeaders(), lang: language(), dir: document.documentElement.dir || 'ltr',
      words: { user: t('You'), assistant: 'StarkLLM', sources: t('Sources'), exported: t('Exported from StarkLLM'), ai_note: t('Created with AI assistance (StarkLLM)'), model, kind: msgs.length === 2 ? 'chat-answer' : 'chat' },
      dateText: new Date().toLocaleDateString(UI_LOCALE),
    };
    return save(format, args);
  };

  const save = async (format, args) => {
    try {
      const ok = format === 'docx' ? await saveAsWord(args) : await saveAsPdf(args);
      if (ok === false) toast.error(t('The export did not work.'));
    } catch (e) {
      console.error('Export failed:', e);
      toast.error(t('The export did not work.'));
    }
  };

  // only the letter of an answer (letterInAnswer.js), in its own language like the reply letter window: no question,
  // no remarks of the app, no sources, no title or speaker labels above it
  const exportLetter = (format, letter) => {
    const { title, items, words } = letterExport(letter.text, letter.subject, t('Reply letter (draft)'));
    return save(format, {
      title, items, words: { ...words, sources: t('Sources'), exported: t('Exported from StarkLLM'), ai_note: tIn(letter.lang, 'Created with AI assistance (StarkLLM)'), model, kind: 'letter' },
      dateText: new Date().toLocaleDateString(UI_LOCALE), headers: getHeaders(), lang: letter.lang, dir: letterDirection(letter.lang), letter: true,
    });
  };

  const handleExportChat = (format = 'md') => {
    const title = exportedTitle(chats.find(c => c.id === activeChatId)?.title, messages, t);
    if (format === 'docx' || format === 'pdf') return exportAsDocument(format, title, messages);
    exportChat(messages, title, format, {
      locale: UI_LOCALE, lang: language(), dir: document.documentElement.dir || 'ltr', aiNote: t('Created with AI assistance (StarkLLM)'), model,
      words: { user: t('You'), sources: t('Sources'), workspace: t('Workspace'), knowledge: t('Knowledge Base'), exported: t('Exported from StarkLLM'), print: t('Print or save as PDF') },
    });
  };

  const handleExportAnswer = (index, format, letterOnly = false) => {
    const answer = messages[index];
    if (!answer) return;
    const letter = letterOnly ? letterInAnswer(answer.content) : null;
    if (letter) return exportLetter(format, letter);
    const question = index > 0 && messages[index - 1].role === 'user' ? messages[index - 1] : null;
    const title = String((question ? question.content : answer.content) || 'StarkLLM').replace(/\s+/g, ' ').trim().slice(0, 60);
    return exportAsDocument(format, title, question ? [question, answer] : [answer]);
  };

  return { handleExportChat, handleExportAnswer };
}
