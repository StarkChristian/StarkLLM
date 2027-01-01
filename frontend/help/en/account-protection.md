---
title: Account and protection
summary: Change your password, and lock your documents and chats on this computer with Protection, a recovery key and an optional passphrase.
keywords: account, password, change password, username, protection, encryption, lock, unlock, recovery key, passphrase, BitLocker, security, lost laptop
---

Your account is how you sign in to StarkLLM. **Protection** locks your documents and the text StarkLLM keeps about them, so that someone who copies the files from this computer sees only scrambled data.

## Your account {#account}

Open **Settings** > **Account**.

- **Username** shows the name you signed in with. It cannot be changed after registration.
- To change your password, enter your **Current Password**, then the **New Password** twice, and click **Change Password**. The new password needs at least 6 characters.

## Protect your data {#protection}

Open **Settings** > **Protection and backup** > **Protection**. Protection needs the desktop app, and only the administrator of this StarkLLM can change it. The key is kept in the Windows key store of your account, so you do not type a password every day.

### Turn on protection

1. Click **Turn on protection**.
2. StarkLLM shows **Your recovery key** once. Write it down or copy it, and keep it away from this computer. It is the only way back in if you reinstall Windows or move to a new computer.
3. Tick **I have written the recovery key down and keep it in a safe place** and click **Continue**.
4. Under **Check before turning on**, StarkLLM says how many documents and texts will be locked. Click **Lock everything now**.
5. Keep StarkLLM open while it works. If it stops, start it again: nothing is lost, and you can continue.

Before locking, StarkLLM keeps a **Safety copy** of its data. When you have checked that your chats and documents open, click **Delete the safety copy**.

The section **What this means for you** lists what is protected and what is not. Files in your Knowledge Base folder, for example, are your own files and stay as they are.

### More options

- **Start-up passphrase**: StarkLLM can ask for a passphrase (at least 12 characters) every time it starts. Then someone using your open Windows account also needs the passphrase. It is never saved; if you forget it, your recovery key opens StarkLLM.
- **Locked search index**: **Lock the search index** also hides the search data and the file names stored with it. It needs more memory while StarkLLM runs.
- **Windows drive encryption (recommended as well)**: turn on BitLocker or Device encryption in Windows Settings. It covers what StarkLLM cannot, such as file names and the programs themselves.

### Unlock StarkLLM

If **Protection** shows **Locked**, click **Unlock with the Windows key store**. If you set a start-up passphrase, enter it and click **Unlock with passphrase**. On a new computer or a new Windows account, enter your recovery key and click **Unlock with recovery key**.

> **Note:** Without the recovery key and without your Windows account, protected documents cannot be opened by anyone.

**Turn off protection** writes your documents and chats back as ordinary files and text.

## Lock StarkLLM with Windows Hello {#app-lock}

In the desktop app you can lock StarkLLM itself, so that your chats and documents stay hidden when someone else sits at your computer. It is off by default.

1. Open **Settings** > **Protection and backup** > **Protection**.
2. Turn on **Lock StarkLLM with Windows Hello**. Windows Hello opens and asks you to confirm. Turning it off asks for a confirmation too.
3. Under **Lock again after** choose **1 minute**, **5 minutes**, **15 minutes** or **1 hour**.

StarkLLM asks for Windows Hello when it starts and after you were away: when you did not use the computer, or the window was minimised or closed, for the time you chose. When the computer is locked or goes to sleep, StarkLLM locks at once. Until you confirm, StarkLLM stays locked; the button on the lock page asks again.

While StarkLLM is locked, a page with the title “StarkLLM is locked” covers the whole window: “Your chats and documents stay hidden until you unlock.” Press **Unlock with Windows Hello** to go on. The app keeps running under the page, and nothing you typed is lost. Your paired phone cannot use StarkLLM in this time: it says that StarkLLM on the computer is locked and that you unlock it there, and it keeps a question that is waiting.

StarkLLM never stores your PIN, password or fingerprint; Windows Hello does the asking. If Windows Hello is not set up on this computer, the setting says how to set it up and stays off. This lock hides StarkLLM and shuts out your phone; it does not encrypt anything. Encrypting your data is the separate **Protection** described above. If Windows Hello stops working while StarkLLM is locked, lock the computer (Windows key + L) and sign in to Windows again: StarkLLM opens.
