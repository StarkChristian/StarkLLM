---
title: Document search settings
summary: Adjust how StarkLLM finds the right passages in your documents, and add the optional reranker for better search results.
keywords: document search, search settings, retrieval, RAG, hybrid search, keyword search, query rewriting, context compression, reranker, passages, better answers
---

Before StarkLLM answers a question about your documents, it searches them for the passages that fit best and gives those to the AI model. This page lets you adjust that search. The standard settings suit most people.

## Search settings {#rag}

Open **Settings** > **Documents and letters** > **Document search**. Open the part **For experts**. All switches are on until you change them:

- **Search by words and by meaning**: combines a search by meaning with a search for your exact words. This helps with names, numbers and rare words.
- **Put the question into other words**: the AI model writes a few other versions of your question, so passages worded differently are found as well. This takes a little extra time. It is not used while web search is on.
- **Leave out repeated sentences**: removes sentences that appear more than once in the passages found, before they go to the AI model.

A change applies at once. These settings are stored on this computer and apply to your next questions.

If answers come slowly on an older computer, try turning off **Put the question into other words**. If answers miss facts that are in your documents, check that **Search by words and by meaning** is on.

## The reranker {#reranker}

At the top of the page is **Better search with a reranker (optional)**. A reranker is a second search step on this computer: a small model that understands many languages reads the best passages together with your question and puts the most fitting ones first.

1. Choose **Download** (the button shows the size). This is needed once and only works while the [privacy switch](help:privacy#levels) is on Connected.
2. When it is ready, the page says **Installed and in use** and shows how long the last search took.

After the download, the reranker works fully offline, and nothing about you or your documents is sent. Without it, search works exactly as before.

If the computer is too slow for the reranker at the moment, StarkLLM searches without it and tries again later. If it cannot be started, the page says so: choose **Remove** and download it again. **Remove** also deletes it if you no longer want it.

> **Note:** The reranker is shared by every account on this computer. Only the owner of this computer (an administrator account) can download or remove it.

For the folders that are searched, see [Knowledge Base](help:knowledge-base#kb).
