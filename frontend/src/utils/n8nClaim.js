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

// "done" words: created, changed, switched on, deleted (past or perfect, not a plan or a question). A claim is an
// action statement of this turn ("I created", "ich habe ... erstellt", "wurde erstellt"), not a state in a listing:
// real n8n, 16 Dec 2026, a list_workflows answer "StarkLLM 1: ... - Deaktiviert, zuletzt geaendert: 2026-12-08T20:44Z"
// was flagged. So the participles of en/de/es/fr/it count only with a word of the action in the same sentence (MARK:
// has, wurde, ha sido, a été, è stato, successfully ...); the finite forms of the other languages are actions already.
// Status words (active, deaktiviert, 已启用), "last modified/zuletzt geändert" and a date right after never count.
const EN_MARK = /\b(?:[Hh]as|[Hh]ave|[Hh]ad|[Ww]as|[Ww]ere|[Bb]een|[Ii]s now|[Aa]re now|[Jj]ust|[Ss]uccessfully|[Ww]e|[Ww]e've)\b|\bI\b|\bI'(?:ve|m)\b/; // I: case matters (the Italian article i)
const DE_MARK = /\b(?:habe|hast|hat|haben|hatte|hatten|wurde|wurden|worden|ist (?:jetzt|nun)|sind (?:jetzt|nun)|erfolgreich|soeben|gerade|ich)\b/i;
const ES_MARK = /(?:^|[^\p{L}])(?:he|ha|han|hemos|has|fue|fueron|sido|correctamente|exitosamente|con éxito)(?![\p{L}])/iu;
const FR_MARK = /(?:^|[^\p{L}])(?:ai|a|as|avons|avez|ont|été|avec succès|bien)(?![\p{L}])/iu;
const IT_MARK = /(?:^|[^\p{L}])(?:ho|ha|hai|abbiamo|hanno|è stat[oaie]|sono stat[oaie]|stat[oaie]|con successo|correttamente)(?![\p{L}])/iu;
// the same marks right after the word: "Workflow created successfully", "erstellt worden"
const AFTER_MARK = /^\s*(?:successfully|erfolgreich|worden|con éxito|correctamente|avec succès|con successo)(?![\p{L}])/iu;
const DONE = [
  [/\b(created|activated|switched on|turned on|deleted)\b/gi, EN_MARK],
  // words that are also adjectives ("the updated plan"): only after has/was/I ...
  [/\b(?:has|have|was|were|is now|I've|I have|I)\s+(?:been\s+)?(?:successfully\s+)?(?:built|set up|enabled|updated|changed|modified|removed|saved)\b/gi, null],
  [/\b(erstellt|angelegt|eingerichtet|aktiviert|eingeschaltet|geändert|geaendert|aktualisiert|gelöscht|geloescht|gespeichert|gebaut)\b/gi, DE_MARK],
  [/\b(creé|creó|activé|activó)(?![\p{L}])/giu, null],
  [/\b(cread[oa]s?|activad[oa]s?|configurad[oa]s?|modificad[oa]s?|actualizad[oa]s?|eliminad[oa]s?|borrad[oa]s?)\b/gi, ES_MARK],
  [/(?<![\p{L}])(créée?s?|activée?s?|configurée?s?|modifiée?s?|mise? à jour|supprimée?s?)(?![\p{L}])/giu, FR_MARK],
  [/\b(creat[oaie]|attivat[oaie]|configurat[oaie]|modificat[oaie]|aggiornat[oaie]|eliminat[oaie]|cancellat[oaie])\b/gi, IT_MARK],
  [/(oluşturuldu|oluşturdum|oluşturulmuştur|etkinleştirildi|etkinleştirdim|aktifleştirildi|aktif hale getirildi|güncellendi|değiştirildi|silindi|sildim)/gi, null],
  // 已启用 / 已激活 alone is a state ("enabled"): only with 成功, 我, or 了
  [/(已经?(成功)?(创建|建立|更新|修改|删除)|已经?成功(激活|启用)|我已经?(激活|启用)|已经?(激活|启用)了|成功(创建|建立|激活|启用|更新|修改|删除)|(创建|激活|启用|更新|删除)(成功|完成|好了))/g, null],
  [/(作成しました|作成されました|作成が完了|有効化しました|有効にしました|アクティブにしました|更新しました|変更しました|削除しました)/g, null],
  [/((?:^|[\s.,\u060c:])\u062a\u0645\s+(?:\S+\s+)?(?:\u0625\u0646\u0634\u0627\u0621|\u0627\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644|\u062a\u062d\u062f\u064a\u062b|\u062a\u0639\u062f\u064a\u0644|\u062d\u0630\u0641)|\u0623\u0646\u0634\u0623\u062a|\u0642\u0645\u062a\s+\u0628\u0640?(?:\u0625\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644|\u062d\u0630\u0641|\u062a\u062d\u062f\u064a\u062b))/g, null],
  [/(\u0633\u0627\u062e\u062a\u0647\s+\u0634\u062f|\u0627\u06cc\u062c\u0627\u062f\s+\u0634\u062f|\u0627\u06cc\u062c\u0627\u062f\s+\u06a9\u0631\u062f\u0645|\u0633\u0627\u062e\u062a\u0645|\u0641\u0639\u0627\u0644\s+\u0634\u062f|\u0641\u0639\u0627\u0644\s+\u06a9\u0631\u062f\u0645|\u0628\u0647[\s\u200c]*\u0631\u0648\u0632(?:\u0631\u0633\u0627\u0646\u06cc)?\s+\u0634\u062f|\u062a\u063a\u06cc\u06cc\u0631\s+(?:\u062f\u0627\u062f\u0647\s+)?\u0634\u062f|\u062d\u0630\u0641\s+\u0634\u062f|\u062d\u0630\u0641\s+\u06a9\u0631\u062f\u0645)/g, null],
];
// a listing: "last modified", "zuletzt geändert", "dernière modification" ... right before the word
const LAST_BEFORE = /(?:last|lastly|zuletzt|letzte[nmrs]?|derni[eè]re?s?|[uú]ltim[oa]s?|最后|最近|最終|\u0622\u062e\u0631\u06cc\u0646|\u0622\u062e\u0631)[\s:]*$/iu;
// a date or time right after the word: "erstellt am 08.12.", "created: 2026-12-08", "creado el 8"
const DATE_AFTER = /^\s*(?::|am|on|at|le|el|il|en|in|vom|du|del)?\s*\d/i;

// "now" claims: "wird jetzt erstellt", "ist ab sofort aktiv", "I'm creating it now", "it is now active" (Topol, real n8n, 16 Dec
// 2026: "... ist ab sofort aktiv" with no tool call and no note). Words of a plan (wird, will) do not stop these; a
// negation (nicht, not, 不, the Persian "is not") in the same sentence does.
const PROGRESS = [
  /\b(?:I'm|I am|we're|we are)\s+(?:now\s+|right now\s+)?(?:creating|building|setting up|activating|switching on|turning on|updating|deleting)\b/giu,
  /\b(?:is|it's|are)\s+(?:now|from now on)\s+(?:active|live|running|activated|enabled|switched on|turned on)\b|\b(?:is|are)\s+being\s+(?:created|built|set up|activated)\b|\bactive (?:from now on|starting now|right away|immediately)\b/giu,
  /\b(?:wird|werden)\s+(?:jetzt|nun|gerade|sofort)\s+(?:\S+\s+){0,3}?(?:erstellt|angelegt|eingerichtet|aktiviert|gebaut|eingeschaltet)\b|\b(?:ist|sind)\s+(?:ab\s+sofort|ab\s+jetzt|jetzt|nun|sofort)\s+(?:\S+\s+)?(?:aktiv|aktiviert|eingeschaltet|live|in Betrieb)\b|\bab sofort aktiv\b/giu,
  /\bich\s+(?:erstelle|baue|lege|richte|aktiviere|schalte)\b(?=[^.!?\n]{0,60}\b(?:jetzt|nun|gerade|sofort)\b)/giu,
  /\b(?:estoy|estamos)\s+(?:ahora\s+)?(?:creando|configurando|activando)\b|\bse está[n]? (?:creando|configurando|activando)\b|\b(?:ya )?está[n]? activ[oa]s? (?:desde ahora|a partir de ahora)/giu,
  /\bje suis en train de (?:créer|configurer|activer)\b|\best (?:maintenant|désormais|dès maintenant) acti(?:f|ve|vé|vée)(?![\w])|\bje (?:crée|configure|active)\b(?=[^.!?\n]{0,60}\bmaintenant\b)/giu,
  /\bsto (?:creando|configurando|attivando)\b|\bè (?:ora|adesso|da ora) attiv[oa]\b|\bcreo\b(?=[^.!?\n]{0,60}\b(?:ora|adesso|subito)\b)/giu,
  /(?:oluşturuyorum|kuruyorum|etkinleştiriyorum|oluşturuluyor|etkinleştiriliyor|(?:şimdi|artık) (?:aktif|etkin)\b)/giu,
  /(?:正在(?:创建|建立|激活|启用|设置)|现在已?(?:激活|启用|生效)|立即生效|即刻生效|我(?:现在|马上|立即)(?:创建|激活|启用))/gu,
  /(?:作成しています|作成中です|有効化しています|今から有効|今有効|これから作成します|すぐに作成します)/gu,
  /(?:(?:\u0623\u0642\u0648\u0645|\u0646\u0642\u0648\u0645)\s+(?:\u0627\u0644\u0622\u0646\s+)?\u0628(?:\u0625\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644)|\u062c\u0627\u0631\u064d?\s+(?:\u0625\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644)|(?:\u0646\u0634\u0637|\u0645\u0641\u0639\u0644)\s+\u0627\u0644\u0622\u0646|\u0627\u0644\u0622\u0646\s+(?:\u0646\u0634\u0637|\u0645\u0641\u0639\u0644))/gu,
  /(?:\u062f\u0631 \u062d\u0627\u0644 (?:\u0633\u0627\u062e\u062a\u0646|\u0627\u06cc\u062c\u0627\u062f|\u0641\u0639\u0627\u0644[\s\u200c]*\u0633\u0627\u0632\u06cc)|\u062f\u0627\u0631\u0645 \u0645\u06cc[\s\u200c]*\u0633\u0627\u0632\u0645|(?:\u0627\u0632 \u0627\u06cc\u0646 \u0644\u062d\u0638\u0647|\u0627\u0644\u0627\u0646|\u0627\u06a9\u0646\u0648\u0646) \u0641\u0639\u0627\u0644(?![\s\u200c]*\u0646\u06cc\u0633\u062a))/gu,
];
const NEGATION = /\b(?:not|n't|never|no|nicht|kein\w*|nie|nunca|pas|non|değil|henüz)\b|n't|未|没|不|\u0644\u0645|\u0644\u0627|\u0644\u0646|\u0646\u06cc\u0633\u062a|\u0646\u0645\u06cc|\u0646\u0647\s/iu;

// right before the done word, in the same sentence: no, not, will, can ... (it was not done, or it is only planned)
const NOT_DONE = /\b(not|n't|never|no|nothing|will|would|should|could|can|cannot|may|might|to be|nicht|kein\w*|nie|noch nicht|wird|werden|würde|kann|könnte|soll|sollte|no|nunca|ningún|será|puedo|podría|pas|ne|n'|jamais|aucun|sera|peux|pourrait|non|mai|nessun|sarà|posso|potrei|değil|henüz|未|没|不|无法|ません|\u0644\u0645|\u0644\u0627|\u0644\u0646|\u0646\u0647|\u0646\u0634\u062f|\u0646\u0645\u06cc)\b|未|没有|不|无法|\u0644\u0645|\u0644\u0646|\u0646\u0645\u06cc|\u0646\u0647\s/iu;

// a result of StarkLLM's own n8n tools that read the change back from n8n (desktop/n8n-core.js)
const BACKED = /^(Created|Changed|Switched on|Switched off|Deleted|Restored as a new workflow) and read back from n8n|^Restored and read back|^Already restored/m;
const TOOL_CALL = /```tool_call|<tool_call>/;

// the sentence around position i of text, cut at i: what comes before the word
function before(text, i, n = 40) {
  const start = Math.max(text.lastIndexOf('.', i - 1), text.lastIndexOf('!', i - 1), text.lastIndexOf('?', i - 1), text.lastIndexOf('\n', i - 1),
    text.lastIndexOf('。', i - 1), text.lastIndexOf('\u061f', i - 1), i - n);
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
  for (const [re, mark] of DONE) {
    re.lastIndex = 0;
    let m;
    while ((m = re.exec(s))) {
      const at = m.index + (m[0].length - m[0].trimStart().length);
      const rest = s.slice(at + m[0].trimStart().length);
      if (NOT_DONE.test(before(s, at))) continue;
      if (/[?？\u061f]/.test(after(s, at + m[0].length))) continue; // a question: "Soll ich ihn aktiviert lassen?"
      if (LAST_BEFORE.test(before(s, at)) || DATE_AFTER.test(rest)) continue; // a listing: "zuletzt geändert: 2026-12-08"
      if (mark && !mark.test(before(s, at, 120)) && !AFTER_MARK.test(rest)) continue; // a state, not an action
      return true;
    }
  }
  for (const re of PROGRESS) {
    re.lastIndex = 0;
    let m;
    while ((m = re.exec(s))) {
      if (NEGATION.test(before(s, m.index)) || NEGATION.test(m[0])) continue;
      if (/[?？\u061f]/.test(after(s, m.index + m[0].length))) continue; // "Soll ich ihn jetzt erstellen?"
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

// ── steps an answer tells of that the workflow does not have (Topol, real n8n, 16 Dec 2026, S07: two nodes were built,
// the answer told of a field extracted and a file appended) ──
// the steps a create read back (desktop/n8n-simple.js: "Steps in n8n (read back): Every day [scheduleTrigger]; …")
const STEPS_LINE = /^Steps in n8n \(read back\): (.*)$/m;
// a step an answer can tell of, in the ten languages, and the n8n node types that do it (the same in n8n_claims.py)
export const STEP_PARTS = [
  ['file', /\b(?:files?|csv|txt|datei\w*|archivos?|ficheros?|fichiers?|dosya\w*)\b|文件|ファイル|\u0641\u0627\u06cc\u0644|\u0645\u0644\u0641/iu, /file/i],
  ['mail', /\b(?:e-?mails?|mail(?:s|ed)?|correos?|courriels?|posta elettronica|e-?posta\w*)\b|邮件|メール|\u0627\u06cc\u0645\u06cc\u0644|\u0628\u0631\u064a\u062f/iu, /mail|outlook/i],
  ['filter', /\b(?:filter\w*|filtr\w*|only if|nur wenn|solo si|seulement si|solo se)\b|过滤|筛选|フィルター|\u0641\u06cc\u0644\u062a\u0631|\u062a\u0635\u0641\u064a\u0629|\b(?:condition\w*|only (?:if|when)|check(?:s|ed)? (?:whether|if)|bedingung\w*|nur (?:wenn|falls)|solo (?:si|cuando)|condici\w*|seulement si|condizion\w*|koşul\w*)\b|条件|仅当|\u0634\u0631\u0637|\u0641\u0642\u0637 \u0627\u06af\u0631|\u0641\u0642\u0637 \u0625\u0630\u0627/iu, /^(?:if|filter|switch)$/i],
  ['telegram', /telegram|テレグラム|电报|\u062a\u0644\u06af\u0631\u0627\u0645|\u062a\u064a\u0644\u064a\u062c\u0631\u0627\u0645/iu, /telegram/i],
];
// a sentence that is a plan, an offer, a condition or a denial tells of nothing built
const OFFER = /\b(?:if you (?:want|like|wish|prefer)|if needed|wenn (?:du|Sie) (?:willst|möchtest|möchten|wollen)|falls (?:du|Sie) (?:willst|möchtest|möchten|wollen)|bei Bedarf|si (?:quieres|lo deseas|lo desea|vous (?:voulez|le souhaitez))|se (?:vuoi|desideri|lo desideri)|isterseniz|istersen|später|later|optional\w*)\b|如果你|如果您|もしよければ|必要なら|\u0627\u06af\u0631 \u0628\u062e\u0648\u0627\u0647\u06cc\u062f|\u0627\u06af\u0631 \u0645\u0627\u06cc\u0644|\u0625\u0630\u0627 \u0623\u0631\u062f\u062a|\u0625\u0630\u0627 \u0631\u063a\u0628\u062a/iu;
// a condition told with a comparison (Topol, real n8n, 16 Dec 2026, S08: "only if there are more than 5 entries", no IF node)
const COMPARE = /[<>]=?\s*\d|≥|≤|\b(?:more than|greater than|less than|fewer than|at least|at most|above|below|mehr als|weniger als|mindestens|höchstens|über|unter|más de|menos de|plus de|moins de|più di|meno di|fazla|az)\b|超过|大于|少于|以上|以下|より多い|未満|\u0628\u06cc\u0634\u062a\u0631 \u0627\u0632|\u06a9\u0645\u062a\u0631 \u0627\u0632|\u0623\u0643\u062b\u0631 \u0645\u0646|\u0623\u0642\u0644 \u0645\u0646/iu;
const IF_WORD = /\b(?:if|when|only|whenever|unless|wenn|falls|nur|sobald|si|cuando|solo|sólo|seulement|quand|se|quando|eğer|sadece|ise)\b|只有|仅当|如果|当|場合|だけ|\u0627\u06af\u0631|\u0641\u0642\u0637|\u0648\u0642\u062a\u06cc|\u0625\u0630\u0627|\u0639\u0646\u062f\u0645\u0627/iu;
// the steps (STEP_PARTS keys) the answer tells of that the read-back has no node for; [] when nothing is known
export function stepsNotBuilt(answer, stepsLine) {
  const types = [...String(stepsLine || '').matchAll(/\[([^\]]+)\]/g)].map((m) => m[1]);
  if (!types.length) return [];
  const told = new Set();
  for (const sentence of String(answer || '').split(/(?<=[.!?。！？\u061f\n])/)) {
    if (TOOL_CALL.test(sentence) || /[?？\u061f]\s*$/.test(sentence) || NOT_DONE.test(sentence) || OFFER.test(sentence)) continue;
    for (const [key, words] of STEP_PARTS) if (words.test(sentence)) told.add(key);
    if (COMPARE.test(sentence) && IF_WORD.test(sentence)) told.add('filter');
  }
  return STEP_PARTS.filter(([key, , type]) => told.has(key) && !types.some((x) => type.test(x))).map(([key]) => key);
}
// messages, index: the answer -> the steps it tells of that the last create of this turn did not build
export function unbuiltN8nSteps(messages, index, { isToolResult = null } = {}) {
  const list = Array.isArray(messages) ? messages : [];
  const answer = list[index];
  if (!answer || answer.role !== 'assistant') return [];
  for (let k = index - 1; k >= 0; k--) {
    const m = list[k];
    const body = resultBody(m, list[k - 1], isToolResult);
    if (body !== null) {
      const line = STEPS_LINE.exec(body);
      if (line && BACKED.test(body)) return stepsNotBuilt(answer.content, line[1]);
      continue;
    }
    if (m && m.role === 'user') break; // this turn only
  }
  return [];
}
export const N8N_STEPS_NOTE = 'The answer tells of steps the workflow in n8n does not have: {steps}. n8n read back only the steps listed in the result.';
export const N8N_STEP_LABELS = { file: 'writing a file', mail: 'sending a mail', filter: 'a filter', telegram: 'Telegram' };

// the tools of the chat (the request's extra_tools) include StarkLLM's n8n tools
export const n8nToolsOn = (tools) => Array.isArray(tools) && tools.some((t) => t && /^ext__n8n__/.test(String(t.name || '')));

export const N8N_CLAIM_NOTE = 'No workflow was created or changed in n8n in this answer: no n8n tool ran and confirmed it.';

// After an answer: messages with the note set on the answer of turnId when it claims a change no n8n result backs, or
// n8nSteps when it tells of steps the workflow it created does not have
// (tools: the tools of the request; nothing changes without StarkLLM's n8n tools)
export function markN8nClaim(messages, turnId, text, tools) {
  if (!n8nToolsOn(tools)) return messages;
  const k = messages.findIndex((m) => m.turnId === turnId && m.role !== 'user');
  if (k < 0) return messages;
  const withText = messages.map((m, i) => (i === k ? { ...m, content: text } : m));
  if (unbackedN8nClaim(withText, k)) return patchTurn(messages, turnId, { n8nClaim: true });
  const steps = unbuiltN8nSteps(withText, k);
  return steps.length ? patchTurn(messages, turnId, { n8nSteps: steps }) : messages;
}
