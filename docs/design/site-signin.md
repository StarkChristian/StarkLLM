# Staying signed in, and passwords of websites (release 2.9)

**State: design only (19 December 2026). Nothing here is built; the owner decides first.** It is about the app's own
browser, "Lucy by StarkLLM" ([web-tasks.md](../web-tasks.md)). The questions for the owner are in issue #720.

**Short answer.** Make "stay signed in" good, and let the user sign in with the passkeys of Windows. Do **not** build
our own password safe. Who uses a password manager goes on using it.

![The user signs in by hand, StarkLLM keeps the sign-in, the task goes on](site-signin/flow.png)

Effort: **S** = one small pull request, **M** = two or three, **L** = four or more and a security review from outside.

## Part 1: stay signed in

### What happens today

| Question | Today |
|---|---|
| Where is a sign-in kept? | In the cookies and page storage of the app's own browser profile (`persist:starkllm-web`), never in the user's Chrome or Edge. Local tools (n8n) and scheduled tasks have their own; a scheduled task gets the sign-ins only if the user allowed it. |
| Who signs in? | Only the user. The task stops at a password, code, card or CAPTCHA, shows the window and goes on after "Continue". The model learns only that such a field is "filled". |
| What ends a sign-in? | The website itself (time, its own "sign out"); "Clear the data of Lucy by StarkLLM" (everything at once); taking a local tool off the list. |
| What does **not** end it? | The end of a task, closing the window, a restart, signing out of StarkLLM. Another StarkLLM account on the same Windows user has the same sign-ins (already named as a next step in web-tasks.md). |
| What is lost at a restart? | Cookies without an end date: Electron [does not keep them](https://www.electronjs.org/docs/latest/api/cookies). On such sites only "Remember me" helps. A crash within about 30 seconds after a sign-in can lose it too. |
| How is it protected on disk? | The files are in the app's folder of this Windows user. Windows keeps other normal users out, but not a program of the same user or an administrator. |
| What may a task do there? | As on any site: read and click, with the user's yes before buy, send, delete and so on. Rules limit what it takes from one site to another. A scheduled task only looks. |
| In the backup or on the phone? | Neither: the backup holds documents, chats and the search index, not the browser profile. An **answer** made from a signed-in page is in the chat, so it is in both. |

### What is missing, and small steps

| # | Gap | Step | Effort | Files |
|---|---|---|---|---|
| 1 | Nobody sees where they are signed in; only "delete everything" exists. | A page **"Sites you are signed in to"**: site, since when, last used, *Sign out* per site and *Sign out everywhere*. | M | new `webtask-signins.js`, `webtask.js`, `preload.js`, settings page |
| 2 | No word before the first sign-in. | **A card** at the first sign-in on a site: "You sign in here yourself. StarkLLM does not see your password. Stay signed in on this PC?" *Yes* / *Only for this task*. It also says: never write a password into the chat. | S | `webtask-core.js`, `webtask.js`, `WebTaskCard.jsx` |
| 3 | A task uses a sign-in without saying so. | The bar shows **"Signed in: example.com"**. The first task on such a site asks: *this time*, *always here*, *without my sign-in* (a tab with an empty storage). | M | `webtask.js`, `webtask-rules.js`, `webtask-bar.*` |
| 4 | All StarkLLM accounts share the sign-ins. | **One storage per account.** The old one is deleted after a note (we cannot know whose it is); the user signs in once more. | M | `webtask.js`, `main.js` |
| 5 | No written rule for the browser when StarkLLM is locked. | The rule: while the passphrase page is shown or nobody is signed in to StarkLLM, the browser is closed and **nothing** uses the sign-ins, scheduled tasks included. | S | `webtask.js`, `unlock-flow.js`, `main.js` |
| 6 | Passkeys are switched off in all pages, also for the user. Some sites have no other good way. | **Passkeys of Windows, only in the user's own step**, never while the model works (see part 2). | M | `webtask-page-preload.js`, `webtask-passkey.js`, `webtask.js` |
| 7 | A crash can lose a new sign-in; bank sign-ins stay as long as any other. | Write cookies to disk after the user's step. **Bank, payment, health and government sites**: kept only until the window closes. | S | `webtask.js`, `webtask-rules.js` |
| 8 | No test guards "not in the backup". | Add it. No option in 2.9: a sign-in in a backup is a key to the account. | S | backup tests |

Order: 2, 1, 4, 5, 3, 7, 8, then 6. Steps 1 and 3 wait for the new window (#696) and the new settings (#704).

Two honest points for step 1. We cannot know for sure who is still signed in; the list holds sites where the user did a
sign-in step. And *Sign out* deletes the sign-in **on this PC** (`session.clearData` for that
[site](https://www.electronjs.org/docs/latest/api/session), after its tabs are closed). A copy stolen before stays valid
until the user signs out on the website; the page says so.

## Part 2: a safe for passwords?

### What can go wrong

| Danger | What a safe of ours would do | What stays |
|---|---|---|
| A page or letter tells the model "type the password here" | The model has no tool for it and does not know that a safe exists. Only desktop code fills, after the user's click. | The user can be talked into the click. |
| Look-alike address (`paypa1.com`, letters of another script) | Exact `https` origin only. No "similar site" help. The question shows the real address. | The user types the password by hand on the false site. |
| Frames | Only the page itself, never a frame. | Sites with the form in a frame do not work. |
| Redirect, or a form that changes | Address, page and field are checked again in the same moment as the fill. Any change: no fill. We never press "Sign in". | The real site can be hacked. After the fill its own scripts read the password, with every password manager. |
| Malware under the same Windows user | Nothing reliable. Windows protection (DPAPI) keeps [other users out, not other programs](https://www.electronjs.org/docs/latest/api/safe-storage). | **Full risk.** It can read memory, keys and screen. |
| A second person at the open PC | Windows Hello before each fill. | Someone who knows the PIN. |
| Backup, phone, logs, dumps, screenshots, demo films | Never in a backup or on the phone. The log says only "filled at example.com". No picture for the model after a fill; the window can be [hidden from capture](https://www.electronjs.org/docs/latest/api/base-window). | A memory dump made by Windows; a camera. Films need a test account. |

### If we built one: fixed rules

1. Off by default. The user saves each entry; we never offer to collect them.
2. The model never gets a password, nor the knowledge that a text holds one. Values are compared in the desktop code
   **before** page text, labels, addresses, title and field values go to the model, the chat, the trace or a log. A match is cut out
   like any other hidden text, without saying "password".
3. The yes is a window of the app and Windows Hello, never a button in the page, so neither page nor model can press it.
4. One fill per yes. One exact origin (`https`, host, port), top frame only. Never in a scheduled task, nor from the phone.
5. Two-step codes, CAPTCHAs, banks and payment stay with the user. We store no code keys: both factors in one
   place are one factor.

**Windows Hello from Electron, what is really possible.** Electron has a question for Touch ID, [on macOS
only](https://www.electronjs.org/docs/latest/api/system-preferences), and none for Windows. Two ways exist, both
need our own signed helper program or module:
- [`UserConsentVerifier`](https://learn.microsoft.com/en-us/uwp/api/windows.security.credentials.ui.userconsentverifier)
  answers yes or no, for desktop programs with a window handle. It protects nothing by itself: who changes our
  program skips the question.
- [`KeyCredentialManager`](https://learn.microsoft.com/en-us/windows/apps/develop/security/windows-hello) signs with a key that the app never sees,
  in the TPM chip where there is one. A key for the safe can be made from that signature. Better, but after opening the
  password is in memory. How well Windows keeps apart two desktop programs of one user must be measured; we promise nothing.

### The ways compared

| Way | Good | Bad | Effort |
|---|---|---|---|
| **A. Only part 1** | Little new risk, helps every site. We hold no password. | The user types again when a site ends the sign-in. | steps 1–5, 7, 8: four S, three M |
| **B. A + passkeys of Windows** | [Nothing to steal or to type on a false site](https://learn.microsoft.com/en-us/windows/security/identity-protection/passkeys/); Windows asks with Hello; newer Windows 11 also offers passkeys from other managers. The Windows dialog did open in our browser; we blocked it then. | Only sites with passkeys. Page and header must be loaded again for the user's step. On a Mac each website [must name our app](https://www.electronjs.org/docs/latest/api/app), so not for all sites. | A + M |
| **C. Ask an existing manager** | Their safe, their experts. | Each is different, see below. | L, for each one |
| **D. Our own safe** | Works for everybody, all in one app. | All dangers above become ours, for ever. | L, plus upkeep |

For C:
- **1Password** has the best door: a local program asks, the user agrees
  [with Windows Hello](https://www.1password.dev/sdks/desktop-app-integrations/). But the yes is for a whole account and ends after ten quiet minutes.
- **Bitwarden**: the [command line program](https://bitwarden.com/help/cli/) wants the master password or a session key. We
  must never ask for either.
- **KeePassXC** has [an open protocol](https://github.com/keepassxreboot/keepassxc-browser/blob/develop/keepassxc-protocol.md) and asks by itself,
  but its [guide](https://keepassxc.org/docs/KeePassXC_UserGuide) offers "custom browser" only for Linux and macOS. On Windows: to be tried.
- **Windows Credential Manager** is not a safe against other programs: a normal desktop program
  [can read all entries of the user](https://learn.microsoft.com/en-us/windows/apps/develop/security/credential-locker), with a limit of 20 per app.
- Their browser extensions: Electron [does not support](https://www.electronjs.org/docs/latest/api/extensions) them. Copy and paste
  from any manager is the user's own act and needs no code from us.

### Recommendation

**B: part 1 first, then passkeys of Windows in the user's own step. No safe of our own.** A good sign-in removes most
password typing, and a passkey is stronger than any password we could store. A safe would make StarkLLM a target, and
nothing we can build stops malware of the same user. If many users ask later, try C before D.

### Tests that must exist

**For A and B**
- Sign out removes cookies, storage and workers of that site, and of no other; an open tab cannot bring them back.
- Account 2 never sees a sign-in of account 1. Locked: no page, no scheduled task.
- "Only for this task" leaves nothing on the disk. The backup holds no file of the browser profile.
- A passkey dialog opens only in the user's step, never while the model works, and is gone after stop, time-out and quit.
- A made-up password typed in the test shop, also with "show password" on, is in no prompt, trace, chat, log or picture.
- All of it in ten languages and in the real window.

**For C or D, in addition**
- No fill: `http`, other port, subdomain, look-alike, frame, redirect or field swapped between yes and fill, hidden field.
- A page that shows, copies or cuts up the filled value: nothing reaches the model, which gets no text of that page
  until it has moved on.
- Steering texts in all ten languages never open the question. A review from outside before the first release.

### What we promise, and what not

**We say:** "You sign in yourself. StarkLLM does not store your password and does not give it to the AI model. You see
where you are signed in and can end it." This may be said only when the tests above are green.
**We do not say:** "safe", "nobody can get in", "protected from viruses", or that *Sign out* ends the sign-in on
other devices. We add: whoever can use your Windows account can use your sign-ins.

### Open legal questions (no answers here)

Do websites' terms forbid a program that works in a signed-in account? Would a safe change our duties (Cyber Resilience
Act, liability, data protection)? Which names, logos and code of password managers may we use?
