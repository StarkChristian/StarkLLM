---
title: Letters, scans and e-mail
summary: Read photos and scans in your language, import letters from a scanner folder or from e-mail, and enter your details for reply letters.
keywords: OCR, scan, scanner, photo, picture, text recognition, reading language, watched folder, scanner folder, e-mail, email, IMAP, Gmail, app password, attachments, letters, reply letter, address, sender
---

StarkLLM can read letters you photograph or scan, and it can collect new letters by itself from a folder or from e-mail. All of these pages are in **Settings** > **Documents and letters**.

## Reading photos and scans {#ocr}

Open **Reading photos and scans**. StarkLLM reads photos and scans on this computer. Ten languages come with the program: English, Chinese, Spanish, Arabic, French, German, Japanese, Turkish, Persian and Italian. Until you choose, English, German and the language of the app are ticked.

1. Tick the languages of your letters, up to four at once. More make reading slower and less sure.
2. If a language is not installed, choose **Download** next to it first. Only this download uses the internet, and nothing about you or your documents is sent.
3. Choose **Save languages**.

A document that was already read is read again only after **Re-index**. If a letter seems to be in a language that is not turned on, the document shows a button such as **Turn on Spanish** or **Download Polish**.

A sharp, straight photo in good light is read best. Arabic and Persian letters are read less reliably than English and German ones: please compare names, amounts and dates with the letter.

If the text cannot be recognized, an AI model reads the picture, and StarkLLM takes no dates, amounts or deadlines from it.

When the figures of an answer may come from a photo or scan, a line stands under the first answer about it and in the window with its sources: “Read from a picture: please check amounts, dates and numbers against the original.” Please do so for everything that matters: a number that was read wrongly looks no different from a right one.

> **Note:** Only the administrator of this StarkLLM (its first account) can add languages or choose which ones are read.

## Letters from a folder {#folder}

Open **Letters from a folder** to watch a folder, for example the one your scanner saves to.

1. Enter the **Folder**, or in the desktop app use **Choose folder…**.
2. Choose the **Workspace** whose inbox gets the letters.
3. Optionally tick **Also import the files that are in the folder now** and **Move imported files into an 'imported' subfolder**. Without the second, your files stay where they are.
4. Choose **Add folder**.

PDFs, pictures and Word files directly in that folder are imported (files over 100 MB are not). Letters that arrive while StarkLLM is closed are imported at the next start. **Import history** lists every file (**Try again** repeats a failed one); **Stop watching** removes a folder.

## Letters from e-mail {#mail}

Open **Letters from e-mail**. StarkLLM takes the attachments (PDF, pictures, Word) of new e-mails and adds them to a workspace. It only reads: it never moves, deletes or sends an e-mail, and the text of the e-mail is not stored. Accounts can only be added in the desktop app, which keeps the password in the Windows key store.

1. Choose **Add an e-mail account**.
2. Enter the **Mail server (IMAP)**, **Encryption**, **Port**, **User name**, **Password or app password** and the **Workspace**. For Gmail, use an app password. Outlook.com and Microsoft 365 cannot be used yet.
3. Optionally change **Folders to watch** (**Show folders** lists them), the sender and subject filters, and **Check every (minutes)**.
4. Choose **Save account**.

Only e-mails that arrive after you add the account are imported. **Import older messages** fetches earlier ones from a day you choose. **Check now** checks at once. **Mark imported e-mails as read** is off by default, so nothing changes in your mailbox. When fully offline mode is on, no e-mail is checked.

## Your details for letters {#details}

Open **Your details for letters** and fill in **Full name**, **Street and house number**, **Postcode**, **Town or city** and, if you like, **Country (optional)**. Choose **Save**. Reply letters from the [inbox](help:inbox-deadlines#inbox) use these as the sender. They are stored only on this computer, encrypted when protection is on. StarkLLM never sends letters.
