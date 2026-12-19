---
title: Long chats and the conversation memory
summary: See how much of the AI's memory a chat fills, summarize a long chat, and set when StarkLLM does it by itself.
keywords: tokens, context, context size, conversation memory, long chat, summary, summarize, compress, forget, meter, chat settings
---

An AI model can only read a limited amount of text at once: its context size, counted in tokens (about three quarters of a word each). Your question, the instructions, the passages from your documents and the chat so far all have to fit in it.

## The memory meter {#meter}

Below the AI model in the side bar, a small bar shows how much of the current model's context size the chat filled at the last answer, for example "6.2k / 16k · 38 %". Point at it to see what fills it: chat history, documents, the summary of the chat and instructions. Click it to open the summary of the chat.

## The summary of a long chat {#summary}

When the memory gets full, StarkLLM writes a short summary of the older part of the chat for the AI: what you asked it to keep to, facts you gave, goals, decisions, documents and open questions. Your messages stay in the chat; only what the AI reads changes. A line in the chat shows where the summary ends.

- Under an answer, choose **Summarize everything up to here** to do it yourself.
- In the summary window you can read and correct the summary, undo it, or **start a new chat with this summary**.

## Pin what must stay {#pins}

Some things must reach the AI word for word, such as a contract clause or an exact address. Choose the pin under a message: it then stays whole in what the AI reads, also in a very long chat. In the summary window you can see the pinned messages, unpin them, and pin a document of the workspace: the AI is told about it in every question, and its passages are preferred when StarkLLM searches. Up to 10 messages and 5 documents can be pinned in a chat.

## Settings for chats {#settings}

Under **Settings › Answers and AI model › Chat** you choose:

- whether long chats are summarized automatically;
- at which fill level of the memory (75 % by default);
- how many of the newest turns (a question and its answer) always stay word for word (3 by default);
- the context size of the current model. StarkLLM never goes above what this PC allows for it. Larger means the AI reads more at once, but needs more memory and answers more slowly.
