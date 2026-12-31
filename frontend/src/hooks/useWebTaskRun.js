// The web task (StarkLLM does a task on websites in its own browser, desktop app) and the terminal folder: the task card,
// its replies, saving a page or a template, undo, and the run itself. Moved out of App.jsx as it was (2.11 split).
import { useEffect } from 'react';
import { t, tIn, language } from '../i18n';
import { toolModelOf } from '../utils/toolModel';
import { toolModelText } from '../utils/modelLanguageText';
import { webTaskEndText, modelNoToolsText, smallModelQuestion } from '../utils/webTaskText';
import { initialWebTask, reduceWebTask, replying as webTaskReplying, replied as webTaskReplied, webTaskBridge, previousWebTask, WEB_TASK_TAG, selfContainedTask, isUntitledChat, chatTitleOf, WEB_TASK_STOP_GRACE_MS, isEventOf, isTerminalTask } from '../utils/webTask';

export function useWebTaskRun({ activeChatId, activeChatIdRef, activeWorkspace, chats, currentModel, getHeaders, liveWebTaskRef, messages, offline,
  refreshChatList, setActiveChatId, setChats, setMessages, setStrayWebTask, setTerminalFolder, setTerminalFolderState,
  setUseTerminal, setWebTaskBusy, terminalFolder, terminalFolderKey, terminalWsRef, token, useTerminal, useWebTask,
  webTaskRunningRef, webTaskStopRef }) {
  // ── Web task: StarkLLM does the task on websites in its own browser, Lucy by StarkLLM (desktop app) ──
  const updateWebTask = (fn) => {
    const live = liveWebTaskRef.current;
    if (live) {
      live.card = { ...live.card, webTask: fn(live.card.webTask) };
      const waiting = Boolean(live.card.webTask && live.card.webTask.ask);
      setWebTaskBusy(b => (b && Boolean(b.waiting) !== waiting ? { ...b, waiting } : b));
      setMessages(prev => (prev.some(m => m.liveId === live.id) ? prev.map(m => (m.liveId === live.id ? { ...m, webTask: live.card.webTask } : m)) : prev));
      return;
    }
    setMessages(prev => {
      const msgs = [...prev];
      const k = msgs.length - 1;
      if (k < 0 || !msgs[k].webTask) return prev;
      msgs[k] = { ...msgs[k], webTask: fn(msgs[k].webTask) };
      return msgs;
    });
  };
  // the answer text of the running web task, only on its own card (the user may be in another chat)
  const setWebTaskContent = (content) => {
    const live = liveWebTaskRef.current;
    if (!live) return;
    live.card = { ...live.card, content };
    setMessages(prev => prev.map(m => (m.liveId === live.id ? { ...m, content } : m)));
  };

  const handleWebTaskReply = async (qid, answer) => {
    const bridge = webTaskBridge();
    const open = liveWebTaskRef.current?.card?.webTask?.ask || null;
    if (open && open.qid === qid && open.waiting) return; // its dialog is open: that answer counts
    // a yes that the desktop app asks again in its own dialog: the card waits and says where to answer
    updateWebTask(w => webTaskReplying(w, qid, answer));
    let r = null;
    try {
      r = bridge ? await bridge.reply(qid, answer) : null;
    } catch (e) {
      console.error('Web task reply failed:', e);
      r = { error: 'busy' }; // nobody was asked: the question is shown again
    }
    // 'busy': the desktop app had another question of its own open, so the question is shown again
    updateWebTask(w => webTaskReplied(w, qid, r, open));
  };

  // "Save this page to the workspace": the text the StarkLLM window shows, kept as a document (no new download)
  const handleSaveWebTaskPage = async () => {
    const bridge = webTaskBridge();
    if (!bridge || !activeWorkspace) return false;
    try {
      const page = await bridge.pageText();
      if (!page || page.error) return false;
      const res = await fetch(`/api/v1/documents/${activeWorkspace.id}/ingest-page`, {
        method: 'POST',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ url: page.url, title: page.title, text: page.text }),
      });
      return res.ok;
    } catch (e) {
      console.error('Saving the page failed:', e);
      return false;
    }
  };

  // "Save as a reusable web task": a template with the tag web-task (Templates in the chat), kept by the engine
  const handleSaveWebTaskTemplate = async (task) => {
    try {
      const res = await fetch('/api/v1/prompts/', {
        method: 'POST',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ title: String(task).replace(/\s+/g, ' ').trim().slice(0, 60), content: task, tags: WEB_TASK_TAG }),
      });
      return res.ok;
    } catch (e) {
      console.error('Saving the web task failed:', e);
      return false;
    }
  };

  useEffect(() => {
    const wsId = activeWorkspace ? activeWorkspace.id : 0;
    terminalWsRef.current = wsId;
    try {
      const f = JSON.parse(localStorage.getItem(terminalFolderKey(wsId)) || 'null');
      setTerminalFolderState(f && f.folder ? f : null);
    } catch {
      setTerminalFolderState(null);
    }
    setUseTerminal(false);
  }, [activeWorkspace && activeWorkspace.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleChooseTerminalFolder = async () => {
    const bridge = webTaskBridge();
    if (!bridge || !bridge.chooseFolder) return '';
    const r = await bridge.chooseFolder();
    if (r && r.ok) { setTerminalFolder({ folder: r.folder, name: r.name }); setUseTerminal(true); return 'ok'; }
    return r && r.error === 'unsuitable' ? 'unsuitable' : '';
  };

  // "Undo the file changes" of the last task with the terminal
  const handleUndoTerminal = async (taskId) => {
    const bridge = webTaskBridge();
    if (!bridge || !bridge.undo) return false;
    const r = await bridge.undo(taskId);
    if (r && r.error === 'not-latest') return 'not-latest';
    return Boolean(r && r.ok);
  };

  // retry: the task of a card again with another model that is already on this PC ("Retry with {model}"); it is a web
  // task again, whatever the switches above the message box say now
  const handleWebTask = async (text, retry = null) => {
    const bridge = webTaskBridge();
    const taskModel = (retry && retry.model) || currentModel;
    if (webTaskRunningRef.current) {
      // one task at a time; the running one (maybe in another chat) keeps its card
      setMessages(prev => [...prev.filter(m => !m.greeting), { role: 'user', content: text, timestamp: new Date() },
        { role: 'assistant', content: webTaskRunningRef.current === 'terminal' ? t('A terminal task is already running or waiting for your answer. Wait for it or stop it.')
          : t('A web task is already running. Wait for it or stop it.'), timestamp: new Date() }]);
      return;
    }
    const messagesBefore = messages;
    let taskChatId = activeChatId;
    const title = chatTitleOf(text);
    if (!taskChatId && activeWorkspace) {
      // the task gets its chat right away, so the user can leave it and come back to the running task
      try {
        const res = await fetch(`/api/v1/chat/sessions/${activeWorkspace.id}`, { method: 'POST', headers: getHeaders() });
        if (res.ok) {
          const newChat = await res.json();
          taskChatId = newChat.id;
          setChats(prev => [newChat, ...prev]);
          setActiveChatId(newChat.id);
        }
      } catch { /* the task still runs; it gets its chat when it is saved */ }
    }
    // the chat is named after the task at once, so it can be told apart from empty "New Chat"s while the task runs or
    // waits for an answer (2.5.0 acceptance test: a waiting task's chat was taken for an empty one)
    const taskChat = chats.find(c => c.id === taskChatId);
    if (taskChatId && title && (!taskChat || isUntitledChat(taskChat.title))) {
      fetch(`/api/v1/chat/session/${taskChatId}`, {
        method: 'PATCH',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ title }),
      }).then(res => {
        if (res.ok) setChats(prev => prev.map(c => (c.id === taskChatId && isUntitledChat(c.title) ? { ...c, title } : c)));
      }).catch(() => { /* the title comes when the task is saved */ });
    }
    // a follow-up continues in the same window, with the task before it and its answer; saved or repeated, it is
    // the whole task (the one before and the follow-up)
    const previous = previousWebTask(messagesBefore);
    const fullTask = selfContainedTask(text, previous, t('Follow-up:'));
    const live = {
      id: `webtask-${Date.now()}`,
      chatId: taskChatId,
      user: { role: 'user', content: text, timestamp: new Date() },
      card: null,
    };
    live.card = { role: 'assistant', content: '', timestamp: new Date(), webTask: { ...initialWebTask(text), model: taskModel, fullTask }, liveId: live.id };
    liveWebTaskRef.current = live;
    setMessages(prev => [...prev.filter(m => !m.greeting).map(m => (m.compare ? { ...m, compare: null } : m)), live.user, live.card]);
    const fail = (message) => {
      updateWebTask(w => ({ ...w, status: 'error', error: message }));
      setWebTaskContent(message);
      liveWebTaskRef.current = null;
    };
    if ((localStorage.getItem('llm_provider') || 'ollama') !== 'ollama' || !taskModel) {
      fail(t('Web tasks use a local AI model on this computer. Choose a local model (Ollama) in the model list.'));
      return;
    }
    // the terminal and web tasks share one runner in the desktop app: the bar and "already running" name the kind (§53)
    const terminalTask = !retry && isTerminalTask({ useTerminal, terminalFolder });
    setWebTaskBusy({ chatId: taskChatId, terminal: terminalTask });
    webTaskRunningRef.current = terminalTask ? 'terminal' : 'web';
    // a task in a project folder is not called a web task when it stops
    const stoppedText = terminalTask ? t('The terminal task was stopped.') : t('The web task was stopped.');
    let state = initialWebTask();
    let off = () => {};
    let taskId = '';
    let finished = false;
    let graceTimer = null;
    const ended = new Promise((resolve) => {
      // "Stop" or a closed window: the task should end now; if its end does not come, the chat does not wait for ever
      // (2.7.0 rc1 §50: the stop button stayed for 40 minutes) — a second stop lets the run go in the desktop app
      webTaskStopRef.current = () => {
        if (graceTimer || finished) return;
        graceTimer = setTimeout(() => {
          if (finished) return;
          try { bridge.stop(); } catch { /* the app is closing */ }
          state = reduceWebTask(state, { type: 'stopped' });
          updateWebTask(w => reduceWebTask(w, { type: 'stopped' }));
          resolve();
        }, WEB_TASK_STOP_GRACE_MS);
      };
      off = bridge.onEvent((e) => {
        if (!isEventOf(taskId, e)) return;
        if (!taskId && e.id && e.type === 'started') taskId = e.id;
        state = reduceWebTask(state, e);
        updateWebTask(w => reduceWebTask(w, e));
        if (e.type === 'window-closed') webTaskStopRef.current();
        if (e.type === 'ended') resolve();
      });
    });
    try {
      const startWith = { task: text, model: taskModel, language: language(), previous, folder: !retry && useTerminal && terminalFolder ? terminalFolder.folder : '', browser: (Boolean(retry) || useWebTask) && !offline, temporary: temporary.isTemporary };
      let r = await bridge.start(startWith);
      // a small model that can use tools: told once, and the user decides whether to go on with it
      if (r && r.error === 'model-small') {
        if (!window.confirm(smallModelQuestion(taskModel, r.size))) { fail(stoppedText); return; }
        r = await bridge.start({ ...startWith, smallOk: true });
      }
      if (!r || r.error) {
        if (r && r.error === 'folder') setTerminalFolder(null);
        // the user said no to the folder in the desktop app's own question
        if (r && r.error === 'cancelled') { fail(stoppedText); return; }
        if (r && r.error === 'busy') setStrayWebTask(true);
        const toolModel = r && r.error === 'model-no-tools' ? await toolModelOf(taskModel, token) : null;
        const why = toolModel ? toolModelText(taskModel, toolModel) : r && r.error === 'folder' ? t('The project folder can no longer be used. Choose it again with Terminal.')
          : r && r.error === 'offline' ? t('StarkLLM is fully offline: web tasks are off.')
          : r && r.error === 'confidential' ? t('Confidential: web tasks and tasks in a project folder are off.')
          : r && r.error === 'busy' ? t('A web task is already running. Wait for it or stop it.')
          : r && r.error === 'cloud-model' ? t('This AI model does not run on this computer, so it is not used for this task. Choose a local model in the model list.')
          : r && r.error === 'model-unknown' ? t('Ollama did not say whether this AI model runs on this computer. Please check that Ollama is running, then try again.')
          : r && r.error === 'model-no-tools' ? modelNoToolsText(taskModel, r.installed)
            : t('The web task could not start.');
        fail(why);
        return;
      }
      if (r.id && !taskId) taskId = r.id;
      setStrayWebTask(false); // the desktop app took this task: nothing else runs there
      await ended;
      const pageLink = /^https?:\/\/\S+$/.test(state.url || '') ? `\n\n[${String(state.title || state.url).replace(/[[\]()<>*_`]/g, '').slice(0, 120) || state.url}](${state.url})` : '';
      // what the app itself found against the page: "incomplete answer" and "not confirmed" above the model's words (also
      // in the history), the rest under the answer, whatever the model wrote; in the language of the task (facts.lang)
      const { above, lines } = webTaskFactParts(state.facts, (text, values) => tIn(state.facts && state.facts.lang, text, values));
      const found = lines.map((line) => `\n\n${line}`).join('');
      const content = state.status === 'done' ? above + state.answer + found + pageLink
        : state.status === 'stopped' ? stoppedText
          : tIn(state.lang, 'The web task was not finished.') + (state.error ? ` ${webTaskEndText(state, (text, values) => tIn(state.lang, text, values))}` : '');
      setWebTaskContent(content);
      if (state.status === 'done' && activeWorkspace) {
        // keep it in the chat history, with the page it came from
        const res = await fetch('/api/v1/chat/web-task', {
          method: 'POST',
          headers: getHeaders({ 'Content-Type': 'application/json' }),
          body: JSON.stringify({ workspace_id: activeWorkspace.id, chat_id: taskChatId, task: text, answer: above + state.answer, url: state.url, title: state.title, findings: state.findings || [] }),
        });
        if (res.ok) {
          const { chat_id } = await res.json();
          // only when the user is still on the task's chat
          if (!taskChatId && chat_id && !activeChatIdRef.current) setActiveChatId(chat_id);
          refreshChatList(activeWorkspace.id).catch(() => {});
        }
      }
    } catch (err) {
      fail(t('The web task could not start.'));
      console.error('Web task error:', err);
    } finally {
      finished = true;
      clearTimeout(graceTimer);
      off();
      webTaskStopRef.current = null;
      liveWebTaskRef.current = null;
      webTaskRunningRef.current = false;
      setWebTaskBusy(null);
    }
  };

  return {
    handleWebTaskReply, handleSaveWebTaskPage, handleSaveWebTaskTemplate,
    handleChooseTerminalFolder, handleUndoTerminal, handleWebTask,
  };
}
