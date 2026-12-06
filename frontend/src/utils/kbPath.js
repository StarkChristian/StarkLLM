// Paths of the knowledge base folder. In Docker the engine sees it as /kb_data; without Docker (the Windows and the Mac
// app) it is a folder of this PC. The dialog "Add folder" spoke of /kb_data and containers on the Windows app, refused
// every Windows path, and its path line led nowhere (MSI, 2.7.1-t1). No imports: the tests run this file in Node.
export const WIN_PATH = /^([A-Za-z]:[/\\]|\\\\)/;

// The engine runs on this PC, not in a container: its folder is not the container's /kb_data.
export const isOwnFolder = (root) => Boolean(root) && root.replace(/[/\\]+$/, '') !== '/kb_data';

const separator = (path) => (WIN_PATH.test(path) ? '\\' : '/');
// for comparing: one kind of slash, no slash at the end; Windows does not tell upper from lower case
const plain = (path) => {
  const p = path.trim().replace(/\\/g, WIN_PATH.test(path.trim()) ? '/' : '\\').replace(/(.)\/+$/, '$1');
  return WIN_PATH.test(path.trim()) ? p.toLowerCase() : p;
};

export function joinPath(folder, name) {
  const sep = separator(folder);
  return folder.replace(/[/\\]+$/, '') + sep + name;
}

export function insideFolder(path, root) {
  if (!path || !root) return false;
  const p = plain(path), r = plain(root);
  return (p === r || p.startsWith(`${r}/`)) && !p.split('/').includes('..');
}

export const lastPart = (path) => path.split(/[/\\]/).filter(Boolean).pop() || '';

// The path line above the list: the root folder and the folders below it, each with its whole path.
export function crumbs(path, roots) {
  const root = (roots || []).find((r) => insideFolder(path, r)) || path;
  const out = [{ label: lastPart(root), path: root }];
  const rest = path.slice(root.replace(/[/\\]+$/, '').length).split(/[/\\]/).filter(Boolean);
  for (const part of rest) out.push({ label: part, path: joinPath(out[out.length - 1].path, part) });
  return out;
}
