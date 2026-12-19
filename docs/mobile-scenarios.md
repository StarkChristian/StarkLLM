# Mobile scenario kit

One kit for every phone and tablet that runs a StarkLLM companion app:

- Android phone: Galaxy Z Flip5. Test the cover screen, folded, unfolded and tabletop.
- Android tablet: MatePad Pro.
- iPhone and iPad (Simulator and real device).

**When:**
- After every new Android or iOS build.
- At least once a day, light only. Nothing heavy 02:30–05:00.
- Before every mobile release, in all 10 UI languages.

**Rules:**
- On the owner's own phone, test only the StarkLLM app.
- Never change system settings there (font scale, display size, language). Never open photos, messages or other apps.
- Use test documents from the lab PC, never personal ones.

Each scenario has steps and a PASS rule. A scenario passes only if every device it applies to passes.

| # | Scenario | Steps | PASS when |
|---|---|---|---|
| M01 | Pair at home | Settings → Phone on the PC, scan the QR, accept on the PC | The phone shows the PC name and the green dot within 10 s; the drawer lists the PC |
| M02 | Pair away from home | Phone on mobile data (Wi-Fi off), the PC at home | It connects directly or over the relay; the screen says which; a question gets an answer |
| M03 | New chat in one tap | From Home, from an open chat and from the drawer, tap New chat | An empty chat opens in the chosen workspace with the keyboard up; never more than one tap |
| M04 | Ask and follow up | Ask a question about a test letter, then "why?" | The answer streams, names its sources, and the follow-up keeps the subject |
| M05 | Photo of a letter | Camera button → take a photo of a printed test letter | The document reaches the PC, is read, and appears under recent documents with sender and amount |
| M06 | File upload | Attach → Files → a PDF | Upload progress shows; the PC lists the document; a question about it is answered from it |
| M07 | Deadlines and reminder | A letter with a due date; open Deadlines | The deadline shows with the right date (Solar Hijri in fa), a reminder fires at the set time |
| M08 | Offline queue | Wi-Fi and data off, ask a question, then on again | The question waits visibly, is sent once when the PC is back, and is never asked twice |
| M09 | PC asleep | Put the PC to sleep during an answer, wake it | The phone says the PC is not reachable, then shows the finished answer without asking again |
| M10 | Stop an answer | Ask a long question, press Stop | The answer stops on the phone and on the PC within 2 s |
| M11 | Delete a chat | Delete a chat from the list | After confirmation it is gone on the phone and from the lists of the PC; on a PC with 2.8.3 or newer it is in the trash there |
| M12 | 10 languages and RTL | Switch the app language through en, zh, es, ar, fr, de, ja, tr, fa, it | No cut text, no English left over, fa/ar right to left with numbers and dates correct |
| M13 | Large text | Run M03, M04 and M07 with the device's text at its largest | Nothing important cut off; buttons reachable |
| M14 | Themes | Light, dark and two picture themes | Text readable on every screen (contrast), theme covers the whole screen |
| M15 | Dictation | Dictate a question in de, en and fa | The text matches what was said, in the spoken language |
| M16 | Fold, rotate, split | Z Flip: cover screen, folded, tabletop. Tablet: rotate, split screen with another app, list and chat side by side | Layout adapts, nothing lost while typing, no crash |
| M17 | Scam warning | Ask about the fake reminder test letter | The warning shows in the language of the document, the genuine letter gets none |

## Results

Report per round:

```
Round: <date> <app version> <device> <OS version> <PC version>
M01 PASS | M02 FAIL: <one line> (screenshot: <path>) | ...
Summary: <n>/17 PASS, new failures: ..., fixed since last round: ...
```

Every FAIL gets an issue or a fix PR. Archive results next to the desktop eval results, so trends stay visible.
