# The locked document safe, Windows Hello first

Status: **design, nothing built with this page.** For the versions after 2.9.0. Date: 24 December 2026.
Builds on #383 (document bank, step one, open draft) and #952 (app lock with Windows Hello, open draft).

The owner wants a locked place in StarkLLM for the papers people keep for years (passport, residence permit, tax
number, payslips, contracts), opened with **Windows Hello** (fingerprint, face or the Windows PIN) and nothing else
in the way. This page says how the safe is locked and opened, what happens when Hello is gone, how it fits the app
lock of #952, and what the owner has to decide (section 10).

The page says "safe" for the idea. The app keeps the name of #383 ("Document bank") until the owner decides otherwise.

## 1. What exists today

| Piece | Where | What it does |
|---|---|---|
| Document bank | #383 (`docbank_store.py`, `api/docbank.py`, `DocumentBank.jsx`) | Own tables; every field and file stored encrypted with a key of its own; never in search, chat, memory, phone link, tool servers or the API for other programs; sessions end after five idle minutes; country packs (DE, IR) and kind recognition by fixed rules |
| Bank lock, "confirm with this PC" | #383 (`desktop/docbank-lock.js`) | The desktop app asks Windows (or Touch ID) for a yes and hands the engine a short-lived, single-use, signed ticket; the engine opens the bank only for such a ticket |
| App lock | #952 (`hello-lock`) | Locks the whole window at start, after idle time and at the Windows lock screen; unlocks with Hello; phones get "PC locked" while it is locked |
| Protection | main (`protection.py`) | The app's own password protection and data key; the bank's key is derived from it, so the bank needs protection on |
| Encrypted backup | main | Carries the bank's tables, still encrypted |

What is missing: one design for the safe's lock that puts Hello first, a way back when Hello is gone, and one place
where the app lock and the safe lock meet.

## 2. Goals

- Opening the safe is one Hello prompt: a finger, a face or the Windows PIN. No StarkLLM password to remember for it.
- The safe asks **every time** it is opened, even when the app itself is unlocked.
- StarkLLM never sees a fingerprint, a face or the PIN; it only gets Windows' answer.
- Nothing in the safe leaves the PC by itself: not to a model, a phone, a tool, a cloud or a log.
- A user who loses Hello (new PC, Windows reinstalled, reader broken) does not lose the documents, if they kept the
  way back they chose at setup.
- Works on the smallest supported PC; no new service, no driver, no account.

## 3. Non-goals

- No cloud copy, no sync between PCs, no sharing inside a household.
- No access for the assistant in this step: the chat cannot read the safe. Handing one document to a chat is a later
  step with its own design and its own yes each time.
- No Hello on the phone. The phone never shows the safe.
- No own biometrics, no own PIN pad, no password manager features.

## 4. How it feels (user stories)

- S1. I open "Document bank". Windows shows its own box: "StarkLLM: open the document bank". I touch the reader and
  the safe opens.
- S2. I walk away. After five minutes without use, or when Windows locks the screen, the safe is closed again. The
  app may stay open.
- S3. I add a photo of my residence permit. The safe suggests the kind and shows the expiry as a badge; the morning
  brief (#902) may later count "expires in 90 days" without opening the safe (only the date, see 7.3).
- S4. I set up a new PC and restore my backup. The safe asks for my way back (section 6) once, then Hello again.
- S5. My PC has no Hello at all. At setup the app says so in plain words and offers the app's protection password as
  the lock instead.

## 5. The lock, Hello first

### 5.1 Three ways the lock can work

| Way | How it opens | What Windows gives StarkLLM | Native code? |
|---|---|---|---|
| **H1. Hello yes** (#383 today) | Windows asks (UserConsentVerifier); the desktop app turns the yes into a short-lived, single-use, signed ticket; the engine opens a session | a yes or a no | no (PowerShell with a fixed script) |
| **H2. Hello-bound key** | At setup Windows makes a key pair kept by Windows Hello (KeyCredentialManager, in the TPM where there is one). Opening the safe asks Hello to sign a fixed challenge; the safe's key is unwrapped with a secret derived from that signature | a signature that exists only after Hello | yes: a small signed helper or a native module |
| **H3. App password** | The app's protection password (exists today) | – | no |

**Proposal:** H1 now (it is built in #383 and shares the prompt with #952), H2 as the next step for Windows, H3 as the
choice for PCs without Hello. With H2 the safe's key itself depends on Hello, not only the session; H1 stays as the
fallback while H2 is not ready on a PC.

### 5.2 One Hello service for the app lock and the safe

#952 and #383 each start their own Hello prompt today. They become one module in the desktop app
(`hello-core.js`): availability check once per start, one prompt at a time, the sentence Windows shows in the UI
language, the same handling of "not set up", "cancelled", "too many tries" and "no answer". No answer is no yes.

- The app lock unlocks the window. It does **not** open the safe.
- Opening the safe always asks again, even a minute after unlocking the app. The text in the Windows box says which
  one it is ("unlock StarkLLM" or "open the document bank").
- When the app locks (idle, lock screen, sleep), the safe closes too.

### 5.3 The Hello box and the window

The Windows box should appear over the StarkLLM window and take the focus. With a PowerShell helper it belongs to a
hidden process and can open behind the window on some Windows builds. The fix is the window-bound call
(`RequestVerificationForWindowAsync` with the window handle), which needs the same native helper as H2. Until then
the safe shows "Look for the Windows box; it may be behind this window" while it waits.

### 5.4 Mac

Touch ID with the same rules (step 3 in section 9). A Keychain item that needs Touch ID is the Mac form of H2.

## 6. When Hello is gone: the way back

H2 binds the key to this PC's Hello. A new PC, a reinstalled Windows, a reset TPM or a removed Hello PIN means the
key cannot be unwrapped there. So at setup the user picks a way back, and the safe's key is also wrapped for it:

- **Recovery code** (proposed): 24 characters, shown once, "print or write it down"; the app checks it once at setup.
  Kept nowhere in the app.
- **App password**: the protection password also opens the safe, after a warning.
- **None**: the user accepts that the documents are gone with Hello (only after a clear warning).

With H1 (Hello yes) the key comes from the app's data key, so the encrypted backup plus the protection password is
already the way back; the recovery code matters from H2 on.

## 7. Data and boundaries

### 7.1 What is stored
As in #383: own tables, every field, title, file name and file sealed; plus, from H2, the wrapped copies of the safe's
key (one per way: Hello, recovery code or app password) and the public half of the Hello key. No Hello secret is
stored.

### 7.2 What can never read the safe
Chat, search index, memory, summaries, routines (#902), the phone link, tool servers, web tasks, the API for other
programs, logs and crash reports. #383 has the tests for most of these; routines get the same test when they exist.

### 7.3 Expiry dates outside the safe (optional)
To let the morning brief warn "residence permit expires in 90 days" without opening the safe, the user may allow
**only the kind and the expiry date** of a document to be kept outside the seal. Off by default; one switch per
document.

### 7.4 Backup and export
Backup carries the sealed safe. Export of one document only after a warning and a fresh Hello yes. No bulk export.

## 8. UI sketches

**Setup (first open):**

```
 Document bank
 ---------------------------------------------------------------
 A locked place for passport, permits, payslips, contracts.
 It opens only with Windows Hello: finger, face or your Windows PIN.

 If Windows Hello is gone one day (new PC, Windows reinstalled),
 you need a way back:
   (o) A recovery code to print or write down   (recommended)
   ( ) My StarkLLM protection password
   ( ) No way back: the documents are lost with Hello
                                        [ Set up with Windows Hello ]
```

**Locked:**

```
 Document bank is locked.            [ Open with Windows Hello ]
 Closes again after 5 minutes without use and when Windows locks.
```

**No Hello on this PC:** "This PC cannot use Windows Hello. You can lock the document bank with your StarkLLM
protection password instead." `[ Use the password ]` `[ How to set up Windows Hello ]`

All texts in every app language, plain words, Solar Hijri dates in Persian, right-to-left in fa and ar.

## 9. Steps

1. **Step 1 (#383 as it is, Windows first):** H1, the five-minute session, closing with the app lock, H3 for PCs
   without Hello. Bring #383 to today's main; share the Hello module with #952 (5.2). Check the Windows box on a real
   PC (it cannot run in CI).
2. **Step 2 (Windows):** H2 with a small native helper, the window-bound Hello box (5.3), the way back (section 6).
   Existing safes move to H2 at the next open with one Hello yes.
3. **Step 3 (Mac):** Touch ID with a Keychain item, same way back.
4. **Later:** hand one document to a chat with a yes each time (own design); expiry dates for the morning brief (7.3).

A step ends when it is done and checked, not on a date.

## 10. Decisions for the owner

Four decisions; each has four options, the recommendation first.

**1. What locks the safe on Windows?**

- A. **(Recommended)** Windows Hello each time the safe is opened; on a PC without Hello, the StarkLLM protection
  password instead.
- B. Windows Hello only; a PC without Hello cannot use the safe.
- C. The StarkLLM protection password only; Hello later.
- D. Both each time: Hello and the password.

Why A: one touch for most people, and nobody is shut out because their PC has no reader.

**2. What is the way back when Hello is gone (new PC, Windows reinstalled)?**

- A. **(Recommended)** A recovery code, shown once at setup, to print or write down; required before the first
  document is added.
- B. The StarkLLM protection password also opens the safe.
- C. Recovery code or password, the user chooses at setup.
- D. No way back; the user is told clearly that the documents are lost with Hello.

**3. How long does the safe stay open?**

- A. **(Recommended)** Until 5 minutes without use, and it closes at once when Windows locks the screen or the app
  locks.
- B. Only while the safe page is on screen; leaving the page closes it.
- C. Until StarkLLM is closed.
- D. The user picks 1, 5 or 15 minutes.

**4. In what order do we build it?**

- A. **(Recommended)** Step 1 now: #383 with the Hello yes (H1), sharing the Hello prompt with the app lock #952;
  the Hello-bound key and the recovery code (H2) as step 2.
- B. Wait and release the safe only with the Hello-bound key (H2) and the recovery code.
- C. Windows and Mac together in the first release.
- D. Release #383 with the protection password only; Hello in a later version.

## 11. What this design decides without asking

So the owner sees it and can object:

- The safe asks for Hello every time it is opened, also when the app is unlocked.
- No answer from Windows is a no.
- The assistant, routines and the phone never read the safe in these steps.
- No bulk export.
- The app keeps the name "Document bank" from #383 unless the owner picks another one.
- Test plan: #383's tests stay (sealed storage, no path into chat, search, phone, tools or the API for other
  programs, session end, export only on purpose); added for the shared Hello module: one prompt at a time, the four
  failure answers, the app lock closing the safe; for H2: a wrapped key opens only with its own way, a wrong recovery
  code changes nothing, moving from H1 to H2 keeps every document. The Windows box itself is checked by hand on a real
  PC with a reader, a face camera and PIN only.
