---
title: Use StarkLLM from your phone
summary: Pair the StarkLLM app for Android with this computer to ask about your documents and send photos of letters, at home or away.
keywords: phone, android, mobile, app, pair, QR code, home network, wifi, away from home, relay, photo, camera, companion
---

With the StarkLLM app for Android you can ask about your documents and send photos of letters from your phone. Your documents and the AI model stay on this computer: the phone connects to it, encrypted, and only after you paired it. The phone link is set up in the desktop app, under **Settings** > **Phone**.

## Pair your phone {#phone}

1. Install the StarkLLM app on your Android phone. The app is in a closed test on Google Play for now; the **Phone** page says how to take part.
2. Connect the phone to the same Wi-Fi as this computer.
3. On the computer, open **Settings** > **Phone**. Next to **Allow a phone on the home network**, click **Turn on**. If Windows asks whether StarkLLM may be reached on networks, allow it for private networks (your home) only.
4. Under **Pair a phone**, click **Show QR code** and scan it with the StarkLLM app. The code works once and only for a short time; if it has expired, show a new one.
5. The phone and the computer now show the same six digits. If they match, press **Allow** on the computer. A phone is paired only after you allow it, and **Do not allow** refuses it. If you do nothing for two minutes, the pairing stops.

Only show the QR code to your own phone: whoever scans it can use StarkLLM from your home network. Up to ten phones can be paired.

### If the phone does not read the code {#qr-tips}

- Hold the phone steady, with the whole code in the picture, not too close and not too far.
- A very bright screen can wash the code out. Make the screen of the computer a little darker.
- The code on the computer is large and has a white border. Keep the border free: do not cover it, and do not make the window so narrow that the code gets small.
- After about ten seconds without a result, the app suggests this too. You can also close the camera and press **Paste link**. On the computer, **Copy link** under the code gives the same link as the code. It works once, like the code, so use it only for your own phone.
- If the computer did not accept the phone, the app says so. Press **Scan again** to open the camera once more. If the code has expired, show a new one on the computer.
- The camera opens only when you tap the button to scan, not by itself.

### What a phone may do

Each paired phone is listed under **Paired phones**. Under **This phone may:** choose:

- **Ask only**: reads workspaces, chats, the inbox and deadlines, and asks questions. It changes nothing.
- **Ask and send documents**: also sends photos and documents, deletes chats and marks deadlines as done.
- **Ask, send and manage this computer**: also starts a backup and can switch StarkLLM fully offline. The phone asks for your fingerprint first.

**Remove** disconnects a phone at once. It can no longer reach StarkLLM until you pair it again.

### Sending a photo or a document

The phone sends a document or photo to this computer, and the computer reads it. The app tells you how it went:

- When the computer has read it: “The computer has read it. You can ask about it now.”
- When the computer cannot read it: “The computer cannot read this file.” This stays on the screen until you close it, because no question will find that document.
- A file larger than 100 MB is not sent. The app says so at once: “This file is larger than 100 MB, so the computer does not take it.”
- In a chat, a document you attach shows as a small tag with its name above the message box until the answer to your next question has come. The document goes with that question, so the computer looks at it first.

Photos are read on the computer, in the languages set under [Reading photos and scans](help:letters-in#ocr). When the figures of an answer may come from a photo or scan, the app shows a line under the first answer about it and on the page with its sources: “Read from a picture: please check amounts, dates and numbers against the original.”

### Deadlines and reminders on the phone

The phone shows the deadlines the computer found. It also keeps the deadlines of the next 30 days, so that reminders can come when the computer is off. **Done** on the phone marks the deadline as done on the computer too, for a phone that may send documents. In the app, under **Deadline reminders**, you can turn on reminders. When the phone is at home, it asks the computer every few hours. When the computer is off, the reminders still come, from the list the phone read last. No cloud account is used.

### Away from home

When the phone link is on, you can also turn on **Phones away from home**. Then tick **Also away from home (directly or through the relay)** for each phone that may use it. The phone then reaches this computer from other networks: directly where the networks allow it, otherwise through the StarkLLM relay. The connection stays encrypted from the phone to this computer; the relay passes on only encrypted data and never sees a question, an answer or a document.

Two more options appear: **Try a direct connection first (faster; the relay stays the fallback)**, and **Open a port on the router for direct connections (UPnP / NAT-PMP)**, which is off unless you turn it on.

### When the phone cannot connect

- The phone reaches StarkLLM only while this computer is on and StarkLLM is running.
- In the privacy modes Offline and Confidential the phone link is closed. Switch back to **Connected** to use it again. See [Privacy switch](help:privacy).
- Click **Turn off** next to **Allow a phone on the home network** to close the link for all phones.
- An open app notices within about 15 seconds when the computer is gone, is back, or has removed the phone. If the computer removed the phone, the app says that it is no longer paired, and you pair it again.
