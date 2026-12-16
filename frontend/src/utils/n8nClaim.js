// An answer that says a workflow was created (changed, switched on, deleted) in n8n, though no n8n tool did it.
// Topol, 16 Dec 2026 (qwen3:14b, German, several turns): the user said yes to a plan, the model answered "Der Workflow
// wurde erfolgreich erstellt" with details and offered to switch it on, with no n8n call at all (its call before had
// been refused). The texts of the tool results cannot catch an answer without a call: this looks at the answer itself.
// Only when the n8n tools are on in this chat and the answer speaks of a workflow; a claim counts as backed when a
// result of StarkLLM's n8n tools read the change back from n8n in this turn or the one before.
// The same words are in backend/app/services/n8n_claims.py (the note for the model on the next turn).
// The tests run this file in Node (its one import has no imports either).
import { patchTurn } from './chatTurn.js';

// a workflow, in the ten languages of the app
const WORKFLOW = /workflows?|work flow|\bn8n\b|flujo de trabajo|flux de travail|flusso di lavoro|[iİ]ş akış|工作流|ワークフロー|\u0633\u064a\u0631 \u0627\u0644\u0639\u0645\u0644|\u0645\u0633\u0627\u0631 \u0627\u0644\u0639\u0645\u0644|\u06af\u0631\u062f\u0634[\s\u200c]*\u06a9\u0627\u0631|\u0648\u0631\u06a9[\s\u200c]*\u0641\u0644\u0648/i;

// "done" words: created, changed, switched on, deleted (past or perfect, not a plan or a question)
const DONE = [
  /\b(created|activated|switched on|turned on|deleted)\b/gi,
  // words that are also adjectives ("the updated plan"): only after has/was/I ...
  /\b(?:has|have|was|were|is now|I've|I have|I)\s+(?:been\s+)?(?:successfully\s+)?(?:built|set up|enabled|updated|changed|modified|removed|saved)\b/gi,
  /\b(erstellt|angelegt|eingerichtet|aktiviert|eingeschaltet|geändert|aktualisiert|gelöscht|gespeichert|gebaut)\b/gi,
  /\b(cread[oa]s?|creé|creó|activad[oa]s?|activé|activó|configurad[oa]s?|modificad[oa]s?|actualizad[oa]s?|eliminad[oa]s?|borrad[oa]s?)\b/gi,
  /(créée?s?|activée?s?|configurée?s?|modifiée?s?|mise? à jour|supprimée?s?)(?![\p{L}])/giu,
  /\b(creat[oaie]|attivat[oaie]|configurat[oaie]|modificat[oaie]|aggiornat[oaie]|eliminat[oaie]|cancellat[oaie])\b/gi,
  /(oluşturuldu|oluşturdum|oluşturulmuştur|etkinleştirildi|etkinleştirdim|aktifleştirildi|aktif hale getirildi|güncellendi|değiştirildi|silindi|sildim)/gi,
  /(已经?(成功)?(创建|建立|激活|启用|更新|修改|删除)|成功(创建|建立|激活|启用|更新|修改|删除)|(创建|激活|启用|更新|删除)(成功|完成|好了))/g,
  /(作成しました|作成されました|作成済み|作成が完了|有効化しました|有効にしました|アクティブにしました|更新しました|変更しました|削除しました)/g,
  /((?:^|[\s.,\u060c:])\u062a\u0645\s+(?:\S+\s+)?(?:\u0625\u0646\u0634\u0627\u0621|\u0627\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644|\u062a\u062d\u062f\u064a\u062b|\u062a\u0639\u062f\u064a\u0644|\u062d\u0630\u0641)|\u0623\u0646\u0634\u0623\u062a|\u0642\u0645\u062a\s+\u0628\u0640?(?:\u0625\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644|\u062d\u0630\u0641|\u062a\u062d\u062f\u064a\u062b))/g,
  /(\u0633\u0627\u062e\u062a\u0647\s+\u0634\u062f|\u0627\u06cc\u062c\u0627\u062f\s+\u0634\u062f|\u0627\u06cc\u062c\u0627\u062f\s+\u06a9\u0631\u062f\u0645|\u0633\u0627\u062e\u062a\u0645|\u0641\u0639\u0627\u0644\s+\u0634\u062f|\u0641\u0639\u0627\u0644\s+\u06a9\u0631\u062f\u0645|\u0628\u0647[\s\u200c]*\u0631\u0648\u0632(?:\u0631\u0633\u0627\u0646\u06cc)?\s+\u0634\u062f|\u062a\u063a\u06cc\u06cc\u0631\s+(?:\u062f\u0627\u062f\u0647\s+)?\u0634\u062f|\u062d\u0630\u0641\s+\u0634\u062f|\u062d\u0630\u0641\s+\u06a9\u0631\u062f\u0645)/g,
];
// right before the done word, in the same sentence: no, not, will, can ... (it was not done, or it is only planned)
const NOT_DONE = /\b(not|n't|never|no|nothing|will|would|should|could|can|cannot|may|might|to be|nicht|kein\w*|nie|noch nicht|wird|werden|würde|kann|könnte|soll|sollte|no|nunca|ningún|será|puedo|podría|pas|ne|n'|jamais|aucun|sera|peux|pourrait|non|mai|nessun|sarà|posso|potrei|değil|henüz|未|没|不|无法|ません|\u0644\u0645|\u0644\u0627|\u0644\u0646|\u0646\u0647|\u0646\u0634\u062f|\u0646\u0645\u06cc)\b|未|没有|不|无法|\u0644\u0645|\u0644\u0646|\u0646\u0645\u06cc|\u0646\u0647\s/iu;

// a result of StarkLLM's own n8n tools that read the change back from n8n (desktop/n8n-core.js)
const BACKED = /^(Created|Changed|Switched on|Switched off|Deleted|Restored as a new workflow) and read back from n8n|^Restored and read back|^Already restored/m;
const TOOL_CALL = /```tool_call|<tool_call>/;

// the sentence around position i of text, cut at i: what comes before the word
function before(text, i) {
  const start = Math.max(text.lastIndexOf('.', i - 1), text.lastIndexOf('!', i - 1), text.lastIndexOf('?', i - 1), text.lastIndexOf('\n', i - 1),
    text.lastIndexOf('。', i - 1), text.lastIndexOf('\u061f', i - 1), i - 40);
  return text.slice(start + 1, i);
}
// the sentence from position i on
function after(text, i) {
  const m = /[.!?\n。\u061f！？]/.exec(text.slice(i));
  return m ? m[0] : '';
}

// Does the answer say a workflow was created, changed, switched on or deleted?
export function claimsWorkflowChange(text) {
  const s = String(text || '');
  if (!s.trim() || TOOL_CALL.test(s) || !WORKFLOW.test(s)) return false;
  for (const re of DONE) {
    re.lastIndex = 0;
    let m;
    while ((m = re.exec(s))) {
      const at = m.index + (m[0].length - m[0].trimStart().length);
      if (NOT_DONE.test(before(s, at))) continue;
      if (/[?？\u061f]/.test(after(s, at + m[0].length))) continue; // a question: "Soll ich ihn aktiviert lassen?"
      return true;
    }
  }
  return false;
}

// a result message of a tool (ToolCallCard.jsx: "Result of the tool …:" then the text) -> its text, or null
function resultBody(msg, prev, isToolResult) {
  if (!msg || msg.role !== 'user') return null;
  if (!prev || prev.role !== 'assistant' || !TOOL_CALL.test(String(prev.content || ''))) return null;
  if (isToolResult && !isToolResult(msg, prev)) return null;
  const c = String(msg.content || '');
  const nl = c.indexOf('\n');
  return nl < 0 ? '' : c.slice(nl).trim();
}

// messages: the chat; index: the answer; isToolResult(msg, before): optional, the chat's own test for a tool result
// (utils/toolResult.js toolResultOf). -> true when the answer claims a change in n8n that no n8n result backs
export function unbackedN8nClaim(messages, index, { n8nOn = true, isToolResult = null } = {}) {
  const list = Array.isArray(messages) ? messages : [];
  const answer = list[index];
  if (!n8nOn || !answer || answer.role !== 'assistant' || !claimsWorkflowChange(answer.content)) return false;
  let turns = 0;
  for (let k = index - 1; k >= 0; k--) {
    const m = list[k];
    const body = resultBody(m, list[k - 1], isToolResult);
    if (body !== null) {
      if (BACKED.test(body)) return false;
      continue;
    }
    if (m && m.role === 'user') {
      turns += 1;
      if (turns >= 2) break; // this turn and the one before
    }
  }
  return true;
}

// the tools of the chat (the request's extra_tools) include StarkLLM's n8n tools
export const n8nToolsOn = (tools) => Array.isArray(tools) && tools.some((t) => t && /^ext__n8n__/.test(String(t.name || '')));

export const N8N_CLAIM_NOTE = 'No workflow was created or changed in n8n in this answer: no n8n tool ran and confirmed it.';

// After an answer: messages with the note set on the answer of turnId when it claims a change no n8n result backs
// (tools: the tools of the request; nothing changes without StarkLLM's n8n tools)
export function markN8nClaim(messages, turnId, text, tools) {
  if (!n8nToolsOn(tools)) return messages;
  const k = messages.findIndex((m) => m.turnId === turnId && m.role !== 'user');
  if (k < 0) return messages;
  const withText = messages.map((m, i) => (i === k ? { ...m, content: text } : m));
  return unbackedN8nClaim(withText, k) ? patchTurn(messages, turnId, { n8nClaim: true }) : messages;
}
