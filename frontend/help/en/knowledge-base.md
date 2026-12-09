---
title: Knowledge Base
summary: Let StarkLLM read whole folders of documents on this PC, keep them searchable, and use them in your answers.
keywords: knowledge base, folder, folders, index, indexing, sync, documents, files, search my files, add folder, file types, kb
---

The Knowledge Base is a set of folders on this PC that StarkLLM reads and keeps searchable. When you turn it on in the chat, answers can use what is written in these documents.

## Add and manage folders {#kb}

Open **Knowledge Base** in the main navigation.

At the top, the box **Your knowledge base folder** shows the folder StarkLLM made for you. Put documents into it: StarkLLM reads new and changed files on its own. **Copy Path** copies its location, and in the desktop app **Open folder** opens it. StarkLLM adds this folder to the list by itself the first time; if you removed it, **Add this folder** adds it again.

> **Note:** If this folder is synced with a cloud service, StarkLLM warns you: files you put there are also uploaded to that service.

To add a sub-folder of it as its own entry:

1. Choose **Add Folder**.
2. Pick the folder in the list (double-click opens a folder, **Go up** goes back), or choose **Enter path manually** and type the path. In the desktop app you can use **Choose folder…**.
3. Optionally type a **Folder Name**, then choose **Add Folder**.

Only folders inside your knowledge base folder can be added here. For letters in other folders, use [Letters from a folder](help:letters-in#folder).

Open a folder in the list to see its documents. Opening it checks the disk for changes quietly. The buttons of a folder:

- **Sync Now**: looks for added, changed and deleted files.
- **Index All**: reads every document that is still waiting.
- **Delete Folder**: removes the folder from the Knowledge Base. The files on your computer are not deleted.

Each document shows its state (**Indexed**, **Pending**, **Indexing** or **Failed**). **Preview** shows its text, **Index** reads that one document again. Use **Filter documents…** to find a file, and **Search folders…** at the top to find a folder.

## Use it in the chat {#use}

1. In the chat, choose **Knowledge Base** above the message box. It changes to **Knowledge Base ON**.
2. Next to it, a second button shows which folders are searched, for example **Searching all knowledge base folders**. Choose it to pick the folders this workspace uses, then **Save Settings**.

Documents you added to a workspace belong to that workspace anyway; this choice is only about the Knowledge Base folders.

## Knowledge Base settings {#settings}

Open **Settings** > **Documents and letters** > **Knowledge Base**. The page lists the **Supported File Types**: PDF, TXT, MD, MARKDOWN, CSV, DOCX, XLSX, EPUB, PPTX, HTML, JSON, XML, LOG, PNG, JPG, JPEG, WEBP, TIF and TIFF. Other formats are not indexed. The page also has the switch **Auto-index on Upload**; choose **Save KB Settings** after a change.

How documents are searched is set on a separate page: see [Document search](help:document-search#rag).
