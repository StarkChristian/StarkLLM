// How n8n results talk about the next step: in the user's terms, never with a tool's name for the user (Topol film v5,
// 17 Dec 2026: the answer said "Sie können das tun, indem Sie die Funktion \"activate_workflow\" verwenden"). The tool
// names stay for the model, marked "for you", and every result that names one ends with the rule.
const SWITCH_ON = 'To make it run by itself, the user switches it on: they say "activate it" (for example "schalte ihn ein") and confirm the card in the chat (for you: activate_workflow).';
const NO_TOOL_NAMES = 'Never name a tool (such as activate_workflow or run_workflow) to the user: say in plain words what happens or what the user can say.';
const TOOL_NAME_RE = /\b(?:list|get|create|update|set|test|run|show|activate|deactivate|delete|restore|search|validate)_[a-z_]+\b/;
// a result whose text names a tool gets the rule once, at the end
function plain(out) {
  if (!out || typeof out.text !== 'string' || !TOOL_NAME_RE.test(out.text) || out.text.includes(NO_TOOL_NAMES)) return out;
  return { ...out, text: `${out.text}\n${NO_TOOL_NAMES}` };
}
module.exports = { SWITCH_ON, NO_TOOL_NAMES, plain };
