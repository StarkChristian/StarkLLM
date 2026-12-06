// Tables of a document in the viewer (components/DocumentViewerModal.jsx; backend services/document_tables.py).

export const TABLE_PREVIEW_ROWS = 200;

/** 0 -> A, 25 -> Z, 26 -> AA: the column names of the preview, the same as in the XLSX export and in answers. */
export function columnName(index) {
  let n = Number(index) + 1;
  let name = '';
  while (n > 0) {
    const rest = (n - 1) % 26;
    name = String.fromCharCode(65 + rest) + name;
    n = Math.floor((n - 1) / 26);
  }
  return name;
}

/** The number of the table a cited passage comes from ("Table 2 on page 3 ..."), else null. */
export function citedTable(passage) {
  const m = /^\s*Table (\d+) on page \d+/.exec(String(passage || ''));
  return m ? Number(m[1]) : null;
}
