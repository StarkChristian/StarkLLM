---
title: Connections, local tools and other apps
summary: Connect StarkLLM to apps on this computer, add your own tool servers (MCP), and let other programs use StarkLLM with a key.
keywords: connections, apps, MCP, tool server, tools, local tools, mcpb, bundle, install, Obsidian, Zotero, Blender, other apps, API, VS Code, Cursor, key, integration, n8n
---

StarkLLM can work together with other programs on this computer. There are three pages for this under **Settings** > **Apps and tools**: **Connections**, **Local Tools** and **Other apps**. Connections and tool servers need the desktop app, and they are stopped while the privacy switch is on Offline or Confidential.

## Connect an app {#connections}

**Connections** lists ready-made connections to popular apps. StarkLLM installs what is needed by itself. Each entry shows the systems it works on, and the list includes, for example, Paperless-ngx, Nextcloud, Time, MarkItDown and Docling. A connection that reads files gets only the files in the folders you chose. A Nextcloud on the internet is allowed only with https.

1. Open **Settings** > **Apps and tools** > **Connections**.
2. Find the app and click **Install**. Read **Before you start**: some apps need a step on their side first.
3. Fill in the form, for example choose a folder with **Choose folder…**, then click **Install and connect**.
4. After installing, every tool of the connection is switched off. Turn on only the tools you want.

When the AI wants to use a tool in the chat, it asks you first. Tools that only read may be allowed for one session. Tools that change, run, send or delete ask every time and show everything they would send. Passwords and keys are kept in Windows Credential Manager.

If an answer in a chat has used your documents, a web page or a web search, StarkLLM asks more carefully in that chat: a tool that changes, runs, sends or deletes something also needs a tick in the box **I have checked the arguments and want this to run.**, and a tool that only reads asks again, even if you allowed it for this session. Since version 2.9.1 this also holds for an answer you have just received, not only for chats you open again later.

You can also install a packaged connection (a .mcpb file) with **Choose a .mcpb file…** or by dropping it on the page. StarkLLM shows what it contains first; install it only if you trust where it comes from.

**Show the call log** lists every tool call. **Stop all connections** ends every running connection at once and forgets the tools you allowed for this session.

## Local tools {#local-tools}

**Settings** > **Apps and tools** > **Local Tools** is for tool servers (MCP) that you add yourself.

- **The AI may ask for tools** lets the AI request StarkLLM's own read-only tools, such as listing the files of a workspace or searching the knowledge base. Each call needs your confirmation.
- Under **Tool servers (MCP) on this computer**, click **Add a tool server**. Give it a **Name** and choose either **A program StarkLLM starts** or **A server that already runs on this computer (address)**. Click **Add and start**.

A tool server is a program of its own: it runs with your rights and may use the internet. Add only servers you trust. Each server can be stopped with **Stop**, started with **Start** and deleted with **Remove**. If a server's tools change, they are switched off until you click **I have reviewed the changes**.

## Let other apps use StarkLLM {#other-apps}

**Settings** > **Apps and tools** > **Other apps** lets programs on this computer, such as VS Code, Cursor, AI assistants that support MCP, or your own scripts, search your documents and ask questions about them. They cannot change or delete anything.

1. Turn on **Allow other apps**. Only the administrator can change this.
2. Under **Keys**, type a name such as "VS Code" and click **Create key**. Copy the key now: StarkLLM cannot show it again.
3. Under **Set up a program**, copy the ready-made setting for your program.

> **Note:** What a program reads leaves StarkLLM. A cloud assistant sends the passages it reads to its company. Connect only programs you trust.

To cut off a program, delete its key (**Delete key**) or turn **Allow other apps** off.

## Your own n8n {#n8n}

**Settings** > **Apps and tools** > **Local Tools** > **Your own n8n** connects StarkLLM to your own n8n through n8n's MCP access. The assistant then works in n8n for you, without clicking in n8n's page.

1. In n8n, open **Settings › AI › Instance level MCP** and click **Enable**. Under **Connect a client**, choose the access token (API key), not OAuth, and copy it. n8n shows it only once.
2. In each workflow the assistant may see, turn on **Available in MCP** in the workflow settings. New workflows the assistant creates have it. If the assistant finds no workflows, none is available in MCP yet; nothing is broken.
3. In StarkLLM, enter the address of n8n (usually http://127.0.0.1:5678) and the token, and click **Connect**. You can also paste the whole JSON that n8n shows under **Connect a client** into the address field; StarkLLM takes the address and the token from it.

In the chat you can now ask the assistant to list, explain, create, change, run and test workflows. Listing, explaining, creating and changing run without a question. Running a workflow, test-running it, switching it on and deleting it always wait for your **Confirm and run** in the chat. The card shows the name of the workflow and says what will happen: a run uses your real services and can send, post, pay or change data; a test run uses test data for triggers, sign-ins and web requests, and its other steps run for real.

- **Backups:** before every change, deletion or restore, StarkLLM saves the workflow as a file in its data folder (the last 20 versions of each workflow). Under the result in the chat, **Restore the version before this change** puts it back. The page lists the backups of each workflow with their time; **Restore** puts one back after you confirm. A deleted workflow comes back as a new workflow, switched off; the old one stays in n8n's archive.
- **Checked:** after every change, StarkLLM reads the workflow back from n8n and reports only what it read back.
- **Connection:** opening this page checks that n8n answers; **Reconnect** checks again. When n8n was not running, the connection comes back by itself within a few minutes. When n8n refuses the saved token (this happens after n8n restarts), StarkLLM removes it: create a new token in n8n and paste it here.
- **Where:** only an address on this computer or in your home network, or a host you add under **Other hosts** (https only). The token is kept in Windows Credential Manager.

> **Note:** n8n is a separate program of its own makers. StarkLLM does not include or install it; you run your own n8n. Use a current version of n8n (2.50.19 or newer, 3.7.5 or newer, or 3.8.1 or newer) and keep it up to date: its makers publish fixes regularly.
