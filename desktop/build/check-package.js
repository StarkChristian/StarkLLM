// What is in the app: no tests, no test data, no tools for trying things out. Runs after every pack (package.json "afterPack",
// build/mac/test-config.js) and stops the build when one of them is back; also by hand:
//   node build/check-package.js dist/win-unpacked/resources
const fs = require('fs');
const path = require('path');

const NOT_INSIDE = /^(test|testdata|tools|build|dist|private-tests)(\/|$)|(^|\/)[^/]*\.test\.(m?js|cjs)$/;
const NEEDED = ['main.js', 'preload.js', 'engine.js', 'package.json', 'splash.html', 'locales/de.json', 'connections/catalog.json', 'connectors/obs-mcp.js'];

// the files of app.asar (with the unpacked ones), without the libraries
function filesOf(resources) {
  const asar = path.join(resources, 'app.asar');
  const { listPackage } = require('@electron/asar');
  const all = listPackage(asar, { isPack: false }).map((f) => f.replace(/\\/g, '/').replace(/^\//, ''));
  const unpacked = path.join(resources, 'app.asar.unpacked');
  if (fs.existsSync(unpacked)) for (const f of fs.readdirSync(unpacked, { recursive: true })) all.push(String(f).replace(/\\/g, '/'));
  return [...new Set(all)].filter((f) => !/^node_modules(\/|$)/.test(f));
}

function problems(files) {
  const bad = files.filter((f) => NOT_INSIDE.test(f)).map((f) => `must not be in the app: ${f}`);
  return [...bad, ...NEEDED.filter((f) => !files.includes(f)).map((f) => `missing in the app: ${f}`)];
}

function check(resources) {
  const files = filesOf(resources);
  const found = problems(files);
  if (found.length) throw new Error(`The app's files:\n  ${found.slice(0, 20).join('\n  ')}${found.length > 20 ? `\n  (${found.length - 20} more)` : ''}`);
  return files;
}

// electron-builder: afterPack
module.exports = async (context) => {
  const resources = context.packager.getResourcesDir ? context.packager.getResourcesDir(context.appOutDir) : path.join(context.appOutDir, 'resources');
  console.log(`  - the app holds ${check(resources).length} files of StarkLLM, no tests or tools`);
};
Object.assign(module.exports, { filesOf, problems, check });

if (require.main === module) {
  try {
    console.log(check(process.argv[2]).join('\n'));
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
}
