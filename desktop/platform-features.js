// Features that are off on a system where they are not proven yet. Off means off in the main process, whatever the page
// asks for; the page says so (preload.js webTask.available, frontend/src/utils/webTask.js). No Electron here.
//
// macOS (docs/macos-test-plan.md, M6):
//  * terminal: the danger rules of terminal-core.js know PowerShell and bash, not zsh and the commands of macOS
//    (docs/macos-port-plan.md, P4). A command could pass that must not.
//  * webTasks: the browser window, its storage, its network rules and its scheduled runs have never run on a Mac.
//  * programConnections: connections that download or start a program (the catalog's npm, uv and built-in ones, .mcpb
//    bundles, Local Tools that name a program). Install, isolation, stop and removal were never shown on a Mac.
//    Connections to an address start nothing and stay.
//  * appUpdates: the app replacing itself with a newer release (docs/mac-update-design.md): never shown with two signed
//    versions. Off: nothing is loaded or installed; a newer version is named, with a link to the download page.
const OFF = { darwin: ['terminal', 'webTasks', 'programConnections', 'appUpdates'] };

const featureOn = (name, platform = process.platform) => !(OFF[platform] || []).includes(name);

module.exports = { featureOn, OFF };
