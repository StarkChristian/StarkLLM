---
title: Talk
summary: Speak to StarkLLM and hear the answer. The voice is a computer voice, and it runs on your computer.
keywords: talk, voice, speak, speaking, microphone, read aloud, answer aloud, computer voice, interrupt, tap, space bar, send when I stop speaking, hands free, read the rest
---

With **Talk** you speak to StarkLLM and hear the answer. You say what you want, StarkLLM writes it down, answers in the chat and reads the answer aloud while it is written. The conversation is saved like a typed chat.

## Have a conversation {#start}

1. Open a chat and click **Talk** (the sound-wave icon under the message box). The Talk panel opens above the message box.
2. Hold **Hold to speak**, or the space bar while the button is selected, and speak. The panel says that it is listening. Let go when you are done; a press that is much too short is ignored. Pressing `Enter` on the button, or clicking it with a screen reader, works like a tap: the first press starts and the second sends. While the microphone is open, a screen reader stays quiet, so that the microphone does not hear it.
3. StarkLLM writes down what you said, sends it and answers. The answer is written in the chat and read aloud.

You can also open Talk with `Ctrl+Shift+Space`. On a Mac, use `Cmd` instead of `Ctrl`. If Talk is already open, the key puts the focus back on **Hold to speak**. The key is listed in [Search and keyboard shortcuts](help:search#shortcuts) as “Talk with StarkLLM”.

Before it is sent, StarkLLM shows you what it wrote down: “Sending in a moment: …” with **Cancel**. After about one and a half seconds the text is sent. Press **Cancel** or `Esc` to stop it: nothing is sent and the panel says “Not sent.” Pressing the button to speak again also drops the text. If an answer is still being written, nothing is sent either: ask again when it is finished.

One turn can be up to two minutes long. With **Show the words while I speak** you see your words while you speak; when you stop, the whole recording is written down once more, and that text is sent. After 120 seconds the turn ends by itself, as if you had let go (or tapped), and what you said is sent. If the writing is slower than your speaking, the panel says “Writing slower than you speak…”.

## Choose how it works {#options}

The options are behind the gear **Talk settings** on the Talk strip, and also in **Settings** > **Look and language** > **Languages**:

- **Tap to start and stop**: tap once to start and once to send, instead of holding. This helps when you cannot hold a key.
- **Send when I stop speaking**: off by default, and it works only together with **Tap to start and stop**. When it is on, StarkLLM sends your message when it hears that you are done, so you need no second tap. StarkLLM waits for about 1.2 seconds of quiet before it sends, so a short breath does not end your turn. Leave it off if you like to pause while you think: then you decide when it is sent. If you hold the button, letting go always ends your turn.
- **Read answers aloud**: on by default. Turn it off to get the answers only as text.
- **Interrupt by speaking**: lets you stop the voice by speaking. Use headphones: without them the voice itself may interrupt. It is on by default only where the computer can keep the voice from hearing itself. While the voice speaks, StarkLLM keeps the microphone open so that it can hear you start to speak, and the panel shows “Microphone on”. When you speak over the voice, your turn ends by itself after about 1.2 seconds of quiet, because there is no button to let go. Only the loudness is measured, and the last 3 seconds of sound are kept in memory so that your first words are not lost when you interrupt. They are kept only while Talk listens, are never saved, and are dropped after each turn. Nothing is written down until you speak.
- **Always confirm before sending**: off by default. When it is on, the text is not sent after a moment. The panel asks “Is this right? …” and waits until you press **Send**; the focus is already on **Send**, so `Enter` sends it. **Cancel** or `Esc` drops it.
- **Show the words while I speak**: the same setting as when you [dictate](help:chat#dictation).

## You always know it is a computer {#computer-voice}

The voice of StarkLLM is a computer voice, and Talk says so:

- When a Talk session starts, the voice says: "Hello, this is StarkLLM. I am an AI voice, not a person. I run on your computer."
- The panel writes "You are talking to a computer program (AI), not a person. Your voice stays on this computer." for the whole session. If an AI service on the internet may make the answers (the one you chose in Settings, a cloud model, or a model of which StarkLLM cannot tell where it runs), the voice says when it starts that the answers come from an online AI service. Whenever your words can reach a place on the internet, the panel adds “Your words go to … and the answers come from there.” and lists every such place: the online service, “a web search service” when **Web Search** is on, “the websites of the web task”, “the tools you connected”, or “an AI service that may be online” where StarkLLM cannot tell.
- **Computer voice** is shown whenever StarkLLM's voice speaks.
- After a pause of about ten minutes, or after the window was in the background, StarkLLM says and writes "This is still StarkLLM, a computer program." before it talks again.
- If you ask whether you are talking to a person, StarkLLM is set to answer truthfully: it is a computer program.

These notices cannot be turned off.

## Stop {#stop}

- Press `Esc` to stop what is going on: listening, thinking or speaking. Press `Esc` again, or click the **x**, to close the panel.
- While the voice speaks, press the button (**Interrupt and speak**) to stop it and speak at once. With **Interrupt by speaking** you can also just speak.
- In tap mode, **Stop and send** ends your turn.
- Switching to another chat stops Talk too.

## What stays on your computer {#privacy}

- Your voice is written down on this computer and is not kept. The speech model and the voice run on this computer.
- The words you said are text in the chat, like a typed message. They go where a typed message would go: to the model you chose, and, if you chose a cloud provider in Settings, to that service. A notice says which. When **Web Search** is on, the question goes to the search service; with a web task or connected tools it can also reach their websites and tools. The panel names each of these places.
- If the speech model makes many mistakes in your language, the panel says so before your first turn and offers a better model: press **Fetch it**. It is fetched only when you agree, and the panel shows how far it is. [Dictating](help:chat#dictation) tells you more. If there is no voice for your language yet, the answer is only written.
- The speech model and the voice are downloaded only when you agree, and every file is checked before it is used.

## How the answer is read {#reading}

StarkLLM reads the same answer that is written in the chat. It does not shorten it and does not let the AI model say it again in other words. So the answer you hear has the same facts as the answer you see.

- Amounts, dates, reference numbers and phone numbers are read exactly as they are written in the answer.
- An account number (IBAN) is read in groups of four, so you can write it down.
- A table is read row by row: the first column, then each value with the name of its column.
- Lists are read as sentences, and the formatting marks are left out.
- Links and program code are not read. They stay in the chat.

A long answer is read up to a good place to stop. Then StarkLLM asks **Shall I read the rest?**, and the panel shows **Read the rest**. Press it to hear the rest of the answer. To ask something else, hold the button instead. The whole answer is always written in the chat.

StarkLLM uses its own voice for the language of the answer when that voice is on this computer, otherwise the computer's own voice. If there is no voice for that language, the answer stays written and the panel says so. You can add voices under **Settings** > **Look and language** > **Languages**.

## When something does not work {#problems}

- The panel says StarkLLM may not use the microphone: allow the microphone for StarkLLM in the settings of Windows (Privacy > Microphone) or of the Mac (Privacy & Security > Microphone).
- No microphone was found: connect a microphone, then try again.
- Nothing was heard: speak a little closer to the microphone.
- The microphone could not be started: another program may be using it. Close that program, then try again. If you let go of the button too early, the panel says so: hold it while you speak.
- The speech model is not on this computer yet: it is downloaded once, the first time you speak while StarkLLM may go online.
- An answer is still being written: wait until it is finished, then ask again.
- No answer came: please try again.
