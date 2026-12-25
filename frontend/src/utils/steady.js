// Functions that stay the same while what they do changes. The page makes its handlers anew with every drawing; handed on
// as they are, each word of a growing answer drew every message of the chat again (issue: see tests/chatRedraw.test.mjs).
//
// steadyHandlers() gives a function: handlers -> an object with the same names. Each name keeps one function for good,
// which calls the newest handler; null stays null (a button that is not offered). The object itself is another one only
// when a name comes, goes or changes between a function and null.
export function steadyHandlers() {
  let latest = null;
  let given = null;
  const made = new Map();
  return (handlers) => {
    latest = handlers;
    if (!handlers) { given = null; return handlers; }
    const next = {};
    for (const [name, value] of Object.entries(handlers)) {
      if (typeof value !== 'function') { next[name] = value; continue; }
      if (!made.has(name)) made.set(name, (...args) => { const now = latest && latest[name]; return typeof now === 'function' ? now(...args) : undefined; });
      next[name] = made.get(name);
    }
    const names = Object.keys(next);
    if (!given || names.length !== Object.keys(given).length || names.some((n) => !Object.is(next[n], given[n]))) given = next;
    return given;
  };
}
