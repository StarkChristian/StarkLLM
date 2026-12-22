// Two workspaces may have the same name (one of them can be shared by another account), but the list then shows two
// equal lines: the dialog says so before it is created (MSI, 2.7.1-t1). No imports: the tests run this file in Node.
export const sameName = (a, b) => {
  const plain = (s) => String(s || '').normalize('NFKC').trim().replace(/\s+/g, ' ').toLocaleLowerCase();
  return plain(a) !== '' && plain(a) === plain(b);
};

// The workspace that already has this name, or null.
export const workspaceNamed = (name, workspaces) => (workspaces || []).find((w) => sameName(w.name, name)) || null;

// "Workspace 3" for an empty name: the first number that is free. It is stored in English and shown in the language of
// the user (utils/givenNames.js): shown(name) is what the list shows, and that must be free as well.
export function freeWorkspaceName(workspaces, shown = (name) => name) {
  for (let n = (workspaces || []).length + 1; ; n++) {
    const name = `Workspace ${n}`;
    if (!workspaceNamed(name, workspaces) && !workspaceNamed(shown(name), workspaces)) return name;
  }
}
