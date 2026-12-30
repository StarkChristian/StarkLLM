---
title: Keyboard, screen reader and colours
summary: Use StarkLLM with the keyboard only, with a screen reader and in high contrast: what the app does for you.
keywords: accessibility, keyboard, screen reader, NVDA, Narrator, VoiceOver, tab, focus, high contrast, contrast, text size
---

StarkLLM can be used without a mouse and with a screen reader. This page says what to expect. The keys are listed in [Search and keyboard shortcuts](help:search#shortcuts). Not every screen reader and every setup has been tried: if something is hard for you, please tell us ([Send a question or a suggestion](help:support#support)).

## With the keyboard only {#keyboard}

- `Tab` and `Shift+Tab` move through buttons and fields. The one that has the focus is outlined.
- A window stays in front while it is open: `Tab` does not leave it. `Esc` closes only the window on top, and the focus goes back to the button you used.
- While a meeting is being recorded, `Esc` does nothing: the recording goes on, and the recorder and the Documents window under it stay open. Pause or stop with the buttons of the recorder.
- In **Search everything** (`Ctrl+K`), `Enter` on a result you reached with `Tab` opens that result.
- After you rename, move, mark done or throw away a chat or a letter, the focus goes to that row or the one next to it, so you can go on from there.
- When a web task asks you a question, the question takes the focus (not one of its buttons, so an `Enter` meant for the message box does not answer it by mistake). After your answer, the focus goes on to the message box. `Esc` cancels editing a message you sent.
- In a narrow window the side menu opens from the menu button; when you choose a page or a chat, the focus returns to that button.
- To talk by keyboard, press `Ctrl+Shift+Space` to open **Talk** (see [Talk](help:talk#start)); hold the space bar on **Hold to speak**, press `Enter` on it once to start and once more to send, or turn on **Tap to start and stop**. `Esc` stops, and a second `Esc` closes the panel. With **Always confirm before sending**, the focus goes to **Send**: `Enter` sends, `Esc` cancels.

## With a screen reader {#screen-reader}

- A new answer is read once, when it is finished, not word by word while it is written. A slow start (the model loads, older messages are summarized) is announced once.
- An answer carries its own language and direction: a Persian answer in an English window is read in Persian. The names in the language lists are read in their own language.
- While you record your voice, the screen reader is told once that StarkLLM is listening; the clock that counts the seconds is only shown, not read out.
- The buttons in the lists of chats, letters and deadlines are described by the title of their row, so you hear which one a button belongs to.
- Every field has a label, also the password field when you add a mail account. In **Ask Lucy**, the answer box stays quiet while the answer is written, and the finished answer is read once.

## Colours, contrast and size {#contrast}

- Text fields, lists and search boxes have an edge that stands out from the page in every theme, and amber warning words are dark enough to read on every surface.
- In a narrow window, panels fit the width. A wide table in an answer scrolls inside its own box, not the page.
- Text size and theme are explained in [Themes and text size](help:appearance#themes). A line in Persian or Arabic keeps its order, also with dates.
- In Windows high contrast mode, switches keep their own colours, so the knob and the “on” state stay visible.
