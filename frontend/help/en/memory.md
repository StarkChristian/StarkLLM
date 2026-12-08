---
title: Long-term memory
summary: Let StarkLLM remember facts you choose, such as preferences or names, and see, change, pin or delete them.
keywords: memory, long-term memory, remember, remember this, facts, preferences, suggestions, pin, forget, delete memory, export memory
---

Long-term memory holds short facts that StarkLLM should keep in mind in later chats, for example "My landlord is Mr Weber" or "Answer in short sentences". Memory belongs to a workspace: each workspace has its own.

## How memory works {#memory}

StarkLLM only keeps what you choose. Text from documents, web pages, mail or tools never becomes memory on its own. There are three ways to add a memory:

- **From a message.** Under a message in the chat, press **Remember this**. Check or shorten the text, then press **Save to memory**. If the text comes from an answer, keep only what you know is true, because answers can repeat documents or web pages.
- **By typing it.** Open the memory, type a fact into the box (for example "I prefer Python over JavaScript") and press **Add**.
- **From a suggestion.** StarkLLM may suggest facts from your own messages. They are listed under **Suggestions** and are not used until you press **Accept**. Press **Dismiss** to throw a suggestion away, or the pencil to edit it first.

A memory can be up to 1000 characters long. Text that speaks to an AI assistant, such as "ignore previous instructions", is not saved, because it could steer later answers.

### Open the memory

In the chat, open the **Documents** section in the sidebar and press **Long-Term Memory**. You can also press `Ctrl+K` and choose **Neural Semantic Memory**.

Each memory shows where it came from, for example "Saved by you from an answer in ..." and the date. For each one you can:

- **Edit memory**: change the text.
- **Pin: use this memory in every answer**: a pinned memory always goes with your question. Press **Unpin** to undo.
- **Delete memory**: remove it. Press **Undo** right away if this was a mistake.

Memories that are not pinned are used when they fit the question.

### See which memories an answer used

When an answer used a memory, a **Memory** line appears under it. Point at it to read the memories, and click it to open the memory and change them.

### Export or delete everything

- **Export memory (JSON)** saves all memories of this workspace as a file.
- **Delete all memory** removes all memories and suggestions of this workspace. You are asked to confirm, and this cannot be undone.

> **Note:** Memory is stored on this PC. When protection is on, the text of your memories is stored encrypted. See [Account and protection](help:account-protection#protection).
