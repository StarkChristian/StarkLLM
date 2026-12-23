// What the model is told when an n8n tool is not there or a change is not confirmed, and which tools of ours that
// change n8n this n8n does not serve (moved out of n8n-core.js, which has an architecture budget). No requires.
// a tool name that is not there (made up, or hidden because this n8n lacks a tool it needs): the model is told which
// tool to call instead, never only "unknown tool". available: the names of the tools this n8n serves now.
const CREATE_LIKE = /creat|build|make|new_?workflow|workflow_?simple|template/i;
function steerText(name, available) {
  const n = String(name || '').replace(/^ext__n8n__/, '').slice(0, 60);
  const have = (t) => (available || []).includes(t);
  if (CREATE_LIKE.test(n)) {
    if (have('create_workflow_simple')) return `there is no n8n tool "${n}". To create a workflow call create_workflow_simple with {"template":"daily_call_url","fields":{"time":"08:00","url":"https://…"}} or {"steps":[…]}.`;
    if (have('create_workflow')) return `"${n}" is not available in this n8n now. Creating works only with create_workflow (n8n Workflow SDK code; read workflow_sdk_reference first).`;
    return `"${n}" is not available: this n8n connection allows only reading (n8n does not offer StarkLLM its tools for creating or changing workflows). Nothing was created. Tell the user that creating is not available on this connection and that they can check it in Settings › Local Tools › Your own n8n; never say it was created.`;
  }
  return `"${n}" is not an n8n tool available now. Available: ${(available || []).join(', ') || 'none'}.`;
}

// a change that StarkLLM could not confirm by reading n8n back: one hard line for the model (not for questions that
// need more input, and once only)
const UNVERIFIED_LINE = 'verified: false. StarkLLM could not confirm this in n8n. Do NOT tell the user it worked; tell them it was not done (or not confirmed) and why.';
function withUnverified(tool, out) {
  if (!out || out.verified || out.needsInput || tool.tier === 'read' || /verified: false/.test(out.text || '')) return out;
  return { ...out, text: `${out.text}\n${UNVERIFIED_LINE}` };
}

// The tools that change n8n (not "read") this n8n does not serve, and the tools of n8n they miss (names only). Real n8n
// 2.49.9 with OAuth, 16 Dec 2026: only the reading tools came, so StarkLLM offered no create; the model was told
// nothing and claimed a workflow anyway. -> { hidden: [our tool names], missing: [n8n tool names] }
function missingWrites(serverTools, tools) {
  const have = new Set((serverTools || []).map((t) => t && t.name));
  const hidden = [];
  const missing = [];
  for (const t of tools || []) {
    if (t.tier === 'read') continue;
    const lack = t.needs.filter((n) => !have.has(n));
    if (!lack.length) continue;
    hidden.push(t.name);
    for (const n of lack) if (!missing.includes(n)) missing.push(n);
  }
  return { hidden, missing };
}
// for the model, when creating is hidden (one line with the tools of n8n; n8n.js enabledTools)
const READ_ONLY_NOTE = 'NOTE: creating or changing workflows is not available on this n8n connection (n8n allows StarkLLM only reading). If the user asks for it, tell them this and that Settings › Local Tools › Your own n8n shows why; never say a workflow was created, changed or switched on.';

module.exports = { CREATE_LIKE, steerText, UNVERIFIED_LINE, withUnverified, missingWrites, READ_ONLY_NOTE };
