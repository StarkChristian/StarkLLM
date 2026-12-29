---
title: Talk
summary: Ask with your voice and hear the answer, with every amount, date and account number read as it is written.
keywords: talk, speak, voice, microphone, hear, listen, read aloud, conversation, headphones, hands free, read the rest
---

In Talk mode you ask with your voice and StarkLLM reads the answer to you. It is the same answer you would get by typing, and it is saved in the chat like a typed question.

## Start talking {#start}

1. Open a chat and press **Talk** in the message box, or press `Ctrl+Shift+Space` (on a Mac `Cmd+Shift+Space`) from anywhere in the window.
2. Hold **Hold to speak** (or the space bar) and speak your question. The button then says **Let go to send**.
3. Let go. Your words are written down on this computer and shown in the panel for a moment before they are sent. Press **Cancel** or `Esc` if they are not what you meant.
4. StarkLLM answers in the chat and reads the answer to you.

To ask the next question, hold the button again. Holding it while the answer is read stops the voice: the button then says **Interrupt and speak**. `Esc` stops what is happening. Pressed when nothing is happening, or with **Close**, it ends Talk mode.

## Choices in the panel {#options}

- **Tap to start and stop**: press once to start and once more to send, instead of holding the button.
- **Send when I stop speaking**: only with **Tap to start and stop**. Your question is sent when you pause.
- **Always confirm before sending**: your words wait in the panel until you press **Send**.
- **Read answers aloud**: switch it off to get the answers as text only.
- **Interrupt by speaking**: speaking while the answer is read stops the voice. Use headphones for this. Without them, the voice itself may be heard by the microphone and stop the answer.
- **Show the words while I speak**: your words appear in the panel while you are still speaking.

## How the answer is read {#reading}

StarkLLM reads the same answer that is written in the chat. It does not shorten it and does not let the AI model say it again in other words. So the answer you hear has the same facts as the answer you see.

- Amounts, dates, reference numbers and phone numbers are read exactly as they are written in the answer.
- An account number (IBAN) is read in groups of four, so you can write it down.
- A table is read row by row: the first column, then each value with the name of its column.
- Lists are read as sentences, and the formatting marks are left out.
- Links and program code are not read. They stay in the chat.

A long answer is read up to a good place to stop. Then StarkLLM asks **Shall I read the rest?**, and the panel shows **Read the rest**. Press it to hear the rest of the answer. To ask something else, hold the button instead. The whole answer is always written in the chat.

StarkLLM uses its own voice for the language of the answer when that voice is on this computer, otherwise the computer's own voice. If there is no voice for that language, the answer stays written and the panel says so. You can add voices under **Settings** > **Look and language** > **Languages**.

## Your voice and the AI notice {#privacy}

Your voice is written down on this computer and is not kept. The conversation is saved like a typed chat. When you start talking, StarkLLM says that you are talking to an AI and not to a person. When your words can leave this computer, for example to an online AI service, a web search service or tools you connected, the panel says so.

## When something does not work {#problems}

- The panel says StarkLLM may not use the microphone: allow the microphone for StarkLLM in the settings of Windows (Privacy > Microphone) or of the Mac (Privacy & Security > Microphone).
- No microphone was found: connect a microphone, then try again.
- Nothing was heard: speak a little closer to the microphone.
- The speech model is not on this computer yet: it is downloaded once, the first time you speak while StarkLLM may go online.
- An answer is still being written: wait until it is finished, then ask again.
- No answer came: please try again.
