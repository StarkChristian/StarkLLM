---
title: Chat
summary: Ask questions about your letters and documents, use the options in the message box, and ask side questions.
keywords: chat, ask, question, answer, message, send, voice, microphone, image, sources, export, summarize, compare models, web search, side question, remember
---

Ask StarkLLM about your documents in your own words. Each chat belongs to a workspace and uses its documents.

## Ask a question {#ask}

1. Click **Chat** in the sidebar. A new chat shows suggestions such as **What does this letter want from me?**. Click one, or type your own question.
2. Type in the box **Message StarkLLM or drop a file here...** and press `Enter` to send. `Shift+Enter` or `Ctrl+Enter` starts a new line.
3. To speak instead, press the microphone (**Record voice message**), talk, then press **Stop**. Your words are written into the box on this computer.
4. While an answer is being written, press **Stop generating** to end it.

If an answer takes too long on this computer, it is not lost: what was already written stays, and StarkLLM says in your language that the computer was too slow. Then ask a shorter or simpler question, or press **Open StarkLLM Model Hub** and choose a faster model.

Under an answer, **Documents** or **Knowledge base** names the files it used. Click it to see the passages and open the page. Use the buttons under a message to **Copy to clipboard**, **Edit message**, **Regenerate response**, **Remember this**, **Play audio** or **Save this answer as Word or PDF**.

**Play audio** reads the answer in the language it is written in. If this computer has no voice for that language, StarkLLM says so under the answer and, if there is one, offers it with its size. All voices are under **Settings** > **Look and language** > **Languages**; there you can also remove them.

Dates and weekdays in an answer are checked: if the AI model names a wrong deadline date or weekday, StarkLLM adds a line with the correct one. When you ask whether you should pay a letter or a pasted text message that shows signs of a scam, the answer starts with the warning, and the account number and payee from it are not repeated. When you ask about a document with signs of a scam, for example whether to enter your card details on its page, the answer does not advise you to do what the document asks: StarkLLM puts a caution in place of such advice.

Is a contract among your documents? Then you can ask “Until when can I cancel?”. If the contract asks for notice a certain time before it ends, StarkLLM counts back from the end date in the contract, not from today. If the contract gives no clear end date, StarkLLM does not work out a day: please look at the contract yourself.

If an answer writes a day in the Persian and in the Gregorian calendar, the two are the same day. When the Gregorian day comes from your documents, from your message or from a date that StarkLLM counted for this question, the Persian day beside it is the one that belongs to it, and the Gregorian date stays as it is. When the Persian day comes from your messages or documents and the Gregorian day beside it is another day, StarkLLM leaves out the Gregorian date.

StarkLLM counts dates itself and does not leave this to the AI model: the days between two dates, the days until a date, a period such as "within 14 days of receipt", working days, and dates in the Persian calendar. It does not know public holidays, so they count as working days. Please check an important date against the letter.

Above the conversation you find **Side questions**, **Summarize this chat** and **Export chat**. Point at one of these buttons, or reach it with `Tab`, to read what it does. To rename, pin, move or delete a chat, point at it in the sidebar.

The buttons of the message box explain themselves too: point at one, reach it with `Tab`, or press it long on a touch screen, and a short text says what it does.

Under the message box a line always reminds you that answers come from an AI and can contain mistakes.

From three questions on, small dots stand at the side of the conversation, one for each question. Point at a dot to see the question and the start of the answer, and click it to go there. The button above the dots, **Questions in this chat**, opens a list of all questions with a search. In a narrow window only this button is shown.

## Dictate {#dictation}

The first time, StarkLLM fetches a speech model once (about 150 MB) and shows how far it is. After that your words stay on this computer and no internet is needed. The model starts while you are still speaking.

- Before your first dictation StarkLLM asks once which languages you speak. The languages of the app, of this computer with its keyboards and of your recent chats are already ticked; one click is enough. You can change this in **Settings** > **Look and language** > **Languages** under **Languages I speak**. With several languages, buttons after each dictation offer the same recording in the others.
- The names of your open workspace and its documents help it to write names correctly. They stay on this computer.
- On a fast enough computer, StarkLLM may offer a larger speech model that makes fewer mistakes. It is fetched only when you say yes; the size is shown. You can also choose the model in the same settings.
- Persian, Arabic and Hindi: the standard speech model makes many mistakes in these languages. StarkLLM says so before your first dictation and offers a better one. On a strong computer that is the large model: it makes the fewest mistakes, but writing down takes longer. With the medium model, Persian still has many mistakes.

## Find something in a chat {#find}

Press `Ctrl+F` and type a word in **Find in this chat**. It searches your questions and the answers; the arrows lead to the **Next match** and the **Previous match**, and `Esc` closes the search.

When you have scrolled up, **To the newest** brings you back to the end.

You do not have to wait for a long answer: in the desktop app, a short notice of your computer tells you when an answer that took longer than 10 seconds is ready and StarkLLM is not in front. It shows neither your question nor the answer. You can turn it off with **Tell me when an answer is ready** in **Settings** > **Answers and AI model**.

## Options for your question {#options}

The **+** button in the message box offers **Add a file**, **Add an image** and **Add a prompt template**. You can also drop files on the window or paste a screenshot into the box. An image goes to a vision model on this computer.

Two small switches in the message box choose where the answer comes from:

- **Knowledge Base**: also search the folders of your knowledge base. When it is on, a small gear next to it shows which folders are searched and lets you choose them. See [Workspaces](help:workspaces#folders).
- **Web Search**: your question is sent to DuckDuckGo (or, if it does not answer, to Startpage, Mojeek or Wikipedia). Web search and web tasks are off while the privacy switch is set to **Offline** or **Confidential**. See [Privacy switch](help:privacy#levels). Experienced users can use [their own key of a search service](help:models#web-search-key).

Under **Modes**, the **+** menu also offers ways of working. A mode that is on shows as a coloured chip in the message box; its **x** turns it off:

- **Web task** and **Terminal**: in the desktop app on Windows, StarkLLM works on websites in its own browser, or in a project folder you choose. It asks you before booking or sending anything, and before each command or file change. Paying, buying, money transfers and signing in are always your own steps. The **Terminal** is in the menu only after you turn on **Show the terminal in the + menu** in **Settings** > **Privacy and permissions**. See [Web tasks](help:web-tasks#start).
- **Compare models**: ask a second model on this computer the same question. You then choose **Keep the first answer** or **Keep the second answer**.

If a cloud provider is chosen in Settings, a notice says which service receives your question.

## Open or read a web page {#open-page}

Write for example "Open starkllm.com" or "What does starkllm.com say?", also by voice ("stark l l m dot com").

1. The chat shows the address and the button **Open starkllm.com**. For a question about the page there is also **Read starkllm.com and answer**.
2. Nothing is opened, read or sent before you click. On Windows the page opens in StarkLLM's own browser window, on a Mac in your usual browser.
3. When the page is open in StarkLLM's own window, **Use this page for the answer** answers your question from what the window shows.

If a web search brings nothing, **Search in the browser** opens the search with your question. If the search service asks whether you are a human, you answer that there.

StarkLLM does not offer an address that is in a letter that looks like a scam. In **Offline** and **Confidential** mode no page is opened.

## Side questions {#side-question}

A side question lets you ask about one passage without changing the chat.

1. Select some text in an answer or in an open document.
2. Press **Ask about this**, which appears under the selection. You can also press the **Side questions** button above the chat.
3. Type a short question and press `Enter`.

It is answered on this computer from the selected text and the chat on screen; your documents are not searched again. Side questions are kept with the chat, and StarkLLM learns of them with your next message. Press `Esc` to close the panel.

## Temporary chat {#temporary}

For a question that nothing should keep, for example about debts or health, use a temporary chat.

1. Open a new chat that is still empty. The empty start page of a workspace works too: it makes a new temporary chat.
2. Turn on **Temporary chat**. Its hint says: “Turn on for a chat that is not saved and disappears when you close it.”
3. Ask your questions. A note above the chat says: “Temporary chat: not saved, not remembered. It disappears when you close it.”

Choose it before the first question: once you have asked, the chat stays what it is. A temporary chat is not in the chat list, in the search, on the dashboard or in **Look into earlier chats**. It neither reads nor writes the memory, and **Remember this** is not offered.

When you close it (open another chat, press **+**, change the workspace, or close or reload the window), the chat, its messages and its side questions are removed for good, and so is the text you had typed but not sent. It does not go to the **Trash**. If the window was closed hard, the chat is removed when StarkLLM starts the next time.

While the chat is open, its messages are kept on this computer only so that StarkLLM can answer; backups never contain a temporary chat. A web task that you start from a temporary chat leaves no page in the history of the browser window, and closing the chat ends the task.

## Go back in a chat {#rewind}

Under every question and every whole answer there is a menu, “Go back or start a new chat from here”, with two choices.

- **Rewind to here**: the later messages leave the chat. On a question, the question goes too and its text comes back into the message box, so you can change it. Nothing is lost: the removed messages move, as a chat of their own, into the **Trash**.
- **New chat from here**: a new chat in the same workspace and folder, with copies of the messages up to here, with their sources, and of the side questions and pins among them. Its title is “… (copy)”. The old chat stays as it is.

After a rewind, the chat shows the note “Some messages were removed here. They are in the trash.” with the button **Bring them back**. Once you have asked something new, the note says “The chat has gone on since. The removed messages are in the trash.” Then you can restore them from the **Trash** as a chat of their own, or delete them for good.

What belonged to the removed messages (side questions, pins, suggestions for the memory) goes with them and comes back with them. **Look into earlier chats** never finds the removed part.

## Passwords and card numbers {#secrets}

Before a message is sent, StarkLLM looks at what you typed. If it looks like a password, a PIN, a code or a card number, a window asks “This looks like a password, PIN or code”. StarkLLM does not need it in the chat: what you send here goes to the AI model and is saved with the chat. If a website asks for it, type it only in the website window. Press **Change the message** to go back to the box, or **Send anyway** to send it.

A bank account number (IBAN) does not stop a message, because people ask about the one printed on a bill, but StarkLLM never keeps it in the memory. The check cannot find every secret, so look at your message before you send it.

Under the message box a line says: “You are talking to an AI, not to a person. Answers can contain mistakes.”

> **Note:** Answers are generated by AI and can contain mistakes. Check important details in the original document.
