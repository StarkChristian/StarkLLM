---
title: Privacy switch and network
summary: Choose Connected, Offline or Confidential, see what each mode blocks, and check every connection StarkLLM makes.
keywords: privacy, offline, fully offline, confidential, connected, internet, network, connections, telemetry, cookies, site rules, local tools, network log, export
---

StarkLLM sends nothing unless you turn on an online feature. The few exceptions are named here: the model downloads at the first start, the update check (if you allow it), web tasks you start and the phone link away from home through the StarkLLM relay. The privacy switch in the top bar lets you cut all connections at once, and **Settings** > **Privacy and permissions** shows every connection the app has made.

## The three privacy modes {#levels}

The switch is at the end of the top bar on every page. It has three positions:

- **Connected**: the internet features you turned on are allowed, for example web search, web tasks, updates, model downloads, online AI providers and the phone link.
- **Offline**: StarkLLM sends nothing to the internet. Web search, web tasks, updates, downloads, online AI providers, tool servers and the phone link are off. Everything on this computer keeps working: chat, documents, search and the AI model.
- **Confidential**: like Offline, and StarkLLM also runs no tasks in a project folder and its copy buttons put nothing on the clipboard. StarkLLM never sends your documents out of this computer.

Hold the pointer over a position to read what it allows. A more private mode is set at once. A less private mode asks first: choose **Switch to Connected** (or **Switch to Offline**) to confirm, or **Stay private** to keep the current mode. Offline and Confidential also end what is running at that moment: downloads and online answers stop at once. Two exceptions: a web search that is already running can take a few more seconds, and with Docker, a download of the engine itself that has already started runs to its end. The switch is also a badge: its word shows at all times which mode StarkLLM is in, **Connected**, **Offline** or **Confidential**. Its hover text says: “Connected: the internet features you turned on are allowed (web search, web tasks, updates, model downloads, online AI providers, phone link). Every connection is listed in Settings > Privacy and permissions.” “Offline: nothing goes to the internet. No web search, web tasks, updates, downloads, online AI providers, tool servers or phone link. Everything on this PC keeps working.” “Confidential: like Offline, and StarkLLM also runs no tasks in a project folder and copies nothing to the clipboard. Your documents never leave this PC.”

The mode is kept after a restart and is enforced by the app and its engine, not only by the page. While you are Offline or Confidential, the **Web Search** switch and the **Web task** mode in the chat are shown off; what you had turned on comes back when you return to Connected.

> **Note:** The first start needs the internet once, to download the engine and an AI model. Do this before you switch to Offline.

In the desktop app, the tray menu shows the current mode as well.

## The Privacy and permissions page {#settings}

Open **Settings** > **Privacy and permissions**. There you find:

- **Privacy mode**: the same switch as in the top bar, with a short explanation.
- **What each mode blocks**: a table that shows, feature by feature, what is **Allowed** and what is **Switched off** in each mode.
- In the desktop app, the section for **Lucy by StarkLLM**, the browser window used for web tasks: **Delete its cookies and sign-ins**, your choice for **Cookie banners in web tasks** (**Accept**, **Only necessary**, or not decided yet), the site rules you set ("always allowed" or "never", each with **Remove**), **Local tools on this computer** and **Scheduled web tasks**. See [Web tasks](help:web-tasks).
- **Connections**: the list of every outgoing connection of the app and its engine, with time, destination, purpose, size and result.

Above the list you can show **All** connections, only those that **Left this computer**, or only those that were **Blocked**. Untick **Live** to stop the list from updating, use **Refresh** to update it by hand, export it as **CSV** or **JSON**, or delete it with **Clear list**.

The list shows the host and the size, never a page address, a search term or a file name. It is kept on this computer only. StarkLLM sends no usage data (telemetry) in any mode.

Programs that StarkLLM does not control, such as Ollama itself, Docker or your own browser, are not in this list.

The log of StarkLLM's engine names a document only by a number, not by its name or its folder. The log of the engine without Docker keeps only its last three starts.
