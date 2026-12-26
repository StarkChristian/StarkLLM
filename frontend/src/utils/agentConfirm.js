// The confirm card (docs/design/safe-agent.md, 4): one shape for every yes StarkLLM asks for, built only from what the
// code knows (the page's own button text, the tool's tier, what was read before), never from what the model says.
// AgentConfirmCard.jsx draws it; WebTaskCard.jsx and ToolCallCard.jsx build it with fromWebTask and fromTool.

export const VERBS = ['pay', 'buy', 'book', 'delete', 'publish', 'send', 'change'];

// The words of a button, by what it does. The first group that matches wins, so "Pay and order" counts as pay.
// Latin words must start a word (with "!" they must also end it); the other scripts are matched anywhere in the label.
const WORDS = {
  pay: ['pay', 'payment', 'bezahl', 'zahlungspflichtig', 'pagar', 'pague', 'paga!', 'payer', 'paiement', 'pagare', 'öde!', 'ödeme'],
  buy: ['buy', 'purchase', 'order!', 'checkout', 'check out', 'kaufen', 'kauf!', 'bestell', 'comprar', 'compra!', 'pedido', 'acheter', 'achat', 'commander', 'commande!', 'acquist', 'ordina', 'satın al', 'sipariş'],
  book: ['book!', 'booking', 'reserv', 'réserv', 'buchen', 'prenot', 'rezerv'],
  delete: ['delete', 'remove', 'lösch', 'entfern', 'elimin', 'borrar', 'supprim', 'effacer', 'cancella', 'excluir', 'exclua', 'sil!', 'silin'],
  publish: ['publish', 'post!', 'veröffentlich', 'publicar', 'publique', 'publier', 'publiez', 'pubblic', 'yayınla'],
  send: ['send', 'submit', 'absend', 'abschick', 'enviar', 'envie', 'envoy', 'soumet', 'invia', 'gönder'],
};
const OTHER_SCRIPTS = {
  pay: ['支払', '付款', '支付', '\u062f\u0641\u0639', '\u0627\u062f\u0641\u0639', '\u067e\u0631\u062f\u0627\u062e\u062a'],
  buy: ['購入', '注文', '购买', '下单', '購買', '\u0634\u0631\u0627\u0621', '\u0627\u0634\u062a\u0631', '\u062e\u0631\u06cc\u062f', '\u0633\u0641\u0627\u0631\u0634'],
  book: ['予約', '预订', '预约', '預訂', '\u0627\u062d\u062c\u0632', '\u062d\u062c\u0632', '\u0631\u0632\u0631\u0648'],
  delete: ['削除', '删除', '刪除', '\u062d\u0630\u0641', '\u0627\u062d\u0630\u0641'],
  publish: ['投稿', '公開', '发布', '發佈', '\u0646\u0634\u0631', '\u0627\u0646\u062a\u0634\u0627\u0631'],
  send: ['送信', '提交', '发送', '發送', '\u0625\u0631\u0633\u0627\u0644', '\u0623\u0631\u0633\u0644', '\u0627\u0631\u0633\u0627\u0644', '\u0628\u0641\u0631\u0633\u062a'],
};
const escape = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const wordPattern = (w) => (w.endsWith('!') ? `${escape(w.slice(0, -1))}(?![\\p{L}\\p{N}])` : escape(w));
const LATIN = Object.fromEntries(Object.entries(WORDS).map(([verb, words]) => [
  verb, new RegExp(`(?<![\\p{L}\\p{N}])(?:${words.map(wordPattern).join('|')})`, 'iu'),
]));

/** What a button does, from its own text and what the code saw (a held request sends; a pay flag pays). */
export function verbOf(label, { how = '', pays = false } = {}) {
  if (pays) return 'pay';
  const text = String(label || '').normalize('NFC');
  for (const verb of VERBS.slice(0, -1)) {
    if (LATIN[verb].test(text) || OTHER_SCRIPTS[verb].some((w) => text.includes(w))) return verb;
  }
  return how === 'effect' || how === 'enter' ? 'send' : 'change';
}

const hostOf = (url) => { try { return new URL(url).hostname; } catch { return ''; } };
const bool = (v) => v === true;

/** The card of a risky step of a web task (the question of desktop/webtask-core.js). */
export function fromWebTask(ask) {
  const x = (ask && ask.extra) || {};
  const host = ['address', 'effect', 'search'].includes(x.how) ? String(x.host || '') : hostOf(ask && ask.url) || String(x.host || '');
  const verb = VERBS.includes(x.verb) ? x.verb : verbOf(ask && ask.text, { how: x.how, pays: bool(ask && ask.element && ask.element.pays) });
  return {
    id: ask && ask.qid,
    rev: Number.isInteger(x.rev) && x.rev >= 0 ? x.rev : 0,
    cls: 'outward',
    verb,
    // paying, buying and signing in are always the user's own steps: a step that might be one (extra.pay of
    // desktop/webtask-userstep.js) or whose words read like paying or buying gets no headline that says StarkLLM wants to
    ownStep: bool(x.pay === 'ask' || x.pay === true) || verb === 'pay' || verb === 'buy',
    where: { kind: 'site', name: host, host },
    label: String((ask && ask.text) || ''),
    sends: Array.isArray(x.sends) ? x.sends.map((f) => ({ label: String(f.label || ''), value: f.filled ? '' : String(f.value || ''), filled: f.filled === true })) : [],
    notInTask: bool(x.notInTask),
    notInPlan: bool(x.notInPlan),
    pageToAI: bool(x.pageToAI),
    readOutside: typeof x.readOutside === 'string' ? x.readOutside : '',
    modelSays: typeof x.modelSays === 'string' ? x.modelSays.slice(0, 200) : '',
  };
}

const CLASS_OF_TIER = { exec: 'outward', write: 'prepare', read: 'read' };

/** The card of a tool call of a connection or a local tool (tool-policy.js gives tier and what was read before). */
export function fromTool({ toolName = '', label = '', place = '', policy = null } = {}) {
  const tier = (policy && policy.tier) || '';
  return {
    id: toolName,
    rev: 0,
    cls: CLASS_OF_TIER[tier] || 'outward',
    verb: tier === 'read' ? 'change' : verbOf(toolName.replace(/[_-]+/g, ' ')),
    where: { kind: 'connection', name: String(place || ''), host: '' },
    label: String(label || toolName),
    sends: [],
    notInTask: false,
    notInPlan: false,
    pageToAI: false,
    readOutside: policy && policy.outside ? String(policy.taintedBy || '') : '',
    modelSays: '',
  };
}

/** The red lines of a card, in the order they are shown. */
export function redLines(c) {
  if (!c) return [];
  return [
    c.notInTask && 'notInTask',
    c.notInPlan && 'notInPlan',
    c.pageToAI && 'pageToAI',
    c.readOutside && 'readOutside',
  ].filter(Boolean);
}

/** With a red line the yes needs a second tick: "I have checked what is sent". Read outside alone needs it only for
 * an outward step (the tool card has its own tick for that, tool-policy.js needsCheck). */
export function needsTick(c) {
  if (!c) return false;
  return c.notInTask || c.notInPlan || c.pageToAI || (c.cls === 'outward' && c.where.kind === 'site' && Boolean(c.readOutside));
}

// The facts of a card as one stable text (sorted keys, no id, rev or reason of the model), and its SHA-256: an answer
// names id, rev and factsHash, so a yes given to an older version of the card does not count (also for a later answer
// from a paired phone, design 4.6). Values of protected fields are never part of it.
const FACT_KEYS = ['cls', 'verb', 'where', 'label', 'sends', 'notInTask', 'notInPlan', 'pageToAI', 'readOutside'];
function sorted(v) {
  if (Array.isArray(v)) return v.map(sorted);
  if (v && typeof v === 'object') return Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])]));
  return v;
}
export function factsText(c) {
  return JSON.stringify(sorted(Object.fromEntries(FACT_KEYS.map((k) => [k, c ? c[k] : undefined]))));
}
export async function factsHash(c, subtle = globalThis.crypto && globalThis.crypto.subtle) {
  if (!subtle) return '';
  const digest = await subtle.digest('SHA-256', new TextEncoder().encode(factsText(c)));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}
