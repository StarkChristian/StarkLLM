// Features that are off on a system where they are not proven yet. Off means off in the main process, whatever the page
// asks for; the page says so (preload.js webTask.available, frontend/src/utils/webTask.js). No Electron here.
//
// macOS (docs/macos-test-plan.md, M6):
//  * terminal: the danger rules of terminal-core.js know PowerShell and bash, not zsh and the commands of macOS
//    (docs/macos-port-plan.md, P4). A command could pass that must not.
//  * webTasks: the browser window, its storage, its network rules and its scheduled runs have never run on a Mac.
const OFF = { darwin: ['terminal', 'webTasks'] };

const featureOn = (name, platform = process.platform) => !(OFF[platform] || []).includes(name);

module.exports = { featureOn, OFF };
