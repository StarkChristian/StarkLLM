# Dots at the side of the chat (samples, December 2026)

Design only: no code of the app changes here. The wish: one small round dot for each question of the open chat. A dot
grows when you point at it and opens a small window with the question and the start of the answer. A click goes there.

Open `a.html`, `b.html` or `c.html` in a browser (no network needed). The bar at the top switches between a long and a
short chat, dark and light, English and Persian, wide, narrow and phone, a grown dot, touch and less motion.
`overview.html` shows all three side by side. All chats in the samples are invented.

![A, B and C side by side](png/overview.png)

## The three samples

| | A: Wave | B: Days on a line | C: Groups and list |
|---|---|---|---|
| Dots | one per question | one per question of the open day, a number for every other day | one per question up to 12, then one for several questions (64 questions: 10 dots) |
| Pointing | the dot and its neighbours swell like a wave | the dot grows and fills | the dot grows, the window lists the questions of the group |
| Where am I | the coloured dot | the line is coloured up to the filled dot | the group is filled like a small clock |
| Long chat | shows the part around you; the wheel or the arrows with a number show the rest | the day you read is open, the others fold | always at most 10 dots, and a list to search |
| Good for | quick and calm, closest to the wish | chats that go on for days | very long chats |
| Weak point | no dates beside the dots | another day needs one click first; needs the most space | a long chat needs two steps |
| Cost | smallest | middle: days, time zones, calendar in each language | largest: groups and the list |

**Recommendation: A, with the list of C behind one small button above the dots.** A is what was asked for: every
question keeps its own round dot and is one click away. The list is needed in any case, because a narrow window shows it
instead of the dots, so it costs little more to offer it everywhere. B and C alone do not give one dot per question in a
long chat. The button above the dots of A is not drawn yet; it is the one at the top of C.

## The same in all three

- **Side:** beside the side bar, where the reading starts: left in English, right in Persian and Arabic. The other side
  has the buttons of the chat and the scroll bar.
- **Fewer than 3 questions:** no dots.
- **Size:** the dot is 7 to 14 px, its button at least 24 px high and 42 px wide.
- **Window:** number, day and time, the question (2 lines), the start of the answer (3 lines). It stays open while the
  pointer moves into it; Escape closes it.
- **Pinned:** the app has no bookmarks, but it has pinned messages ("the AI keeps this message whole"). A pinned
  question has a ring. Nothing new to learn or to store.
- **Little space:** the dots never cover the text. With less than 56 px beside the text they fold into one button: in
  the column of the chat buttons, on a phone in the top bar. It opens the list. With the side bar open this happens
  somewhere between 1200 and 1280 px window width.
- **Touch:** the first tap shows the window, the second tap (or a tap on the window) goes there.
- **Keyboard:** Tab reaches the dots once; arrow keys, Page Up/Down, Home and End move; Enter goes there and puts the
  focus on the question.
- **Screen reader:** a navigation "Questions in this chat"; each dot is "Question 12 of 64: ..."; the place of the
  reader is `aria-current`.
- **Less motion:** no wave and no gliding, the dot is simply larger and the jump is immediate.
- **After a jump** the question has a ring for a moment, and its dot stays marked until the reader scrolls (the last
  questions cannot reach the top of the window).

## Very long chats and messages loaded later

- Today the app loads a whole chat at once (`GET /api/v1/chat/session/{id}`), so all dots are there from the start.
- If older messages are loaded later one day, the dots need a short list from the server (id, time, the first 120
  letters of the question and 200 of the answer), and a jump first loads the part around its message. The numbers come
  from that list, so they do not change while loading.
- A new question adds its dot at once. Until the answer begins, the window says that the answer is being written.
- An edited question or a new answer keeps its dot: the key is the message id, not the position.
- With several hundred questions A only needs to draw the dots near the visible part. The samples draw all of them
  and were tried with 64 questions, not with hundreds.

## To change in the app when this is built

- `ChatArea.jsx` scrolls to the end every time `messages` changes. While an answer is written, this would pull the
  reader back after a jump. It must only follow when the reader is already at the end.
- The place of the reader: an `IntersectionObserver` on the questions, so that scrolling stays smooth.
- New texts in all ten languages; tests for hidden below 3, the jump, keyboard, right-to-left and the narrow window.
- The phone apps have their own chat page and are not part of this.

## Make the pages and pictures again

    node design/chat-dots-2026/src/build.mjs
    bash design/chat-dots-2026/src/pictures.sh

`src/page.css`, `src/page.js` and `src/texts.json` are the source. The colours come from `frontend/src` (the two default
themes, Doodle Night and Paper).
