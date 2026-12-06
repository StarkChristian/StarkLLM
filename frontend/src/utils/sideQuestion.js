// A side question (docs/design/learnharness-ideas.md, idea 1): text selected in an answer or in a document view can
// be asked about in a small panel beside the chat. The engine answers it in a call of its own (no tools, no search);
// the chat itself is not touched. Pure helpers here, the panel is components/SideQuestion.jsx.

export const SCOPE = 'data-side-ask';     // on the element whose text can be asked about; its value says where it is from
export const MAX_SELECTION = 4000;        // the engine takes no more (services/side_question.py)
export const MAX_TURNS = 6;
export const MAX_TURN_CHARS = 700;
export const OPEN_EVENT = 'starkllm:side-questions';

/** Opens the panel from anywhere (the button above the chat). */
export function openSideQuestions() {
  window.dispatchEvent(new CustomEvent(OPEN_EVENT));
}

/** What the user selected, when all of it lies in a place that can be asked about: { text, source, rect }, else null. */
export function selectedIn(selection) {
  if (!selection || selection.isCollapsed || !selection.rangeCount) return null;
  const text = String(selection).trim();
  if (text.length < 2) return null;
  const range = selection.getRangeAt(0);
  const node = range.commonAncestorContainer;
  const element = node && (node.nodeType === 1 ? node : node.parentElement);
  const scope = element && element.closest ? element.closest(`[${SCOPE}]`) : null;
  if (!scope) return null;
  const rects = range.getClientRects ? [...range.getClientRects()] : [];
  const rect = rects[rects.length - 1] || (range.getBoundingClientRect ? range.getBoundingClientRect() : null);
  return { text: text.slice(0, MAX_SELECTION), source: scope.getAttribute(SCOPE) || '', rect };
}

/** Where the "Ask about this" button goes: under the end of the selection, inside the window. */
export function buttonPlace(rect, viewport, size = { width: 170, height: 36 }) {
  if (!rect) return null;
  const left = Math.min(Math.max(8, rect.right - size.width / 2), Math.max(8, viewport.width - size.width - 8));
  const below = rect.bottom + 6;
  const top = below + size.height + 8 <= viewport.height ? below : Math.max(8, rect.top - size.height - 6);
  return { top: Math.round(top), left: Math.round(left) };
}

/** The last turns of the chat on screen, as the engine quotes them: questions and answers with text, shortened. */
export function chatContext(messages, turns = MAX_TURNS, chars = MAX_TURN_CHARS) {
  return (messages || [])
    .filter((m) => m && (m.role === 'user' || m.role === 'assistant') && typeof m.content === 'string' && m.content.trim())
    .slice(-turns)
    .map((m) => {
      const text = m.content.replace(/\s+/g, ' ').trim();
      return { role: m.role, content: text.length > chars ? `${text.slice(0, chars - 1)}…` : text };
    });
}

/** The request to the engine. Without a chat on screen nothing of a chat goes with it, and nothing is kept. */
export function sideRequest({ workspaceId, chatId, chatVisible, messages, quote, question, model, provider, language }) {
  const inChat = Boolean(chatVisible && chatId);
  return {
    workspace_id: workspaceId,
    chat_id: inChat ? chatId : null,
    selection: quote ? quote.text : '',
    source: quote ? quote.source : '',
    question: question.trim(),
    context: chatVisible ? chatContext(messages) : [],
    // the model of the chat when it runs in the Ollama of this PC; else the engine takes the local default
    model: (provider || 'ollama') === 'ollama' && model ? model : undefined,
    language,
  };
}

/** Reads a streamed text answer; onText gets the whole text so far. Returns the whole text. */
export async function readStream(response, onText) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let full = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    full += decoder.decode(value, { stream: true });
    onText(full);
  }
  return full;
}
