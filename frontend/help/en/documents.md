---
title: Documents
summary: Add letters, scans, photos and recordings to a workspace, manage them, and record a meeting on this computer.
keywords: documents, upload, add file, letter, scan, photo, PDF, Word, recording, audio, meeting, transcript, re-index, document health, delete, web page, YouTube, note
---

Documents are the letters, scans, photos and files that StarkLLM reads for you. Each document belongs to a workspace. StarkLLM reads it on this computer and can then answer questions about it.

## Add a document {#add}

You can add files in several ways:

- On the **Dashboard**, press **Add a letter or document**.
- In the chat, press **+** and then **Add a file**.
- Drop files anywhere on the StarkLLM window.
- In **Manage Documents**, press **Upload files**.
- Right-click a file in Windows, choose **Open with** and then **StarkLLM**. See [Open with StarkLLM](help:documents#open-with).

The files go into the open workspace.

StarkLLM reads PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), EPUB, text, Markdown, CSV, HTML, JSON, XML and log files, and images (PNG, JPEG, WebP, TIFF). A file can be up to 100 MB.

A saved e-mail (.eml file) can be added like any other file. Its attachments are read too and appear as documents of their own.

Recordings such as MP3, M4A, WAV, OGG, FLAC, MP4, MOV or WebM are written down on this computer, with times. A recording can be up to 500 MB and four hours long.

While a file is being read, you can keep chatting.

## Manage your documents {#manage}

In the chat, open the **Documents** section in the sidebar and press **Manage Documents**. The **Workspace Documents** window lists every document of this workspace.

- Type in **Search documents by name...** or use the tabs (**Files**, **Web**, **YouTube**, **GitHub**, **Notes**) to find a document.
- Each document shows its state, for example **Indexed** (ready), **Failed** or **Missing**.
- Select a document to see its details and the text StarkLLM read.

For the selected document you can:

- **Open**: view it page by page, search in it, or press **Download original file**.
- **Document health**: see what StarkLLM could read and what may be missing.
- **Re-index**: read the file again and update the search.
- **Move to the trash** or **Delete for good**: see [Trash](help:documents#trash).

You can also add **+ Web URL**, **+ YouTube Video**, **+ GitHub Repo** and **+ New Note**. The first three need the internet, so they work only when the privacy switch is set to **Connected**.

## Tables in a PDF {#tables}

When a PDF has a table with lines, StarkLLM can show it as a table and save it as a file.

1. In **Manage Documents**, select the PDF and press **Open**.
2. Press **Tables** at the top. The number beside it says how many tables were found. **Text** shows the page again.
3. The columns have letters and the rows have numbers, as in a spreadsheet. **Download as CSV** or **Download as Excel (XLSX)** saves one table, **All tables as Excel (XLSX)** saves all of them in one file.

An answer about a value in a table names its cell, for example "Table 1, B2": column B, row 2. So you can find the value in the table and check it.

For a PDF you added before version 2.9.0, press **Re-index** once, so that answers can name the cells. A table without lines is read as plain text.

## Open with StarkLLM {#open-with}

In the desktop app on Windows you can open a file straight from its folder: right-click it, choose **Open with** and then **StarkLLM**. This works for PDF, Word (.docx), text, Markdown and pictures up to 100 MB. StarkLLM shows the name of the file and asks; before that, nothing is read or added.

- **Add and ask**: a copy goes to the workspace you choose. You find it there again and in later answers.
- **Only ask**: you ask about the file in this window. Neither the file nor the answers are kept, and it is read on this computer only. Of a long file, StarkLLM uses the beginning and the parts that fit your question; to search all of it, add it.

Copy a file from another computer or a network share to this computer first.

## Trash {#trash}

Chats and documents you delete go to the trash first. You can delete a document in **Manage Documents**, in its row in the inbox or in its preview, and a chat in the sidebar. Press **Undo** right away if it was a mistake.

The button **Trash** at the bottom of the sidebar shows what is there and since when. What is in the trash is still on this computer, but StarkLLM does not use it: not in lists, search or answers, not for deadlines, and not on your phone.

- **Restore** brings a chat or document back with everything you decided about it.
- **Delete for good** and **Empty the trash** remove it from this computer, and what StarkLLM stored of it is overwritten. StarkLLM asks first; this cannot be undone. Backups you made before may still contain it.
- Nothing is deleted from the trash by itself: only you empty it.

If you saved facts from a chat to the long-term memory, StarkLLM asks before it deletes the chat for good: **Keep them in the memory** or **Forget them too**. Every account sees only its own trash. A chat you delete on your phone goes to the trash on the computer. In a shared workspace, the list of activity shows “a deleted document” instead of the name of a document that was deleted for good. The first start after an update can take a few minutes: StarkLLM rewrites its data once, after it has made a copy of it, and the start screen says so.

## Record a meeting {#meeting}

1. In **Manage Documents**, press **Record a meeting**.
2. Choose the **Workspace for the document**.
3. In the desktop app on Windows you can tick **Also record the sound of this computer (an online call on this computer)**.
4. Tell everyone that you are recording, then tick **I confirm that everyone in this meeting has agreed to be recorded.**
5. Press **Start recording**. Use **Pause** and **Continue** as needed, then **Stop and write down**.

The recording is saved every 15 seconds. If it was interrupted, the window offers **Write it down** the next time. The written meeting then appears as a document in the workspace.

Select the meeting in **Manage Documents** and press **Summarize the meeting** to get **Decisions**, **Open points** and **Tasks**. Check each task and press **Add to the list** to put it into the deadline list of the inbox, or **Skip**. **Delete audio, keep text** removes the recording but keeps the text.

> **Note:** Everything stays on this computer: the recording, the text and the summary.

## Translate a letter {#translate}

To read a whole letter in your own language, open it in the preview and press **Translate**. The original and a translation in plain words, in the language of StarkLLM, stand side by side, paragraph by paragraph. For Persian and Arabic the translation runs from right to left.

- A long text goes to the model in parts. A bar shows how many are done, for example “Translating: 3 of 8 parts”. **Stop**, or closing the view, ends it; what is translated stays.
- After each part, StarkLLM checks every paragraph: amounts, dates, times, IBANs, reference codes, names after a title, company names with their legal form, e-mail and web addresses must stand in the translation as in the original. A paragraph that fails, or that the model left out, is asked once more on its own. If it is still wrong, a line under it says “Please check in the original: …” and shows the values. Nothing is guessed.
- A line without words, such as an account number, is copied without the model.

**Copy translation** copies the translation; you can also save it as Word or PDF. It carries the note “Machine translation in simple words. The original counts.” **Translate again** starts over.

Only a model that runs on this computer translates, never a cloud model. Without one you read “Translation needs a model that runs on this computer.” Nothing of the translation is stored.

## Fill in a PDF form {#forms}

Open a PDF form in the viewer: its boxes are listed under **Boxes of this form**. Choose a box and press **What do I put here?** to have it explained in plain words. If in doubt, ask the office that sent the form.

Press **Fill in** to let StarkLLM propose values. It proposes a value only where it has one from your own memory, and it says where it comes from, for example “From your memory: …”. Where it knows nothing, the box says “Not known: please type it”. Tax, insurance, ID and bank numbers are never put in by themselves: they show “Please check: …”, and you press **Use** to take one over. A box about another person says “About another person: please type it”. You can change every value. Nothing is written into the original, and signatures are never filled in. **Save filled copy** saves the result as a new document, and **Open the filled copy** shows it. Filling in a form stays on this computer: the explanation comes from the AI model on this computer, even if an online service is chosen in Settings, and the other steps use no AI model.

### Remember for the next form {#form-memory}

After **Save filled copy**, the form lists what you typed about yourself, under **Remember for the next form?**. Each line is short and uses the words of the form, for example “Date of birth: 12.08.1964”.

- All lines are ticked. Untick what you do not want to keep. Nothing is saved until you press **Remember the ticked ones**.
- IDs, tax and insurance numbers, bank numbers (IBAN), boxes about other people and values that came from your memory are never offered.
- If memory is turned off (**Use memory**), nothing is offered.
- A remembered line is an ordinary memory. You see it under **Long-Term Memory** (see [Long-term memory](help:memory#memory)) and can remove it there with **Delete memory**. The next form proposes it.

### Print the form {#form-print}

Press **Print** to print the form with the values you see in its boxes, also before you save a copy. StarkLLM prepares the pages on this computer and opens the print window of your system. The pages stay in the memory of the window while you print and are dropped afterwards; no file is created for them. At most the first 50 pages are printed. If the form has more, it says “Only the first 50 pages are printed.”
