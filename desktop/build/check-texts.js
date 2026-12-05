// A release is not built while a text is still to be decided. Such a place is marked with [[TEXT PENDING: ...]] in the files
// people read (documents, notices, requirements). Run before the build of a release; not part of the tests, so that work goes on.
//
//   node build/check-texts.js
//
// A text that is written and waits for the owner's yes is marked [[OWNER APPROVAL PENDING: ...]]. It stops a release as well; a build
// only for tests goes on with a warning (npm run dist:test):
//   node build/check-texts.js --test-build
const fs = require('fs');
const path = require('path');

const MARK = /\[\[(?:TEXT|OWNER APPROVAL) PENDING[^\]]*\]\]|\[DRAFT:/g;
const APPROVAL = /\[\[OWNER APPROVAL PENDING/;
const SKIP = new Set(['node_modules', '.git', 'dist', 'data', 'build', '__pycache__', 'test', 'tests', 'private-tests']);
const READ = /\.(md|txt|rst|json|html|yml|yaml)$/i;

function pendingTexts(root) {
  const found = [];
  const walk = (dir) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, e.name);
      if (e.isDirectory()) { if (!SKIP.has(e.name)) walk(full); }
      else if (e.isFile() && READ.test(e.name) && fs.statSync(full).size < 4 * 1024 * 1024) {
        fs.readFileSync(full, 'utf8').split('\n').forEach((line, i) => { for (const m of line.match(MARK) || []) found.push(`${path.relative(root, full).split(path.sep).join('/')}:${i + 1} ${m}`); });
      }
    }
  };
  walk(root);
  return found;
}

// what stops this build, and what is only said
function decide(found, testBuild) {
  const only = testBuild ? found.filter((f) => APPROVAL.test(f)) : [];
  return { stops: found.filter((f) => !only.includes(f)), warns: only };
}

module.exports = { pendingTexts, decide };

if (require.main === module) {
  const found = pendingTexts(path.join(__dirname, '..', '..'));
  const { stops, warns } = decide(found, process.argv.includes('--test-build'));
  if (stops.length) {
    console.error(`Texts are still to be decided, so nothing is released:\n  ${stops.join('\n  ')}`);
    process.exit(1);
  }
  console.log(warns.length ? `Only for tests, not for a release. The owner's yes is missing for:\n  ${warns.join('\n  ')}` : 'No text is pending.');
}
