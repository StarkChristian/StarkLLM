// A question about an image (a vision model of the local Ollama answers), and a question the engine refused because the
// session had ended. Moved out of App.jsx as they were (2.11 split).
import { t, language } from '../i18n';
import { newTurnId, patchTurn, questionTurn, withoutTurn, withQuestionId } from '../utils/chatTurn';
import { UI_LOCALE } from '../utils/locale';
import { sizeText } from '../utils/modelFit';

export function useImageQuestion({ setMessages, sessionEnded, activeWorkspace, setImageFollowUp, answers, activeChatId, viewRef, activeChatIdRef, currentModel,
  getHeaders, showChatOf, refreshAnswerSources }) {
  // the session had ended when this question came to the engine: it leaves the chat and goes back into the message box
  const refusedQuestion = async (answer) => {
    answer.failed = true;
    setMessages(prev => withoutTurn(prev, answer.turnId));
    await sessionEnded({ question: answer.stopped ? null : Object.assign(answer.asked, { chatId: answer.chatId }) });
  };

  // ── A question about an image (docs/roadmap-2026-12.md, R2): a vision model of the local Ollama answers ──
  // followUp: a question about the image of the question before ({ question, answer } of that one)
  const handleImageQuestion = async (text, file, followUp = null) => {
    if (!activeWorkspace) {
      setMessages(prev => [...prev, { role: 'assistant', content: t('Please create or select a workspace first.') }]);
      return;
    }
    setImageFollowUp(null);
    const turnId = newTurnId();
    const question = String(text || '').trim();
    setMessages(prev => [...prev.map(m => (m.compare ? { ...m, compare: null } : m)),
      { role: 'user', content: question || t('Describe this image.'), turnId: questionTurn(turnId), image: URL.createObjectURL(file), imageName: file.name || '', imageFile: file, timestamp: new Date() },
      { role: 'assistant', content: '', timestamp: new Date(), turnId }]);
    const setAnswer = (content, extra = {}) => setMessages(prev => patchTurn(prev, turnId, { content, ...extra }));
    if ((localStorage.getItem('llm_provider') || 'ollama') !== 'ollama') {
      setAnswer(t('Questions about images use a local AI model on this computer. Choose a local model (Ollama) in the model list.'));
      return;
    }
    const answer = answers.begin({ turnId, chatId: activeChatId, view: viewRef.current });
    answer.workspaceId = activeWorkspace.id;
    answer.asked = { text: question, file, workspaceId: activeWorkspace.id, chatId: activeChatId };
    try {
      await answers.settled(answer);
      if (answer.stopped) return;
      if (!answer.chatId && answer.view === viewRef.current) answer.chatId = activeChatIdRef.current;
      const form = new FormData();
      form.append('workspace_id', String(activeWorkspace.id));
      if (answer.chatId) form.append('chat_id', String(answer.chatId));
      form.append('request_id', answer.turnId);
      form.append('message', question || t('Describe this image.'));
      if (currentModel) form.append('model', currentModel);
      form.append('language', language());
      if (followUp && followUp.question && followUp.answer) {
        form.append('previous_question', String(followUp.question).slice(0, 4000));
        form.append('previous_answer', String(followUp.answer).slice(0, 20000));
      }
      form.append('image', file, file.name || 'image.png');
      const res = await fetch('/api/v1/chat/image', { method: 'POST', headers: getHeaders(), body: form, signal: answer.controller.signal });
      if (res.status === 401) { await refusedQuestion(answer); return; }
      answer.received = true;
      if (res.status === 409) {
        const j = await res.json().catch(() => ({}));
        setAnswer(t('None of the installed AI models can see images. Install a vision model, for example {model} ({size}), in the model list, then ask again.', { model: (j.detail && j.detail.suggest) || 'qwen2.5vl:7b', size: sizeText((j.detail && j.detail.size_bytes) || 6e9, UI_LOCALE) }));
        return;
      }
      if (res.status === 400) { setAnswer(t('This image cannot be used. Use a PNG, JPEG, WebP or GIF image of up to 20 MB.')); return; }
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      answer.questionId = parseInt(res.headers.get('X-Question-ID'), 10) || null;
      setMessages(prev => withQuestionId(prev, turnId, answer.questionId));
      const chatIdHeader = res.headers.get('X-Chat-ID');
      if (chatIdHeader && !answer.chatId) showChatOf(answer, parseInt(chatIdHeader, 10));
      const imageChatId = chatIdHeader ? parseInt(chatIdHeader, 10) : answer.chatId;
      const used = decodeURIComponent(res.headers.get('X-Image-Model') || '');
      const answerLanguage = res.headers.get('X-Answer-Language') || null;
      const imageCloudHost = res.headers.get('X-Cloud-Provider') || null;   // a cloud model of Ollama read the picture
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let full = '';
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        full += decoder.decode(value, { stream: true });
        if (answer.stopped) return;
        answer.text = full;
        setAnswer(full);
      }
      if (answer.stopped) return;
      setAnswer(full || t('The question about the image could not be answered.'), { answerLanguage, ...(used ? { imageModel: used } : {}), ...(full && imageCloudHost ? { cloudHost: imageCloudHost } : {}) });
      if (full.trim()) refreshAnswerSources(imageChatId, full, turnId);
      // the next question in this chat is about the same image, until the user removes it or leaves the chat
      if (full.trim() && imageChatId) {
        setImageFollowUp({ file, name: file.name || '', chatId: imageChatId, question: question || t('Describe this image.'), answer: full, cloudHost: imageCloudHost });
      }
    } catch (err) {
      if (!answer.stopped) {
        answer.failed = true;
        console.error('Image question error:', err);
        setAnswer(t('The question about the image could not be answered.'));
      }
    } finally {
      answers.end(answer);
      // Stopped (or without an answer): the image stays with the next question of this chat, which goes to the vision
      // model with it. 2.8, Topol: after Stop the image was gone, the next question ("Is this letter a scam?") was
      // searched in the documents, where the image never is, and got "No passage in your documents answers this well".
      if (answer.stopped) {
        answers.settled(answer).then(() => {
          if (answer.chatId && answer.view === viewRef.current) {
            setImageFollowUp((f) => f || { file, name: file.name || '', chatId: answer.chatId, question: '', answer: '' });
          }
        });
      }
    }
  };

  return { refusedQuestion, handleImageQuestion };
}
