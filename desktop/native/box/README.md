# starkllm-box (spike, not built into the app)

A small Windows program that runs one terminal command of StarkLLM's task assistant walled off: an AppContainer per task
(rights only on the project folder, a temp folder and the tool folders; a PowerShell from its install folder runs in it
as a normal app container, because it cannot start in the restricted kind, and can read Windows settings but not change
them; a plain program call such as `npm test` or `git clone` starts directly, without PowerShell, in the restricted
kind, unless it is a program installed in the Windows or a Program Files folder that the restricted kind cannot start),
the internet only when the user said yes to exactly that command, and a job object (process and memory limits, no
desktop access, everything ended together). macOS and Linux need no program of their own (`sandbox-exec`, `bwrap`; see
`desktop/sandbox-core.js`).

The folders are checked by their real paths (`src/winpath.rs`, `src/places.rs`), and the rights are set by the helper's
own walk of the folder tree (`src/winacl.rs`): links are not entered, files with more than one name are only read, and
`close` takes every right of the task back.

Protocol: one request on stdin, fields separated by NUL (`desktop/sandbox-core.js` `encodeRequest`, `src/request.rs`
`parse`). Actions: `open` at the start of a task, `run` for each command, `close` at its end. Exit code: the command's,
124 when it was stopped after its time, 125 when the wall could not be set up (nothing was run).

Tests: `cargo test` runs the request tests anywhere (no dependencies). On Windows, `tests/wall.rs` runs the helper for
real (PowerShell inside the wall, writes only in the project folder, no home folder or drive root, the internet only with
the flag, time and process limits, a killed helper and the cleanup with `close`): `cargo test --release --
--test-threads=1`, with `BOX_TEST_ROOT` set to a folder outside the home folder. CI: `.github/workflows/terminal-box.yml`,
only when this code changes.

A wall that a crash left open is closed at the next start of the app (`desktop/terminal-box.js` `sweep`, from the record
`terminal-box-open.json` in the app's data folder).

State: switched off in the app (`desktop/terminal-box.js` `ON = false`). Building, signing and shipping go through review
and the normal release.
