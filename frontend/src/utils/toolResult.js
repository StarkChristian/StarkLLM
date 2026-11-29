// The result of a tool the user confirmed, as the next message to the assistant (ToolCallCard.jsx). §52: after
// "Confirm and run" the user had to press a second button, "Send the result to the assistant"; the result now goes to
// the assistant by itself and stays visible in the card.

// heading: "Result of the tool {tool}:" in the user's language; result: the tool's text or JSON
export function toolResultMessage(heading, result) {
  const body = typeof result === 'string' ? result : `\`\`\`json\n${JSON.stringify(result, null, 2)}\n\`\`\``;
  return `${heading}\n\n${body}`;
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
