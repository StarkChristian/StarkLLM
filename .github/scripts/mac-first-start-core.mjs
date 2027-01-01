// What mac-first-start.mjs checks in the catalog of the Connections page, without a Mac (so it can be tested anywhere).
// Since 2.10 the page gets every entry, also those of other systems, each with here (can be installed on this
// computer) and marks (where it works): desktop/connections-core.js catalogView with all: true.

// connections that work only on Windows: they may be listed, but never as something to install on a Mac
export const WINDOWS_ONLY = ['windows', 'excel', 'word'];

/** The problems of a catalog as the Mac app's bridge returns it ([] when it is right). */
export function catalogProblems(entries) {
  const problems = [];
  for (const id of WINDOWS_ONLY) {
    const e = entries.find((x) => x.id === id);
    if (e && (e.here !== false || (e.marks && e.marks.mac !== 'no'))) problems.push(`the Windows-only connection ${id} is offered on the Mac`);
  }
  const here = entries.filter((e) => e.here !== false);
  if (!here.length) problems.push('no connection can be installed on the Mac');
  if (here.filter((e) => e.runtimeReady).length < 3) problems.push('the runtimes for connections are missing');
  return problems;
}
