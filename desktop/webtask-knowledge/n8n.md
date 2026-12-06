Notes of StarkLLM about n8n (workflow automation, editor versions 1.x and 2.x). The page is the user's own n8n on this PC.

What the editor shows:
- Workflow list ("Workflows"): the button "Create workflow" (older: "Add workflow") opens an empty canvas.
- Empty canvas: a big "Add first step" (a plus). A click opens the node search on the right ("Search nodes...").
- A node is a box on the canvas. A double click (or Enter on the selected node) opens its settings; "Back to canvas" closes them.
- Node names you may need: "Schedule Trigger" (when: every day at an hour), "RSS Read" (reads a news feed address), "HTTP Request" (calls an address, here the local AI), "Telegram" (action "Send a text message"), "Email Trigger (IMAP)", "Edit Fields (Set)", "Google Sheets", "Sticky Note".
- Credentials: inside a node, the field "Credential to connect with" and "Create new credential". The bot token, a password or an API key is typed by the USER only: call ask_user and let the user do it in the window. Never type or read such a value.
- Below the canvas: "Execute workflow" (older: "Test workflow") runs it once now. Top right: "Save", and the switch "Active" / "Inactive" (version 2: the button "Publish"). StarkLLM asks the user before each of these clicks; never try another way after a no.

The reliable way to build a workflow (do it this way, do not drag and drop):
1. Open an empty workflow ("Create workflow").
2. Call paste_workflow with a template: "daily-news-telegram" (every day 8:00, news feed, summary by the local AI, Telegram), "email-to-sheet" (new e-mail to a spreadsheet row), "news-telegram-error-branch" (the daily news with a retry, an error branch and a note for each step).
3. Look at the page: the nodes of the template are now on the canvas. If nothing appeared, click an empty place of the canvas once and call paste_workflow again (once).
4. Ask the user to choose the credential in each node that needs one (Telegram, e-mail, spreadsheet) and to enter the Telegram chat ID. Wait until the user says it is done.
5. Offer a test run: click "Execute workflow" (StarkLLM asks the user first). Read the result on the page: green ticks mean success, a red node shows the error text.
6. Only when the user wants it: activate ("Active" or "Publish").

To improve the daily news workflow: select everything on the canvas (click an empty place, then the user may press Ctrl+A and Delete) and paste "news-telegram-error-branch"; the user chooses the credentials again. Or explain the change and let the user decide.

To explain a workflow: name each node in the order of the arrows and say in one sentence what it does; then give one concrete improvement (for example an error branch, a retry, a limit on the number of items, a note on each step).

Limits: do not write Code nodes with commands for this PC unless the task asks for them. Do not open addresses other than the n8n page for this work.
