// For tests that load a file of the app without starting it: require('electron') gives a path as text, as the package itself
// does outside of Electron, without looking for the program. Where the program is missing the package installs it when it is
// loaded, and test files run side by side: two of them unpacked it into the same folder and one failed ("Electron failed to
// install correctly"). "npm test" installs it before the tests, "node --test" does not. Only test/fuses.test.js reads the
// real program. Load this before the file of the app.
const Module = require('module');

const load = Module._load;
Module._load = function (name, ...rest) {
  return name === 'electron' ? 'electron' : load.call(this, name, ...rest);
};
