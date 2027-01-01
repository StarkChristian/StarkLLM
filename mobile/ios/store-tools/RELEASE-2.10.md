# iPhone and iPad app: the version for StarkLLM 2.10 (draft)

The changes in `mobile/ios` that are merged after the 2.9 branch, as of 31 December 2026. The short text for users is
`store/<locale>/release_notes.txt`. Nothing is uploaded or published without the owner's yes, and the version and build
number are not set here.

## For users

- **Pairing asks on the computer.** The computer and this device show the same six digits, and nothing is paired before
  "Allow" is clicked there. A refusal, no click in time and "already asking about another device" have texts of their own (#1164).
- **The pairing camera.** It focuses near, enlarges a little and sets the exposure for the code; after 10 seconds without a
  code it says what helps (#1287).
- **Attached documents.** A document attached in a chat goes with the next question, so the computer looks at it first
  (#1292), and shows as a chip above the question field until the answer came (#1303).
- **Reminders while the computer is off.** Reminder days of the next 30 days are planned on the device, at most one a day at
  9:00, with a neutral text without names or amounts. Off by default, as before (#1146).
- **Report an answer.** The report marks the answer on the user's own computer and can be taken back. "Write to StarkLLM"
  opens an e-mail that the user sees first (#1095). A chat that is open takes over reports made or taken back elsewhere (#1309).
- **Cut connections.** An answer that was cut off is read again when the computer is back (#1151). One whose connection died
  without a word ends (#1150). An upload that was cut has a "Send again" button (#1158).
- **Why a file was not taken.** Too large, a wrong type, damaged, protected with a password, and more (#1159).
- **Honest state.** "StarkLLM is starting or stopped" (#1070) and "too many wrong tries" (#1142) in place of "Connected". An open app
  notices within about 15 seconds that the computer left or came back (#1308).
- **Less pairing again.** The computer's next certificate (#1130) and its own relay id (#1144) are taken by themselves, and a
  device paired without the relay takes it from the computer later (#1168).
- **Amounts** from letters are written as the app's language writes them (#954).
- **Stays open.** iOS no longer ends the app when it is left during an answer or an upload (#1153). On a Mac it survives being
  paused (#976).
- **Words.** "Computer" in place of "PC" (#1044), "No cloud account" (#1049). Italic leans in every font (#892). The name of a
  computer is shown as plain text (#1067).
- **VoiceOver and large text.** Dates are read with the month as a word (#1293). Lucy and the dot of a deadline grow with the
  text, and chat titles are not cut (#1296). "End demo", the note of a report and the edges of two text fields are easier to
  touch (#1301).
- **Wording.** 26 texts corrected in eight languages (#1294).
- **Demo.** One due date for the bill, amounts by language (#1147). It lists only its own computer (#1284).

## Needs StarkLLM 2.10 on the computer

Pairing with "Allow", reminders planned ahead, reports, the reasons for a refused file, the renewed certificate and the relay
id. With an older computer the app works as before, without them.

## Not in this version

- Portuguese, Russian, Hindi, Indonesian and Ukrainian (#1300) are prepared, not shipped.
- The AI note under the question field (#1148) waits for the lawyer.
- Talk mode on phones is planned for 2.11 (#1253).

## Open before a release

- The texts other than English and German have not been read by a speaker.
- Not checked on a real iPhone: the certificate change, the relay id, a real network loss, how fast the changed camera reads
  the code, a document that goes with a question, and the spoken dates by ear.
- The version and build number, new store pictures, and the owner's yes for the upload.
