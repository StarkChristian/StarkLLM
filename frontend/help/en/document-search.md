---
title: Document search settings
summary: Adjust how StarkLLM finds the right passages in your documents, and add the optional reranker for better search results.
keywords: document search, search settings, retrieval, RAG, hybrid search, keyword search, query rewriting, context compression, semantic chunking, reranker, passages, better answers
---

Before StarkLLM answers a question about your documents, it searches them for the passages that fit best and gives those to the AI model. This page lets you adjust that search. The standard settings suit most people.

## Search settings {#rag}

Open **Settings** > **Documents and letters** > **Document search**. All switches are on until you change them:

- **Semantic Chunking**: splits documents at boundaries of meaning instead of after a fixed number of characters.
- **Hybrid Search (Vector + TF-IDF)**: combines a search by meaning with a search for your exact words. This helps with names, numbers and rare words.
- **Query Rewriting**: the AI model writes a few other versions of your question, so passages worded differently are found as well. This takes a little extra time. It is not used while web search is on.
- **Context Compression**: removes sentences that appear more than once in the passages found, before they go to the AI model.

Choose **Save** after a change. These settings are stored on this PC and apply to your next questions.

If answers come slowly on an older PC, try turning off **Query Rewriting**. If answers miss facts that are in your documents, check that **Hybrid Search** is on.

## The reranker {#reranker}

Further down the page is **Better search with a reranker (optional)**. A reranker is a second search step on this PC: a small model that understands many languages reads the best passages together with your question and puts the most fitting ones first.

1. Choose **Download** (the button shows the size). This is needed once and only works while the [privacy switch](help:privacy#levels) is on Connected.
2. When it is ready, the page says **Installed and in use** and shows how long the last search took.

After the download, the reranker works fully offline, and nothing about you or your documents is sent. Without it, search works exactly as before.

If the PC is too slow for the reranker at the moment, StarkLLM searches without it and tries again later. If it cannot be started, the page says so: choose **Remove** and download it again. **Remove** also deletes it if you no longer want it.

> **Note:** The reranker is shared by every account on this PC. Only the PC owner (an administrator account) can download or remove it.

For the folders that are searched, see [Knowledge Base](help:knowledge-base#kb).
