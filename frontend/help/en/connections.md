---
title: Connections, local tools and other apps
summary: Connect StarkLLM to apps on this PC, add your own tool servers (MCP), and let other programs use StarkLLM with a key.
keywords: connections, apps, MCP, tool server, tools, local tools, mcpb, bundle, install, Obsidian, Zotero, Blender, other apps, API, VS Code, Cursor, key, integration
---

StarkLLM can work together with other programs on this PC. There are three pages for this under **Settings** > **Apps and connections**: **Connections**, **Local Tools** and **Other apps**. Connections and tool servers need the desktop app, and they are stopped while the privacy switch is on Offline or Confidential.

## Connect an app {#connections}

**Connections** lists ready-made connections to popular apps. StarkLLM installs what is needed by itself.

1. Open **Settings** > **Apps and connections** > **Connections**.
2. Find the app and click **Install**. Read **Before you start**: some apps need a step on their side first.
3. Fill in the form, for example choose a folder with **Choose folder…**, then click **Install and connect**.
4. After installing, every tool of the connection is switched off. Turn on only the tools you want.

When the AI wants to use a tool in the chat, it asks you first. Tools that only read may be allowed for one session. Tools that change, run, send or delete ask every time and show everything they would send. Passwords and keys are kept in Windows Credential Manager.

You can also install a packaged connection (a .mcpb file) with **Choose a .mcpb file…** or by dropping it on the page. StarkLLM shows what it contains first; install it only if you trust where it comes from.

**Show the call log** lists every tool call. **Stop all connections** ends every running connection at once and forgets the tools you allowed for this session.

## Local tools {#local-tools}

**Settings** > **Apps and connections** > **Local Tools** is for tool servers (MCP) that you add yourself.

- **Enable Local MCP Host** lets the AI request StarkLLM's own read-only tools, such as listing the files of a workspace or searching the knowledge base. Each call needs your confirmation.
- Under **Tool servers (MCP) on this PC**, click **Add a tool server**. Give it a **Name** and choose either **A program StarkLLM starts** or **A server that already runs on this PC (address)**. Click **Add and start**.

A tool server is a program of its own: it runs with your rights and may use the internet. Add only servers you trust. Each server can be stopped with **Stop**, started with **Start** and deleted with **Remove**. If a server's tools change, they are switched off until you click **I have reviewed the changes**.

## Let other apps use StarkLLM {#other-apps}

**Settings** > **Apps and connections** > **Other apps** lets programs on this PC, such as VS Code, Cursor, AI assistants that support MCP, or your own scripts, search your documents and ask questions about them. They cannot change or delete anything.

1. Turn on **Allow other apps**. Only the administrator can change this.
2. Under **Keys**, type a name such as "VS Code" and click **Create key**. Copy the key now: StarkLLM cannot show it again.
3. Under **Set up a program**, copy the ready-made setting for your program.

> **Note:** What a program reads leaves StarkLLM. A cloud assistant sends the passages it reads to its company. Connect only programs you trust.

To cut off a program, delete its key (**Delete key**) or turn **Allow other apps** off.
