# Help texts that wait for their change to be merged or released

English drafts for `frontend/help/en/`. Each block says where it goes and what must be true first. Nothing here is in
the help yet, because the help only describes what a released version does. When the change is in the released
version, put the block in, then send it for translation (all 14 help languages) as for any help change.

Wording rules as everywhere: plain words, "computer" (not "PC"), no "legal", "safe" or absolute claims, no security
details.

## Waits for the 2.11 release

### phone.md, section "Away from home" (after the two extra options)

Needs: the keep-awake change (branch `line-n/keep-awake-away`, two commits) merged and released.

> By default, a computer that goes to sleep cannot be reached by your phone. To avoid that, turn on **Keep this
> computer awake while phones may connect from away**. The switch is shown while **Phones away from home** is on, and
> it is off by default. It works only while the computer is on mains power and a phone is allowed away from home. The
> screen can still turn off. On battery the computer may sleep as usual, and a phone away from home cannot reach it
> then.
>
> While an answer for a phone is being written, the computer does not go to sleep, also on battery. When the answer is
> finished, or the phone is gone, StarkLLM lets go again, at the latest after 15 minutes.

Also add to `features.json`: `{ "id": "phone-keep-awake", "help": "phone#away" }` (the anchor `{#away}` goes on the
heading "Away from home", in all languages), and one line in "When the phone cannot connect": "The computer is asleep:
turn on **Keep this computer awake while phones may connect from away**, or wake it."

### talk.md and chat.md: the speech model

Needs: TinyASR released (see `docs/roadmap.md`, step 2.11). Then the sentences about "many mistakes" in Persian,
Arabic and Hindi (talk.md "What stays on your computer", chat.md "Dictate") change: the new speech model makes far
fewer mistakes in these languages; the old model stays as a fallback, especially for English in a noisy room. Write the
real names and sizes from the release, not from this file.

## Waits for the merge of a 2.10 change (pull request in brackets)

### documents.md, section "Trash" (#1270, #1271)

Replace the bullet "**Delete for good** and **Empty the trash** ..." with:

> - **Delete for good** and **Empty the trash** remove it from this computer, and what StarkLLM stored of it is
>   overwritten. StarkLLM asks first; this cannot be undone. Backups you made before may still contain it.

and add after the bullets: "In a shared workspace, the list of activity no longer names a document that was deleted
for good. The engine's own log refers to documents by a number, not by their name, and keeps only the last three
starts."

Check the wording against the merged diff before it goes in. Do not describe how the data was stored before.

### talk.md, section "Stop" (#1274)

> - When you speak over the voice, the first words you say are not lost: they are sent with the rest of your turn.

### phone.md, "If the phone does not read the code" (#1272, #1275)

Add, if both are merged:

> - The code on the computer is large, with a white border around it. Keep the border free: do not cover it, and do
>   not zoom the window out so far that the code gets small.
> - The camera opens only when you tap the button to scan, not by itself.

### phone.md, "When the phone cannot connect" (#1278, #1279)

> - An open app notices within about 15 seconds when the computer is gone, is back, or has removed the phone.

and in "Sending a photo or a document":

> - A file you attach in a chat shows as a small tag in the message box until its question is answered.

(#1276, an open chat that follows a report made on the phone, may need one sentence in chat.md next to "Report this
answer"; decide when it is merged.)

### Not for the help

#1273 (29 February without a year) and #1280 (a menu position) need no help text.
