---
title: Long-term memory
summary: Let StarkLLM remember facts you choose, such as preferences or names, and see, change, pin or delete them.
keywords: memory, long-term memory, remember, remember this, facts, preferences, suggestions, pin, forget, delete memory, export memory
---

Long-term memory holds short facts that StarkLLM should keep in mind in later chats, for example "My landlord is Mr Weber" or "Answer in short sentences". Memory belongs to a workspace: each workspace has its own.

## How memory works {#memory}

StarkLLM only keeps what you choose. Text from documents, web pages, mail or tools never becomes memory on its own. There are three ways to add a memory:

- **From a message.** Under a message in the chat, press **Remember this**. Check or shorten the text, then press **Save to memory**. If the text comes from an answer, keep only what you know is true, because answers can repeat documents or web pages. The memory keeps the workspace and the chat of that message, even if you open another chat before you press **Save to memory**. If memory is off in this workspace, the window says “Memory is off in this workspace: no answer uses this fact until you turn it on.” Tick **Also turn on memory in this workspace** to use the fact at once. If the text looks like a password, a PIN, a code, a card number or a bank account number (IBAN), StarkLLM first asks “Save this in memory?”: **Do not save** or **Save anyway**.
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

### What the list shows

A sentence at the top says what memory is. Pinned memories come first, then the others. Under each memory you see why it is there (for example "You chose “Remember this” on an answer in ..."), how many answers used it and when the last one did. **Open the chat** takes you to the chat it came from.

### What StarkLLM knows about you {#about-you}

The memory window is called **What StarkLLM knows about you**. Besides your memories, it shows under **Used in all your workspaces** what StarkLLM uses about you in every workspace:

- **About you and how to answer**: the **Answer language**, how you want to be addressed (**Call me**) and the short text about you.
- **Your details for letters**: the details that go into your letters, for example your address.

What is not given shows “Not set”. Nothing is changed here: press **Change in Settings** next to a block to change it where it belongs. Your documents and chats are not kept on this page, and deadline reminders read your letters, never this page.

## Switch memory on or off {#memory-switches}

Each workspace has two switches. You find them at the top of the memory and in **Settings > Instructions for this workspace**. They apply to you only, also in a shared workspace.

- **Use memory**: your saved memories go with your questions. In a new workspace it is **off** until you turn it on; a workspace that existed before keeps it on where you never chose. Your own choice always wins. When it is off, none of the memories is used, from the next question on, and StarkLLM makes no suggestions and shows no end-of-chat card in that workspace. The list stays, and the memory says: “Memory is off in this workspace. The facts below are kept, but no answer uses them until you turn it on.”
- **Look into earlier chats** (off unless you turn it on): see below. Turning on only this switch does not turn on **Use memory**.

## Look into earlier chats {#earlier-chats}

When this is on, StarkLLM searches your own earlier chats in the same workspace for your question, for example "What did we say about the landlord last time?". It adds up to three short passages to the answer and shows each chat under it, for example "From the chat “Landlord letter”, 3 Nov 2026". Click it to open that chat.

- Only your own chats of this workspace are searched: not other workspaces, not the chats of other people in a shared workspace, not chats in the trash, and not the chat you are in.
- Nothing is saved to memory by this. Passages of older chats can be out of date, so check what matters.
- A chat or message you delete is not searched any more.
- If you ask about an earlier chat while this is off, StarkLLM offers once to turn it on.
- When you turn it off, StarkLLM stops at once and asks whether to delete the search index of your earlier chats. Your chats stay.

## Things you could keep, and facts for all workspaces {#keep-and-global}

When you leave a chat or pause for a while, a small card in the corner may say that StarkLLM noticed something you could keep. It comes from your own messages only, never from answers, documents or web pages, and nothing is saved until you click. For each thing you can press **Keep**, **Not this**, or **Never suggest this kind** (similar suggestions then stop; you can allow them again at the bottom of the memory). The card comes at most once per chat, never when **Use memory** is off, and not at all when there is nothing to keep. If you close it, the suggestions wait under **Suggestions**.

If something is close to a memory you already have, for example a new address, the card asks "Replace “…” with “…”?". Press **Replace**, **Keep both** or **No**. A replaced memory is not deleted: it moves to **Earlier** with its dates, is not used in answers, and you can bring it back with **Restore** or delete it.

Press the globe on a memory to use it in **all my workspaces**, for example your name, your language or your address. You can keep up to 8 such facts. They count inside the same limits as other memories, they follow the **Use memory** switch of each workspace, and other people in your household never see them.

When a memory has not been used in an answer for half a year, the memory shows **Still true?** with **Yes, still true**, **Change it** and **Delete**. Nothing is ever deleted by itself.

> **Note:** Memory is stored on this computer. When protection is on, the text of your memories is stored encrypted. See [Account and protection](help:account-protection#protection).
