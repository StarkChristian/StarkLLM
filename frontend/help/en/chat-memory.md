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
- In the summary window you can read and correct the summary, take it back with **Undo summary**, or choose **Start a new chat with this summary**.

StarkLLM compares the figures and dates in the summary with your messages. "(?)" after a figure means that it was not found there: please check it. If a message in the chat looked like a scam, the summary keeps that under **Warnings**. A summary can still leave something out, so pin what is important.

Are you working on a speech or a letter in a long chat? Ask “Show me the whole speech as it is now”. StarkLLM then shows the newest version word for word as it stands in the chat; the AI does not write it again. Changes you asked for that are still missing are named below it. This works when the chat holds at least two versions of the text, the workspace has no documents, and you ask for nothing else. Otherwise the AI answers, and its wording can differ: compare it with the earlier version.

## Pin what must stay {#pins}

Some things must reach the AI word for word, such as a contract clause or an exact address. Choose the pin under a message: it then stays whole in what the AI reads, also in a very long chat. In the summary window you can see the pinned messages, unpin them, and pin a document of the workspace: the AI is told about it in every question, and its passages are preferred when StarkLLM searches. Up to 10 messages and 5 documents can be pinned in a chat.

## Settings for chats {#settings}

Open **Settings** > **Answers and AI model**. There you choose whether to **Summarize long chats automatically**. The other choices are in the part **For experts**:

- **When a long chat is summarized**: how full the memory must be (75 % by default).
- **Newest questions kept word for word**: so many questions with their answers are never summarized (3 by default).
- **How much the AI reads at once**: the context size of the current model. StarkLLM never goes above what this computer allows for it. Larger means the AI reads more at once, but needs more memory and answers more slowly.
