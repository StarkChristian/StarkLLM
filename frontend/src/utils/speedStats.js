// The speed line under an answer ("12.3 tok/s \u00b7 245 tok"). From the model's own count and time when the engine has
// them (Ollama: eval_count and eval_duration, without loading the model; api/chat.py keeps them with the answer as
// "speed"), else estimated from the words and the time from the first piece of the answer to the last, so the time of
// loading the model is never counted (rc2: "0.8 tok/s \u00b7 7 tok"). An answer that came in one piece has no line: it
// was written by rule (a fixed notice, rc2: "600 tok/s"), or there is no time to measure.

export function engineSpeed(speed) {
  const tokens = Number(speed && speed.tokens);
  const seconds = Number(speed && speed.seconds);
  if (!(tokens > 0) || !(seconds > 0)) return null;
  return { tokPerSec: (tokens / seconds).toFixed(1), tokens: Math.round(tokens), timeSec: seconds.toFixed(1), exact: true };
}

export function estimatedSpeed(text, firstAt, lastAt) {
  if (firstAt == null || lastAt == null || !(lastAt > firstAt)) return null;
  const words = String(text || '').trim().split(/\s+/).filter(Boolean).length;
  if (!words) return null;
  const sec = Math.max(0.1, (lastAt - firstAt) / 1000);
  const tokens = Math.max(1, Math.round(words * 1.3));
  return { tokPerSec: (tokens / sec).toFixed(1), tokens, timeSec: sec.toFixed(1) };
}
