---
title: Web tasks and the terminal
summary: Let StarkLLM do a task on websites in its own browser, repeat it on a schedule, or work in a project folder, always asking before risky steps.
keywords: web task, browser, Lucy by StarkLLM, website, flights, prices, take over, stop, schedule, repeat, terminal, project folder, commands, files, cookie banner
---

With a web task, StarkLLM works on websites for you, for example to compare prices. It uses its own browser window, **Lucy by StarkLLM**, never your own browser. Web tasks and the terminal work only in the desktop app on Windows, not yet on the Mac. Web tasks need the privacy switch on **Connected**.

## Start a web task {#start}

1. In the chat, open the **+** menu and choose **Web task** under **Modes**. A blue **Web task** chip appears in the message box.
2. Type the task, for example "Find the cheapest train from Berlin to Hamburg next Friday", and send it.
3. StarkLLM opens its browser window. A card in the chat lists the steps.

While the AI works, a violet frame surrounds the page and your clicks do not reach it. To do something yourself, choose **Take over**; when you are finished, choose **Hand back to StarkLLM**. **Stop** in the browser window ends the task, and so does closing the window.

StarkLLM asks before it acts:

- Before a click that can book, send or delete, the card asks you to choose **Allow this click** or **Do not allow**.
- Paying, buying, money transfers and signing in are always your own steps. StarkLLM does not press a button it recognizes as paying, buying or moving money, not even after a yes: the task stops before it and tells you which step is left for you. When it is not sure, it asks you first.
- StarkLLM also looks at the page itself, and when in doubt it asks instead of stopping. When several signs of paying come together (for example a checkout page with a field for a card, or a form for an account number and an amount), it presses no button that acts and sends nothing from the form, whatever the button says; the task stops there and tells you which step is left for you. When there is only one sign (for example a saved card, or a total with a way to pay), it asks you first. Choose **Allow this click** only if the click does not pay, buy or sign in; otherwise choose **Do not allow** and do it yourself. A button whose whole name is a paying word, such as "Buy now", still stops the task.
- StarkLLM never types passwords, payment details or codes, never answers a check that you are a person, and never ticks a box that accepts terms. Do these steps yourself in the window, then press **Continue** (or **Skip**).
- Before it works on a bank, payment, health or government site, it asks: **Allow for this task**, **Always allow this site**, **Not now** or **Never on this site**. Adult sites are blocked.
- At the first cookie banner, it asks once whether you **Accept** cookies or want **Only necessary**, and remembers your answer for all websites.

When the task is done, the answer stays in the chat. You can **Save this page to the workspace** and ask about it later. **Open Lucy by StarkLLM** opens the browser for your own use. Web tasks work much better with a larger local model (14B or more).

## The browser for yourself {#browser}

The large button **Open the browser** above the menu opens the browser window at any time. It also says when Lucy needs you; her question is in the chat.

- Type a web address or a search at the top. Searches go to DuckDuckGo, and only when you press `Enter`.
- You can open several tabs, keep pages under **Favourites** and find visited pages under **History**. Both are kept encrypted on this computer only.
- The start page shows **Often used** and **Pick up where you left off**. **Clear history** empties both.

The browser is off in **Offline** and **Confidential** mode.

## Scheduled web tasks {#scheduled}

After a finished web task, choose **Repeat this task**, pick **daily** or **weekly**, a day and a time, and click **Schedule**. A scheduled task runs by itself while StarkLLM is running and online. It only looks: every question is answered with "no", so it never buys, books or sends anything. It uses your sign-ins only if you tick **May use your sign-ins of Lucy by StarkLLM**. A notification shows when an answer changed. If a run stops before a step that is yours, it does not count as finished: the last answer stays as it was.

Manage them in **Settings** > **Privacy and permissions**, under **Scheduled web tasks**: **Run now**, **Pause**, **Remove**, and **Last answer**.

## Work in a project folder {#project-folder}

First turn on **Show the terminal in the + menu** in **Settings** > **Privacy and permissions**. Then open the **+** menu in the chat, choose **Terminal** under **Modes** and choose a project folder (not a whole drive, your user folder or a system folder). StarkLLM can then read and change its files and run commands there. This also works in Offline mode, but not in Confidential mode.

- Each change of a file shows the change first: **Apply this change**, **Apply all changes in this task** or **Do not change**.
- Each command asks: **Run once** or **Do not run**. Only for `git status`, `git diff`, `git log`, `git show` and `git branch` is there also **Allow this command for the task**. Tests, scripts, commands that use the internet and chained commands (several commands in one line) ask every time. The question shows the command exactly as it runs: characters that cannot be seen are written as `⟨U+200B⟩`, and each part of a chained command is listed on a line of its own. A few commands that only look run without asking.
- StarkLLM may ask once more in a window of its own. If you do not see it, click StarkLLM in the taskbar.
- After the task, **Undo the file changes** puts the files back. Changes made by commands, such as installed packages, are not undone.

To stop using the folder, click the **x** (**Stop using this folder**) on the **Terminal** chip in the message box.
