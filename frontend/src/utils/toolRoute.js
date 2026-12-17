// Which way a tool call of the model goes. Real n8n, 16 Dec 2026: n8n offered only its reading tools, the model called
// "create_workflow_simple" without the ext__n8n__ prefix, and the page showed the card of a LOCAL read-only tool with
// "Confirm and run" (the engine then said "not enabled or not recognized"). A tool name that is no local tool:
//   - with the desktop app and a name of n8n's kind -> the n8n tool of that name; the desktop app answers a hidden or
//     made-up one with what is available (desktop/n8n.js steer), without a question;
//   - otherwise -> unknown: no card to confirm, the model is told that the tool does not exist.
import { isExternalTool } from './mcpBridge.js';

// the engine's own tools (backend/app/services/mcp_service.py)
export const LOCAL_TOOLS = ['list_workspace_files', 'search_local_kb', 'fetch_cited_chunk'];
const N8N_LIKE = /workflow|n8n|execution|backup|node_types|search_nodes|sdk_reference/i;

// name: the model's tool name; desktop: the desktop app's tool bridge is there -> { name, routed, unknown }
export function routeTool(name, desktop) {
  const n = String(name || '');
  if (!n || isExternalTool(n) || LOCAL_TOOLS.includes(n)) return { name: n, routed: false, unknown: false };
  const bare = n.replace(/^ext__n8n__/, '');
  if (desktop && /^[A-Za-z0-9_.-]{1,64}$/.test(bare) && N8N_LIKE.test(bare)) return { name: `ext__n8n__${bare}`, routed: true, unknown: false };
  return { name: n, routed: false, unknown: true };
}

// the result for the model when the tool does not exist (sent once, like a tool result)
export function unknownToolText(name) {
  const n = String(name || '').slice(0, 64);
  return `"${n}" is not a tool StarkLLM has, so nothing ran and nothing was created or changed. Do not say it ran; tell the user what you can do with the tools you were given, or that this is not available.`;
}
