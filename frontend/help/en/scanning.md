---
title: Scanning letters
summary: Scan a letter with a scanner on your home network, let your scanner save into a folder, or photograph it with your phone, and get pages that read well.
keywords: scan, scanner, scan a letter, network scanner, printer, all-in-one, feeder, glass, both sides, two-sided, pages, PDF, photo, phone, camera, dpi, address, IP address
---

There are three ways to bring a paper letter into StarkLLM. Each one ends in the **Inbox**, where the letter is read like any other document.

1. **Scan a letter** in the **Inbox**: a scanner on your home network scans straight into StarkLLM, with no driver to install.
2. **Letters from a folder**: your scanner, or its own app, saves into a folder, and StarkLLM collects the letters from there.
3. **A photo with your phone**: the StarkLLM app for Android sends the photo to this computer.

## Scan with the scan button {#scan}

Many network scanners and all-in-one printers from the last ten years can scan straight into StarkLLM. The scanner and this computer must be on the same home network, and the privacy switch must be on **Connected**.

1. Open **Inbox** and choose **Scan a letter**.
2. StarkLLM looks for scanners on your home network for a few seconds. Choose yours from the list. The first time, a scanner found on the network is added to the list for next time.
3. Under **Where is the letter?** choose **On the glass** or **In the feeder**. With the feeder you can tick **Both sides** if your scanner can scan both sides. Choose **Grey (best for reading)** or **Colour** and the **Workspace** that gets the letter.
4. Put the letter in as the window says and choose **Scan**. The pages appear as small pictures.
5. Check the pages. **Turn** turns a page, **Move earlier** and **Move later** change the order, **Remove** takes a page out. **Scan more pages** adds the next pages to the same letter.
6. Choose **Add to inbox**. All pages become one PDF, and StarkLLM starts reading it.

Closing the window before **Add to inbox** throws the pages away. Nothing is kept from an unfinished scan.

### If no scanner is found {#find}

Some scanners do not answer the search, or the home network does not pass it on. Then type the scanner's address into **Address of the scanner, for example 192.168.1.40** and choose **Add scanner**. The address is shown on the scanner's display or on its network page, or in the list of devices of your home router. If your scanner uses another port, add it after a colon, for example `192.168.1.40:8080`.

Check also that the scanner is switched on and connected to the same network as this computer, and that it is not a guest network. If your scanner cannot scan over the network, use [Letters from a folder](help:letters-in#folder) instead.

Only the administrator of this StarkLLM (its first account) can add a scanner or remove one from the list with **Remove scanner** (the bin next to its name). Everyone can scan with a scanner that is on the list.

### Messages from the scanner {#messages}

- **The feeder is empty**: put the pages into the feeder and choose **Scan** again.
- **Paper jam in the scanner** or **The lid or the feeder of the scanner is open**: clear the jam or close the lid on the scanner itself, then scan again.
- **The scanner is busy**: someone else is scanning or printing. Wait a moment.
- **The scanner does not answer**: it may be switched off, asleep or on another network. Wake it up and try again.
- **The scanner identifies itself differently than before**: if you replaced the scanner or reset it, remove it from the list and add it again. If you did not, ask whoever looks after your network before you go on.

> **Note:** The scan button talks only to the scanner on your home network. Your pages go from the scanner to this computer and nowhere else. StarkLLM refuses addresses on the internet. In **Offline** and **Confidential** the scan button is off; switch to **Connected** to use it.

## Scan into a folder {#folder}

Almost every scanner can save into a folder, either from its own buttons ("scan to folder" or "scan to PC") or with the program or app that came with it. Set it to save PDF files into one folder on this computer, then open **Settings** > **Documents and letters** > **Letters from a folder** and add that folder. Every new scan in it appears in the **Inbox** by itself. See [Letters from a folder](help:letters-in#folder).

## Photograph a letter with your phone {#phone}

With the StarkLLM app for Android paired to this computer, you can photograph a letter and send it. The computer reads the photo; see [Sending a photo or a document](help:phone#phone).

## Pages that read well {#tips}

StarkLLM reads every word on this computer. The better the page, the fewer mistakes in names, amounts and dates.

- Scan in grey at 300 dpi. Colour is only needed for coloured forms; it makes the file bigger without reading better.
- Scan the whole page with a small white margin, flat, with no fold over the text.
- One letter per scan. A letter with several pages is fine: scan all its pages together.
- For a photo: daylight from the side, no flash, the phone held straight above the page, and the page on a dark table so its edges are clear.

Arabic and Persian letters are read less reliably than English and German ones. Please compare names, amounts and dates with the paper letter, as [Reading photos and scans](help:letters-in#ocr) explains.
