// For a chat model that cannot use tools: { name, installed, size_bytes } of the one that can on this PC, or null (the
// model has tools, nothing is known about it, or the engine does not answer). backend: /models/tools
export async function toolModelOf(model, token, get = fetch) {
  try {
    const r = await get(`/api/v1/chat/models/tools?${new URLSearchParams({ model })}`, { headers: { Authorization: `Bearer ${token}` } });
    const found = r.ok ? (await r.json()).tool_model : null;
    return found && found.name ? found : null;
  } catch {
    return null;
  }
}
