// The chat model the user chooses is saved to the account (default_model), the same way Settings saves it. Help, letters,
// file questions, the phone and other parts of StarkLLM that do not send a model of their own use that saved one, so a
// choice made in the Model Hub or a hint must be saved too. Pure, node tests it (tests/accountModel.test.mjs).

/** Saves only the model: the account's temperature, top_p and max_tokens stay (the engine keeps what is not sent).
 *  Gives true when it was saved. */
export async function saveChatModel(token, name, fetchFn = fetch) {
  if (!token || !name) return false;
  try {
    const r = await fetchFn('/api/v1/auth/generation-settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ default_model: name }),
    });
    return Boolean(r && r.ok);
  } catch {
    return false;
  }
}
