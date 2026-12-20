// Reading a model download (POST /models/pull): one JSON line per progress step of Ollama. A failure arrives as a line
// {"error": ...} in a response with status 200, and a broken connection as a stream that simply ends. Until 2.7.0 both
// ended in "installed successfully" and the missing model was selected.

export const PULL_UNFINISHED = 'pull_unfinished';
export const OLLAMA_TOO_OLD = 'ollama_too_old'; // backend/app/services/ollama_version.py; the error carries have and need

/**
 * Reads the whole stream; onMessage(data) for every progress line. Returns when Ollama said "success", throws Ollama's
 * error (with the engine's code, when it named one), or an error with code PULL_UNFINISHED when the stream ended without either.
 */
export async function readPull(reader, onMessage = () => {}) {
  const decoder = new TextDecoder();
  let buffer = '';
  let success = false;

  const take = (line) => {
    if (!line.trim()) return;
    let data;
    try {
      data = JSON.parse(line);
    } catch {
      return; // not a progress line
    }
    if (!data || typeof data !== 'object') return;
    if (data.error) throw Object.assign(new Error(String(data.error)), data.code ? { code: data.code, have: data.have, need: data.need } : {});
    if (data.status === 'success') success = true;
    onMessage(data);
  };

  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop(); // the last line is not complete yet
    lines.forEach(take);
  }
  take(buffer + decoder.decode());
  if (!success) throw Object.assign(new Error('the download did not finish'), { code: PULL_UNFINISHED });
}
