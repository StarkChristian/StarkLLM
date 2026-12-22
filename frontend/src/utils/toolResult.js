// The result of a tool the user confirmed, as the next message to the assistant (ToolCallCard.jsx). §52: after
// "Confirm and run" the user had to press a second button, "Send the result to the assistant"; the result now goes to
// the assistant by itself and stays visible in the card.

// heading: "Result of the tool {tool}:" in the user's language; result: the tool's text or JSON
export function toolResultMessage(heading, result) {
  const body = typeof result === 'string' ? result : `\`\`\`json\n${JSON.stringify(result, null, 2)}\n\`\`\``;
  return `${heading}\n\n${body}`;
}

// the result sent after Cancel (2.8.0 rc1: the chat stayed silent). The backend knows it by "cancelled_by_user"
// (services/refused_calls.py) and the model answers without the tool.
export function cancelledResult() {
  return { status: 'cancelled_by_user', note: 'The user cancelled this tool call. The tool did not run.' };
}

// A result that says the tool did not do it: the desktop app's own first words (mcp-client.js TOOL_ERROR, tool-args.js,
// connections-core.js missingArgsText, toolCallJson.js, toolRoute.js), or the line at the end that versions up to 2.8.3
// wrote. A file that was read and begins with "Error:" is no failure. The same words: services/change_claims.py.
const FAILED = /^(?:Error: (?:the tool reported an error\.|the app did not run the tool |the tool \S+ did not run |your tool call was not valid JSON)|"[^"\n]{0,64}" is not a tool StarkLLM has)|\n\(the tool reported an error\)$/;
export function isFailedResult(result) {
  return typeof result === 'string' && FAILED.test(result.trim());
}

// the result goes on by itself once: after a run the user confirmed (or a read tool allowed for this session), when
// the chat can take it and it was not sent already
export function shouldSendResult({ executed, hasResult, canSend, alreadySent }) {
  return Boolean(executed && hasResult && canSend && !alreadySent);
}

// the arguments of the card after the desktop app's check: a path it filled in (the connection's only folder) is shown
// before the user confirms. -> { text, filled: [names], folder } or null when nothing changed
export function filledArguments(check) {
  const fill = check && check.fill;
  if (!fill || !Array.isArray(fill.filled) || !fill.filled.length || !fill.args) return null;
  const folder = Array.isArray(check.roots) && check.roots.length === 1 ? check.roots[0] : '';
  return { text: JSON.stringify(fill.args, null, 2), filled: fill.filled, folder };
}

// The result as the chat shows it (2.7.0 rc4 §53): it was shown as a bubble of the user ("You wrote: Result of the
// tool list_directory: …"), though StarkLLM wrote it. The stored message stays as it is (the backend knows a tool
// result by the tool call before it, api/chat.py); the chat shows it as a tool result, folded.
// msg: the message; before: the message before it; headings: "Result of the tool {tool}:" in every UI language (the
// UI language may have changed since). -> { tool, body } or null
const escapeRe = (s) => String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const TOOL_CALL = /```tool_call|<tool_call>/;

export function toolResultOf(msg, before, headings) {
  if (!msg || msg.role !== 'user' || typeof msg.content !== 'string') return null;
  if (!before || before.role !== 'assistant' || !TOOL_CALL.test(String(before.content || ''))) return null;
  const nl = msg.content.indexOf('\n');
  const first = (nl < 0 ? msg.content : msg.content.slice(0, nl)).trim();
  for (const heading of new Set((headings || []).filter(Boolean))) {
    const re = new RegExp(`^${escapeRe(heading.trim()).replace('\\{tool\\}', '(.+?)')}$`, 'u');
    const m = first.match(re);
    if (!m) continue;
    let body = nl < 0 ? '' : msg.content.slice(nl).trim();
    const fenced = body.match(/^```json\n([\s\S]*)\n```$/);
    if (fenced) body = fenced[1];
    return { tool: (m[1] || '').trim(), body };
  }
  return null;
}
