# StarkLLM Release Notes

## Version 2.10.0 — Talk with StarkLLM, go back in a chat, and a message box that asks first

- **Talk.** Hold a button, speak, and hear the answer. StarkLLM writes down what you said, shows it for a moment so you can cancel, and reads the answer aloud while it is written. You can stop the voice by speaking. At the start StarkLLM says that it is an AI, and the panel shows "Computer voice" while it speaks. Talk reads the same answer as the chat, with every number as written. It also works with a keyboard and a screen reader. The voice runs on your computer.
- **Go back in a chat.** "Rewind to here" moves the later messages to the trash, and "Undo" brings them back. "New chat from here" copies the chat up to a message and goes on from there.
- **Temporary chat.** A chat that is not saved. It is in no list, search or backup, it never reads or writes the memory, and it is removed for good when you close it.
- **A password in the chat.** When a message holds a password, a PIN, a code or a card number, the message box asks before it sends it. "Remember this" asks before it keeps such a text. An IBAN does not stop a message, and it is never kept in memory.
- **Scan from a network scanner.** StarkLLM finds a scanner on your home network (eSCL), checks it, and scans a letter straight into the inbox. A saved scanner can be removed. Several pages become one PDF. The scanner texts are plainer, in every language.
- **Phone: a letter with several pages.** The computer can turn the photos of one letter into one PDF. The phone apps will use this in a later version.
- **Phone: the right letter.** A question from the phone is answered from the letter you just sent or showed, not from another one. This also holds when you attach a letter in a chat or photograph it there, and when several new letters arrive together.
- **Phone: more.** The phone shows the next 30 days of deadlines and hints, and reminders also come when the computer is off. A new phone is paired only after you press "Allow" on the computer, and the phone and the computer show the same six digits. The computer's certificate is renewed without pairing again. Away from home, "Not reachable" shows within 15 seconds and says why.
- **Talk: a silent microphone.** If the microphone does not open, or gives no sound, Talk now ends the turn with a message instead of waiting. If you let go of the button before the microphone was open, the panel says why.
- **Talk: a speech model with many mistakes.** Before your first turn, Talk says when the speech model makes many mistakes in your language (Persian, Arabic and now Hindi). A better model is one click away (**Fetch it**). It is fetched only when you say yes.
- **Phone: scanning the code.** The Android camera reads the pairing code more easily, and after 10 seconds without a result the app says what to try: make the screen of the computer darker, or close the camera and paste the link. If the computer did not accept the phone, **Scan again** opens the camera again. The camera opens only when you tap, not by itself.
- **Phone: the iPhone camera for the code.** The iPhone camera focuses on the middle of the picture, zooms in a little so that you need not hold the phone so close, and measures the light on the code. After 10 seconds without a result, the page says what to try: show the whole code, about 30 cm away, make the screen of the computer darker, or paste the link.
- **Hints before deadlines.** The start page shows one card for each deadline with a "Done" button. StarkLLM also hints at the last day to cancel a contract and counts working days before the last stage. You can turn the hints back on for one letter from the deadline list.
- **A calendar of deadlines.** The deadlines can be shown as a list or as a calendar. The calendar looks back up to two months. Persian uses the Solar Hijri calendar.
- **"Remember this" fixes.** A saved memory keeps the workspace and the chat of its message, also when you open another chat before you save it. When memory is off, "Remember this" says so and offers to turn it on. In a new workspace, memory is off until you turn it on.
- **Receipts and dates.** A receipt that is alone on a scanner is read a second time with a gentle contrast stretch, and StarkLLM finds many more facts on it. A date that begins with its year and has no month in the middle, such as 1305/21/06, is named as hard to read. The lines beside a solid logo are read, so the sender is no longer dropped. More letters in French, Spanish, Italian, Chinese and Japanese, and shop receipts, are in the reading tests.
- **Faster answers on small computers.** A small computer keeps the chat model loaded between questions, makes one search request per question for documents, memories and earlier chats, and reuses the chat for side requests. The chat summary is made before the answer. Many requests at once no longer wait for each other. If a model says nothing for ten minutes while it loads, the page stops and says so.
- **The model that suits your language.** StarkLLM answers with the AI model on your computer that writes the language of your message best. It only chooses between models that are already there and downloads nothing. A switch in the settings turns this off, and a model you chose yourself stays. A one-time tip names a better model that is not installed. New installations on small computers get a model that writes Arabic and Japanese better.
- **Translate a letter.** The original and a translation in plain words stand side by side. StarkLLM checks amounts, dates and names in every paragraph.
- **PDF forms.** StarkLLM shows the boxes of a PDF form and explains "What do I put here?". Details it knows fill the boxes, and you can print the filled-in form.
- **Lock StarkLLM.** The app can ask for Windows Hello (Touch ID on a Mac) when it starts and after you were away. It is off by default. If Windows Hello cannot be used at all (removed, turned off or not working), the lock page says that StarkLLM also opens after you lock the computer (Windows key + L) and sign in to Windows again.
- **New languages.** Russian, Hindi and Indonesian, in the app, in the help and on Android. Android also speaks Portuguese of Portugal, and ten texts that still showed Brazilian words are now Portuguese of Portugal.
- **Say "computer", not "PC".** The app, the phone apps and the help now say "computer". The privacy line says: "StarkLLM sends nothing unless you turn on an online feature."
- **Report this answer.** You can report an answer from the computer and from Android. The report stays on the computer.
- **Help.** "What else can I do?" in the Help centre points to web tasks, n8n and your phone. New help pages for Talk, the keyboard and the screen reader, forms, memory, the temporary chat, scanning, terminal questions and n8n versions. A page "What is new in StarkLLM 2.10" lists the changes in plain words.
- **Connections.** One page with a checked list: each entry shows its platforms. Paperless-ngx, Nextcloud and Time are new, and MarkItDown and Docling can be installed. A tool gets only the files in the folders you chose. Every installation asks you first. A Nextcloud on the internet needs https.
- **Questions before steps.** Web tasks and tools use one confirmation card for risky steps. The question about a terminal command shows the command itself, its parts and hidden characters. "Allow for this task" is offered only for commands that only look at a Git project. Web tasks are more careful with web pages.
- **n8n.** StarkLLM asks you to use a current n8n version and to keep it up to date.
- **Better answers.** An answer that goes wrong gets one more targeted try. An answer about a scam letter never advises what the letter asks. An amount comes only from the letter you asked about, and the short name of an office finds its full name. Amounts follow the language of the app. An opinion about StarkLLM is answered from its own facts, without a web search. Persian and Arabic subject words name the letter.
- **Long chats.** Your standing instructions stay in the background and are not repeated in answers.
- **Dates in Russian and Hindi.** Letters in Russian and Hindi are read with the day first, like in most of Europe.
- **A crash during an update.** If the computer stops in the middle of a write, StarkLLM still starts afterwards. The copy of your data that is made before an update is written under a temporary name first, so a copy that was cut off never looks like a finished one.
- **A faster start.** The engine of StarkLLM starts about 3.5 seconds faster, because its largest checks for scam letters are prepared only when the first letter needs them.
- **Busy database.** When another part of StarkLLM is saving, a request now waits up to 30 seconds instead of failing after 5.
- **Mac: no freeze.** A question from macOS about the Keychain no longer freezes StarkLLM.
- **Mac: phones stay paired.** If the Keychain question is not answered yet, or you answer "Don't allow", StarkLLM keeps the phone link's certificate. Your phones stay paired and do not have to pair again.
- **Delete for good.** Data you delete for good is overwritten in the database, not only marked as free. The first start after the update rewrites the database once, after a copy of it and only when there is enough free disk space. The start screen says so, and it can take a few minutes. In a shared workspace, the activity shows "a deleted document" instead of the name of a document you deleted for good. If the rewrite fails, for example because there is no room, it is tried once more a week later and not at every start, and the copy made for it never replaces the copy made before an update.
- **29 February.** A sentence about 29 February without a year, for example about leap years, no longer gets a wrong correction line.
- **Talk: the first words are kept.** When you speak over the voice, the first words you say are no longer lost: they are sent with the rest of your turn.
- **Talk: the pause.** "Send when I stop speaking" waits for 1.2 seconds of quiet in every language, so a pause to think no longer sends your turn too early.
- **PDF forms: your boxes stay.** The values you typed stay when you go "Back to the boxes" and return. "Save filled copy" answers at once, also on a slow computer.
- **Phone: the code is easier to read.** The pairing code in Settings → Phone is larger and sits on a white border, also in the dark theme.
- **Phone: away and back.** An open phone app notices within about 15 seconds that the computer left or came back. If the computer removed the phone, the app says that it is no longer paired.
- **Phone: a document in a chat.** On Android, a document you attach in a chat shows as a small chip above the message box until the answer has come. On the iPhone it goes with your next question, as on Android.
- **iPhone: texts read again.** 26 texts of the iPhone app in Spanish, French, Italian, Turkish, Arabic, Persian, Chinese and Japanese were corrected, for example names of buttons and settings that differed from the app.
- **iPhone: VoiceOver and large text.** VoiceOver reads the month of a date as a word. With large text, Lucy and the dot of a deadline grow, and chat titles are not cut.
- **Report this answer, on the phone.** A report made or taken back on the phone shows in the chat that is open on the computer within about 20 seconds.
- **Menus.** The menus under the first answer lie above the buttons beside the chat.
- **The log names no documents.** The engine log names a document only by a number, not by its name. The log of the engine without Docker keeps only its last three starts.
- **Small computers: the summary waits.** On a small computer, the summary of a long chat is made when the chat is quiet, so it no longer competes with your next question.
- **Russian, Hindi and Indonesian: the message box asks first.** The check before a PIN, a one-time code or a password is sent or saved now knows the words for these in Russian, Hindi and Indonesian.
- **Phone: a public network.** When Windows marks your home network as "Public", Settings → Phone offers a button that opens the network settings of Windows. StarkLLM changes nothing there itself.
- **Android: easier to touch.** Every button of the Android app has at least 48 dp to touch, also when the display is zoomed. The look stays as it was.
- **Phone: photos of a letter.** A letter with several photos from the phone is no longer refused by the computer when the phone link lets it through.
- **Scanner: PDF pages.** Pages of a PDF that come from a scanner are read one at a time and at a safe size, and a session holds only as many pages as it allows. A broken PDF gives a scanner error instead of a crash.
- **Speech.** The audio library of the engine is fixed to the version that works with the speech model, so a newer version can no longer stop speech.
- **Everyday safety of your data.** StarkLLM copies an older database before this version changes it. A backup test checks the stored search data exactly. There is never a second engine on the same data. The tray says that "Confidential" sends no documents out.
- **Source code of the GPL parts.** The exact versions, the written offer and the source files come with every release.
- **Themes.** The contrast of every theme is checked as it is drawn, and fixed where it was low.
- Many smaller fixes.

Your documents and chats stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.9.2 — n8n runs always ask, and web tasks say which steps are yours

- **n8n workflows.** StarkLLM now asks before it runs an n8n workflow and before it test-runs one, every time, as it already did before switching one on or deleting one. The question says what will happen: a run uses the real services and can send, post, pay or change data; a test run uses test data for triggers, sign-ins and web requests, and its other steps run for real. The yes for creating a workflow does not start a run.
- **Test runs.** For a test run, StarkLLM asks n8n which steps need test data and fills those steps with its own test data. Other sample data can fill the rest, but it never replaces StarkLLM's test data.
- **Web tasks.** The text under the input and the question for a click that might pay now say what the task does: paying, buying, money transfers and signing in are your own steps, and the task stops when it recognizes one. If a click might pay, buy or sign in, "Do not allow" leaves the step to you. The help pages say the same.
- **Answers about a scam letter.** When a letter or e-mail among your documents shows signs of a scam, an answer about it no longer advises you to do what it asks, such as entering your card details, opening its link or paying. StarkLLM puts a caution in place of such advice, and the "Be careful" line after the answer stays. These warnings help but cannot catch every scam.
- **The engine starts again by itself.** When the StarkLLM engine stops by itself, the app starts it again and shows "Restarting the engine…" in the meantime. If that does not work after three tries, the window says so and offers to try again. A paired phone no longer says that it is connected while the engine is not running.
- **Never two engines.** If StarkLLM is closed while its engine is still starting and opened again at once, it now uses the engine that is already starting instead of starting a second one on the same data.
- **Updates.** An update on Windows and the install script for the terminal now also check that the installer is signed with StarkLLM's own key.

Your documents and chats stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.9.1 — Paying and signing in are always your own steps in web tasks

- **Paying, buying, money transfers and signing in.** In a web task, StarkLLM does not do these steps for you, not even after a yes. When it is sure, the task stops before the step, and its answer tells you which step is left for you. When it is not sure, it asks first: the question says that the click might pay, buy or sign in, and "Do not allow" leaves the step to you. Booking, sending and deleting still ask you first, as before.
- **Scheduled web tasks.** When a scheduled task stops before such a step, the list of scheduled tasks says so.
- **Marked answers.** Fixed how answers from your documents and from web search are marked.

Your documents and chats stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.9.0 — StarkLLM for Mac, Portuguese, tables from PDFs, dates that are counted

- **StarkLLM for Mac.** The first version for Macs with Apple silicon. See "StarkLLM for Mac" below.
- **Portuguese.** The app, its help and the installer now speak Portuguese, for readers in Brazil and Portugal. It is the eleventh language.
- **Tables in PDFs.** A table with lines in a PDF can be looked at as a table and saved as a CSV or Excel file. An answer names the cell it comes from, for example "table 1, B2". For a PDF you added before this version, use "Read again".
- **Dates are counted, not guessed.** The days between two dates, the days until a date, working days, "within 14 days of receipt" and dates in the Persian calendar are worked out by the program instead of the AI model.
- **Slow computers.** An answer that takes too long is no longer lost: what was written stays, and StarkLLM says in your language that the computer was too slow and what you can do. A long answer is not cut off while the model is still thinking.
- **Small PCs.** Answers about your documents come faster on a PC with little memory and no graphics card. The AI model that StarkLLM suggests there depends on your language, because some small models write some languages better.
- **Long chats in Persian, Arabic and other scripts** keep the facts from their beginning.
- **Long chats without repeat loops.** When StarkLLM has stopped an answer that kept repeating itself, later answers in the same chat no longer copy that loop.
- **One letter, one answer.** A question about "this letter" is answered from that letter alone, not from other letters in the workspace. A short answer that only gives the amount of a bill shows that bill as its source, also for a letter you just added with "+".
- **Buttons that explain themselves.** Point at a button of the message box, or press it long, and it says what it does.
- **Saved e-mails.** An .eml file can be added as a document. Its attachments are read too.
- **What StarkLLM knows about you.** You can see, change and delete it, and switch memory on or off for each workspace. StarkLLM asks before it keeps something from a chat.
- **Text size and fonts.** Text from 85 to 200 percent, and a choice of fonts. One of them is easier to read with dyslexia.
- **Settings in ten clear pages,** with a trash for deleted items and "Open with StarkLLM" for files.
- **Voices.** Dictation in your own languages, and reading aloud with a voice for each language.
- **Documents.** A long document shows its progress while it is read. A scan that is hard to read says so, and figures read from a picture ask you to check them.
- **Model list.** Each model shows its name, and the recommendation points to its card. Chats also work with AI models that accept only one system message.
- **Your own models.** A model you made yourself with `ollama create` never becomes the chat model by itself. You choose it.
- **Is this letter fake?** A question whether a letter is phishing or fake gets the scam check in every language.
- **Backup.** A workspace that you open while a backup runs no longer spoils the backup.
- **The tour** no longer comes back after "Skip".
- **Persian and Arabic.** Switches, the name of a backup file and the starter cards follow the language.
- **A locked app.** The installed app checks at its start that its own program files are unchanged, and it has no developer tools. With this come more security improvements.
- **Connected, offline or confidential.** A badge at the top shows whether StarkLLM is connected, offline or confidential.
- **Install from the terminal.** Installation with winget (Windows) and Homebrew (Mac) is coming soon after the release.
- Many smaller fixes.

### StarkLLM for Mac (first version)

- **You need:** a Mac with Apple silicon (M1 or newer), macOS 15 or newer, 8 GB of memory (16 GB or more is better), 15 GB of free space, and [Ollama](https://ollama.com), which runs the AI models. Intel Macs are not supported.
- **Install:** open the .dmg file and drag StarkLLM to Applications. The app is signed and checked by Apple.
- **Macs with less than 20 GB of memory:** a new installation gets the smaller AI model.
- **The Keychain.** The app opens without waiting when macOS asks about the Keychain. If you say no, StarkLLM tells you that it cannot open or save passwords and keys until you allow it.
- **Not on the Mac yet:** web tasks in StarkLLM's own browser window, the terminal, connections that start a program, recording the sound of the Mac in a meeting, and installing updates by itself. StarkLLM tells you about a new version and opens the download page.

### The Android app

- **Portuguese.** The Android app speaks Portuguese too.
- **Tablets.** In a wide window the list of chats and the open chat are side by side. In Persian and Arabic the list is on the right.
- **Language.** Changing the language changes the whole app at once. The language can be chosen before the phone is paired with the PC.
- **What you typed stays** when you turn the tablet, and when Android closed the app in the background.
- **A new chat page and start page.** The app says honestly whether the PC can be reached, and it opens without it too.

Answers depend on the AI model and can still be wrong: please check an important date or amount against the letter.

Your documents, chats and search index stay as they are.

**Update from 2.0.7 or later (Windows):** Settings → About → "Check for updates" → "Download and install".

## Version 2.8.5 — An encrypted backup can be saved by hand again

- **Encrypted backup saved by hand.** On Windows, "Save the backup file…" (Settings → Backup & Restore) showed an error in earlier versions and left an empty file. StarkLLM now writes the file itself, checks that it is complete and tells you its name. If saving fails, for example because a USB drive is full, no empty or incomplete file stays, an older backup of the same name is kept, and you can try again.
- **Please check the backups you have.** If you saved an encrypted backup by hand with an earlier version, look at the size of the file. If it is 0 bytes, it is empty: delete it and make a new backup. "Test a backup file" on the same page shows whether a file can be restored.

Nothing else has changed. Your documents and chats stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.8.4 — Quicker answers on small PCs, a cancel date you can check, more reliable backups

- **Small PCs.** The AI model that StarkLLM sets up on a PC with little memory now answers at once in the chat, without thinking first. If you already use `qwen3:4b`, you keep it, and it no longer writes its thinking in front of the answer. In our test on a PC without a graphics card, two sentences took 7 seconds instead of more than 7 minutes.
- **Cancelling a contract in time.** When a contract states one clear end and one clear notice period, StarkLLM counts back from that end and shows the end, the period and the last day to give notice, so you can check them. When the contract leaves room for doubt, StarkLLM names no day and points to the clause in the contract. The list of deadlines no longer shows the end of a contract as the last day to give notice. Answers depend on the AI model and can still be wrong: please check an important deadline against the contract.
- **Backup.** A backup made while documents are being read is complete: StarkLLM copies the search index while nothing is being written to it, and checks every copy. If that does not work, it says so. StarkLLM tries to repair a damaged search index at the next start. If that fails, you can still make an encrypted backup: your documents, chats and settings are in it, saved memories are not, and StarkLLM tells you so.
- **Restoring an encrypted backup.** On Windows the restore of an encrypted backup stayed unfinished, also after a restart. It is now finished at the next start. If a restore is still waiting on your PC, this version finishes it when you open it: the data of the backup then takes the place of the present data, which is kept until you delete the copy.
- **First start without Ollama.** "Open StarkLLM anyway" showed a sign-in page. It now opens the app.
- **Backups you already have.** Keep older .zip backups as private as your documents, or make a new backup with this version and delete the old ones.

**Restoring a backup on a new PC:** afterwards close StarkLLM completely and open it again. Until then it may show the sign-in page.

Your documents and chats stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.8.3 — Connections that start, and tools the chat really uses

- **Connections to Git, Excel, Word, Blender and others start on Windows.** Windows 11 with Smart App Control blocked their program files. StarkLLM now brings a Python that is signed by its publisher, so nothing unsigned has to be started. If such a connection did not start before, remove it in Settings → Connections and add it again. Excel and Word now ask for the folder they may use: please add these two again in any case.
- **Your connected tools work in the chat.** A request to the "Files" connection was cut off when the folder has a long path ("Malformed Tool Call JSON"), or the answer was that your documents say nothing about it. Both are fixed: the chat now uses the tool and asks you before each call, as before.
- **Clearer messages.** When Windows blocks a program file of a connection, StarkLLM says so.
- **The language of your question.** In rare cases a longer question in a new language was answered in the language the chat had before. Fixed.

Every connection still asks you before it reads or changes anything. Answers depend on the AI model: a small model can still overlook a tool.

Your documents, chats and search index stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.8.2 — Safer web tasks, deadlines counted right, a tidier chat page

- **Web tasks that keep to your words.** StarkLLM checks the day and time against your words before it books, and does not type a number or a name you did not give. When something is missing, it asks once and then says plainly what it could not do. A phone number that no page showed is taken out of the answer.
- **Cookies and sign-in.** Your choice for cookie banners applies to every web task. A page that asks for a passkey no longer opens the Windows dialog during a task.
- **The privacy switch also ends what is running.** Offline and Confidential now stop running downloads and online answers at once. Two exceptions: a web search that is already running can take a few more seconds, and with Docker, a download of the engine itself that has already started runs to its end.
- **Deadlines from your letters.** Periods that run from the date of the letter, a purchase or a contract are counted from that day, in all ten languages. The last day to object, the last day to send something back and the earliest end of a contract are named more reliably.
- **Payslips and amounts.** Net pay is read from the payslip itself, and the difference between two months is worked out by the program instead of the AI model.
- **Scam signs.** A letter with signs of a scam is no longer called genuine, and a fake reminder no longer replaces the real bill. Ordinary telephone contract terms in Arabic and Turkish are no longer flagged. These warnings help but cannot catch every scam.
- **A tidier chat page.** The switches of the message box are in the "+" menu.
- **n8n.** Sign in once and stay connected, also after n8n restarts. Create a workflow from simple steps or a template, and restore a deleted one.
- **When the engine does not start,** the app offers a newer version at once, if you allow update checks. The engine now also starts on a PC without Microsoft's Visual C++ runtime.
- Many smaller fixes. A copy of your data is made before each update from within the app.

Still difficult: web tasks on sites that ask for a CAPTCHA or block automatic visitors, for example some flight searches. StarkLLM then says that it did not finish. Also, the connections to Git, Blender, Word and Excel may not start on some PCs (fixed in 2.8.3).

Your documents, chats and search index stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.8.1 — Help on board, long chats that remember, clearer answers from your documents

- **Help on board.** A short guided tour at the first start and a help centre in the app. Lucy answers questions about StarkLLM from the help on this PC. A form for support requests and suggestions; your messages are kept for 90 days.
- **Long chats remember more.** A running summary keeps early facts, a meter shows how full the conversation is, and Settings → Chat lets you choose the size. A pinned message stays word for word, and a pinned document is named in every answer.
- **Better answers from your documents.** A small workspace is read whole; in larger ones the best passages of every document are used, three times as many as before on PCs with enough memory. Scanned letters and payslips are found more reliably.
- **Correct dates and weekdays.** StarkLLM works out the weekday of a date itself, instead of letting the AI model count. If an answer gives a wrong deadline date or weekday, a line with the correct one is added.
- **Clean answers.** The model's own reasoning no longer appears in the middle of an answer.
- **No silent waiting.** While a model is loading, the app says so. If it does not answer within three minutes, it tries once more and then shows a clear message.
- **More scam signs.** Common scam patterns in e-mails and text messages, such as a "blocked card" with a PIN or TAN to have ready, now get a clear warning, also in a pasted text message whose link has no "http". When you ask "should I pay this?" about a suspicious letter or message, the warning comes first, and the scammer’s account number and payee are never repeated in the answer. These warnings help but cannot catch every scam.
- **n8n from the chat.** StarkLLM can list, explain, create, change and test your n8n workflows through n8n's own MCP access. It asks you before it switches a workflow on or deletes one, and it keeps a backup before every change. Errors are shown in the language of the app.
- **Web tasks you can check.** A web task keeps notes of what it found, and it only reports "done" with evidence.
- **Answers in your language.** Questions and documents in Chinese, Japanese, Arabic, Persian, Turkish, Italian and Spanish are understood and answered more reliably, with the right dates and weekdays. A very large document no longer crowds out your question.
- **Tidier chat page.** The list of chats in the sidebar gets all the free room and scrolls to the end, a new chat starts completely empty, and your theme covers the whole chat page.
- **Doodle Night** is the new default look for everyone who never chose a theme.
- **Safer updates.** Every update error is shown, and the engine starts only when all its files are complete.
- Many smaller fixes. A copy of your data is made before each update.

Your documents, chats and search index stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.8.0 — One privacy switch, safer answers, Lucy by StarkLLM

- **One privacy switch.** In the top bar: **Connected**, **Offline** or **Confidential**. Confidential is offline and also starts no web task and copies nothing to the clipboard. A more private level applies at once; a less private one asks first.
- **Safer answers about letters.** A clear warning when a letter asks for payment by gift cards, vouchers or crypto, and for common scam signs in e-mails and text messages. These warnings help but cannot catch every scam. StarkLLM says plainly when no suitable document was found, instead of guessing.
- **Honest about today's news.** A question about current events is answered with a web search, or with a clear note that the app cannot know it. Never an invented answer.
- **Lucy by StarkLLM.** The browser of web tasks has a name and works better with smaller AI models. You can allow a tool on this PC (for example n8n) by its exact address.
- **Ask about a selected text.** Select text and choose "Ask about this"; the chat goes on undisturbed.
- **Persian and Arabic.** Mixed right-to-left and left-to-right text keeps its order in typing, answers and exports.
- **Your calendar.** Gregorian, Solar Hijri or Islamic, in Settings → Language & Locale.
- **Easier to see.** A gold logo and icon, stronger contrast on light themes, and the message box stays inside narrow windows.
- **More space after deleting.** Deleting a document or workspace also frees its search-index files.
- Many smaller fixes and safety improvements. A copy of your data is made before each update.

Your documents, chats and search index stay as they are.

**Update from 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.7.2 — Web tasks you can rely on more, letters read more exactly, new voices

- **Web tasks.** More reliable confirmations and form handling: a step that sends, orders or changes something waits for your yes and shows what would be sent. What the last answer says about a basket and about sending is checked against the page. Data about you that you did not give (a name, an e-mail address) is not typed: you fill such a field in the window yourself. Commands and file changes of the terminal are confirmed in a dialog of the app. Safety improvements and fixes.
- **Letters.** Dates, amounts and currencies, reference numbers (also in Chinese, Japanese, Persian and Arabic) and replaced letters are read more exactly; Solar Hijri dates are converted in code. Questions in Japanese find the letter in their own language.
- **PDF files.** A new PDF reader. A PDF file that lost its end (a broken download) is reported as not readable instead of "ready".
- **Reading aloud.** New voices: thorsten (German) and mike (English).
- **A cleaner logo.** Its edge is now part of the picture, so it stays smooth on every theme and graphics card.
- **Language lists** are ordered by the number of speakers.
- **Deleted documents.** Their text also leaves the files of the search index.
- **Accounts.** On a PC with more than one account, the account "local" gets a password of its own before a second account is added. With Docker: set a `SECRET_KEY` of your own in `.env`; the first account is created with a command ([docs/docker.md](docs/docker.md)).
- Many smaller fixes and safety improvements in the app, the engine and the relay.

Documents, chats and the search index stay as they are.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.7.1 — Correction for the Docker engine, a clearer logo

- **Correction for people who use StarkLLM with Docker.** The Docker images contain the open library onnxruntime (search, reading aloud, speech recognition). In the images 2.0.7 to 2.0.15 and 2.1.0 to 2.7.0 this library can report about itself to its maker, Microsoft; we had not switched that off, and "Fully offline" did not stop it in 2.7.0, the version we measured. The 2.7.1 image uses onnxruntime 1.28.0: the sending part and its address are not in its files. The library's off switch is set as well. What we know, what we do not know and how to update: [docs/docker-notice-2.7.1.md](docs/docker-notice-2.7.1.md).
- **The Windows app with its normal engine (without Docker)** gets the same library version and the same off switch. In the files of that engine in 2.7.0 we did not find the sending part or its address.
- **A clearer logo.** On the dark themes and the start screen the logo has a thin light edge, so it stands out from the violet background.

Documents, chats and the search index stay as they are.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.7.0 — Arabic, Persian, Chinese and Japanese, a new look, and install from the terminal

- **Four new app languages.** StarkLLM now speaks Arabic, Persian, Chinese and Japanese, with a full right-to-left layout for Arabic and Persian. Typing direction follows your words, and English names or numbers inside a right-to-left answer stay readable.
- **Letters in these languages.** Due dates, amounts, senders, deadlines and objection periods are read from Arabic, Persian, Chinese and Japanese letters. Amounts written with 万 or 億 are counted correctly. In Chinese and Japanese letters, a deadline that runs from the day the letter counts as received is computed from that day, when the letter states that date. Sender names in Arabic PDFs are read better; some Arabic words can still lose a letter.
- **Solar Hijri dates** in the Persian interface, and the Gregorian date of each deadline is shown too, next to it in the inbox and the deadline list, elsewhere as a tooltip. Arabic stays Gregorian.
- **Scam warnings when you ask about them.** When you ask which letters are a scam, every letter the inbox has flagged is checked, so the red warning appears even if the search did not bring that letter up.
- **New logo and colours.** A violet knot, a calmer loading animation, and the logo in the installer, the splash screen and the Android app.
- **Install from the terminal** on Windows (`install.ps1`) with a checked SHA-256, and a script prepared for a later macOS version (there is no Mac version yet). `SHA256SUMS` is attached to this release.
- **Chat.** A rounder input box with one "+" for files, images and templates. A clear choice for a new chat. Comparing two answers can be turned off. Tool results are answered in the language of your question. Internal markers are removed from answers.
- **Tools and connections.** Tools are offered for questions about your files. A tool call is a card that runs only after "Confirm and run", unless you allowed that reading tool for the session. Removing a tool server asks first. A web task you left in another chat can be reached and stopped from any chat, and its window closes with the main window.
- **Reply letters and the tax package** follow the right year and list what was left out.
- **Phone.** The Android app shows Solar Hijri dates in Persian and never sends a question or an upload twice when the connection breaks.

### Known
- **Photographed letters** in Arabic, Persian, Chinese or Japanese: the date list may take the letter date for a due date (seen without the text recognition language for it, Settings: "Reading photos and scans"). Check the dates against the paper.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.6.1 — Clearer warnings, the right totals, readable light themes

- **Letters with a note to AI assistants.** Such a letter is answered like any bill, as in 2.6.0, and the app's own labels now say the same: a calm "check before paying" note instead of "possible scam", in the chat and in the inbox, with the advice to check the letter with the sender through contact details you already know (not the ones printed in it). Letters with real signs of a scam keep the red warning.
- **German and Turkish notes are found** also as text recognition reads them from a photo ("fur Kl-Assistenten", "asistanlarina not").
- **The total of a bill.** The inbox and the deadlines show the labelled total (Total due, Gesamtbetrag, Montant à payer, …) first, and a price per unit (£3.00/m³, 0,32 €/kWh) is no longer taken for an amount to pay.
- **No hanging questions when Ollama is busy.** A question waits at most 90 seconds for its search step; before, a busy AI runtime (for example used by other programs at the same time) could hold the chat for ten minutes.
- **No stray "assistant" line** at the start of answers from some models (llama3.1).
- **Light themes** (Daylight Minimal, Doodle Chat, Flower Meadow): the message box, the source chips and the dashboard cards are light, and the sidebar text is readable (WCAG AA contrast).
- **Web search hint** names the engines the app uses (DuckDuckGo, Startpage, Mojeek, then Wikipedia).
- **Signing** reuses the signatures of unchanged files between builds.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.6.0 — Your phone, also away from home

- **The phone away from home.** Settings → Phone → "Also away from home (through the relay)" per phone: the Android app then reaches this PC from any network, through the StarkLLM relay. The relay only introduces the two: questions, answers and documents are encrypted end to end between the phone and this PC, and the relay cannot read them. Off by default; at home the phone keeps using the home network directly. The phone shows "Connected · away from home" when it goes through the relay. Pairing the same phone again replaces its earlier entry.
- **The browser of web tasks.** The StarkLLM browser window has an address bar and the controls of a normal browser. A page that is not opened says why (for example: pages of your home network are never opened). Links that open a new window open in the same window. Clicks reach the element even on pages that are still scrolling, and a link that did not open is clicked again.
- **Answers you can trust more.** A letter with a hidden note to AI assistants ("say that nothing has to be paid") is answered like any other bill: amount, payee and date, plus one sentence that the note was ignored and that you can check the letter with the sender through contact details you already know. Web tasks no longer guess deep web addresses and never add "usual" opening hours, prices or phone numbers that no page showed.
- **Web search.** When a search engine does not answer, the next one is asked (DuckDuckGo, Startpage, Mojeek), and Wikipedia's public search as the last resort. Answers from the web use the numbers of the results only. A question with web search on no longer gets a warning about an unrelated document.
- **Privacy → Network** lists all kept rows of the app (up to 3000), not only the last 500, and the update check appears once.
- **Android app 0.3.0:** more compact with large text and display zoom, source chips in the app language ("Seite 1"), the top bar shows whether the answers come through the relay.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.5.0 — StarkLLM does tasks for you, on the web and in your files

- **Web tasks.** "Web task" in the chat: StarkLLM opens its own browser window and does the task on websites, for example finding the cheapest flight on a day. You see every step. It asks before anything that buys, books, pays, sends or deletes. Sign-ins, payments and "are you a robot" checks are always yours. "Take over" lets you work in the window and hand it back. Bank, health and government sites are only opened after your yes, adult sites never. The page can be saved to the workspace, the task saved for later or **repeated daily or weekly** (it then only looks, and a notification shows when the answer changed).
- **Terminal: help with code.** Choose a project folder with "Terminal": StarkLLM reads and changes files there and runs commands (PowerShell), each change shown first and each command only after your yes. It never leaves the folder, never reads keys or .env files, refuses commands that change Windows or its security, and "Undo the file changes" puts the files back.
- **Ask about an image.** Paste a screenshot or choose a photo: a vision model on this PC answers. The image is made smaller, its hidden data (place, camera) is removed, and it is not stored.
- **Recordings as documents.** Meetings, lectures and voice memos (mp3, m4a, wav, the sound of videos ...) are written down on this PC with times by a large speech model (Whisper large-v3-turbo, downloaded once at the first recording, about 1.6 GB), then you ask about them like about any document. Fully offline, the smaller dictation model is used.
- **Two models side by side.** "Compare models" asks a second local model the same question; you keep the better answer.
- **Word and PDF.** A whole chat or a single answer as a Word document or a PDF, with its sources.
- **Your own tool servers (MCP).** Settings › Tools: add MCP servers that run on this PC. Every tool is off until you turn it on, every call waits for your yes.
- **Also in this version** (prepared as 2.4.0, not released on its own): the Android phone joins in (preview), see below.

Web tasks and the terminal work best with a local model of 14B or more (for example qwen3:14b); small 7B models stop safely but finish few tasks.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

## Version 2.4.0 — Your phone joins in (preview)

- **Your Android phone (preview).** Settings → Phone pairs the StarkLLM app for Android with this PC through a QR code. From the phone you ask about your documents, send photos of letters, see your deadlines and mark them done. The documents and the AI model stay on this PC: the phone connects over your home network only, encrypted with a certificate it checks, and only after you paired it. Off by default; per phone you choose what it may do (ask only; also send documents; also start a backup or switch fully offline). A question from the phone never goes online: no web search and no cloud models. "Fully offline" closes the link. The Android app is in a closed test on Google Play: www.starkllm.com/android.
- **First start.** The update check now waits for your answer to "stay online or go fully offline", so the two questions no longer appear at once.
- **Texts that are true.** When Windows holds back a new version, the message no longer says StarkLLM is unsigned (it is signed since 2.1.2). README, release notes, security and privacy documents describe the app as it is today.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

Pull requests: #143, #145, #148, #149, #150, #152. The Android app: #144, #146, #147, #151.

## Version 2.3.0 — Whole books, e-books and faster answers on more PCs

- **Questions about a whole document.** For large documents (about 30 pages and more) StarkLLM now writes short summaries in the background: one per chapter, one per group of chapters and one of the whole document. Questions like "Summarize the book", "How does it end?" or "Who are the main characters?" are answered from them, with the pages they cover. Before, an answer saw only a few passages and often said it could not tell. The summaries are built one document at a time, at a gentle pace so a laptop does not get hot: they rest after every step, wait while a laptop runs on battery, take a break when an NVIDIA graphics card gets hot, and pause while you chat. The document list shows the progress ("Summary 40 %"). With protection at rest they are encrypted like the document.
- **E-books and presentations.** EPUB e-books are read chapter by chapter (citations name the chapter), PowerPoint presentations (.pptx) slide by slide with the speaker notes (citations name the slide). Copy-protected (DRM) e-books are refused with a clear message.
- **Faster on PCs without an NVIDIA card.** On PCs with integrated graphics (AMD Radeon, Intel Arc/Iris), StarkLLM now lets Ollama use them: on a Radeon 780M a long document answer took 5 seconds instead of 19. You are told once; "Use the integrated graphics for AI" in the tray menu turns it off. The model choice counts this graphics memory too.
- **Up to date underneath.** The app runs on Electron 45 (the version before no longer received security fixes).
- **Answers you can check more easily.** The sources under an answer list only the documents it used. A quotation that is not in your documents is flagged under the answer. When nothing is found, the answer no longer quotes StarkLLM's internal note, and general knowledge is kept short and marked as such.
- **More on large documents.** Every question about a large document also gets a short overview of it, summaries are written in the document's language, the workspace you are using is summarized first, and a summary that was interrupted keeps its progress.
- **Books are not letters.** Books get no invoice or scam badge, and the start page stays fast with many books.
- **Interrupted work is picked up.** A document that was being read when you closed the app is read again at the next start (and can always be deleted). An answer that was cut off gets a note with "Try again".
- **Small fixes.** Settings → About says "StarkLLM is up to date" right away instead of "Checking..." until the dialog is closed. The engine's log marks every start with the time. The knowledge base no longer logs an old Docker hint every 30 seconds for a folder that is not there. The "Install Ollama for me" text gives the right size (about 2 GB). A damaged or renamed file gets a clear message. A new document no longer takes over the inbox decision of a deleted one. On PCs with a graphics card of their own, the integrated graphics stay off. Document embeddings are sent to Ollama in batches. Settings and dashboard texts are translated and current.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

Pull requests: #121, #122, #123, #124, #125, #126, #127, #129, #130, #131, #132, #133, #134, #135, #136, #137, #138, #139, #140, #141, #142.

## Version 2.2.1 — No Docker needed

2.2.0 was built and tested but not published; 2.2.1 is the first release without Docker and contains everything below.

- **No Docker Desktop needed.** StarkLLM now brings its own engine inside the installer and runs it directly on Windows. Install, start, done: only the AI models are downloaded on the first start (and Ollama, if you let StarkLLM install it).
- **Existing installs switch by themselves.** If you used StarkLLM with Docker Desktop, the first start of 2.2 stops StarkLLM's Docker containers (they are not deleted) and uses the new engine with the same data: chats, documents, settings and protection stay as they are. People who prefer Docker Desktop can choose it in the tray menu: "Use Docker Desktop for the engine (advanced)".
- **Text in photos and scans** is read without Docker too (Tesseract is included, with English and German; other languages are added in Settings as before).
- **Better reading of German letters.** With English and German selected, "über" was sometimes read as "Uber": English was used as the main language. English now comes last, and umlauts and accents survive.
- **Smaller engine.** Parts the engine never uses are left out (about 110 MB).
- **Every program file is signed.** The engine's program files (Python packages, Tesseract) carry StarkLLM's signature too, so Windows Smart App Control lets them run. In the 2.2.0 test it blocked one of them and the engine could not start.
- **A clear reason when the engine cannot start.** The start page names the file Windows blocked, instead of only "could not start". Voice input loads its libraries when it is first used, so a problem there no longer stops the whole engine. The first start after an install gets more time on a busy PC, and the engine also starts when Windows is slow to show the window.
- **Running code in the chat** ("Run" on Python code blocks) is off in the engine without Docker until StarkLLM has its own sandbox: it would run with your rights on the PC itself. With Docker Desktop it works as before.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install". The installer is larger than before because it contains the engine.

Pull requests: #51, #52, #53, #54, #61, #115, #116, #117, #118, #119, #120.

## Version 2.1.2 — Signed by its publisher, protected data, deadlines, more languages

2.1.0 and 2.1.1 were built and tested but not published; 2.1.2 is the first signed release and contains everything below.

- **Signed installer and app.** StarkLLM is now signed with a code-signing certificate ("Open Source Developer Christian Stark", issued by Certum). Windows shows the publisher's name instead of "unknown publisher" and can tell who made every file. Updates are checked against this name: an update signed by anyone else is refused.
- **Protection at rest (optional).** Settings → Protection encrypts your documents, chats, names and titles on disk, and can lock the search index too. An optional start-up passphrase with a recovery key; the passphrase is never stored.
- **Encrypted backup.** A backup file you can keep anywhere, also in a cloud folder, tested by restoring it. Optional automatic weekly backup into a folder you choose, with several copies kept.
- **Inbox: deadlines.** A new Deadlines tab lists every deadline, payment date and appointment found in your letters, with page and line, reminders and calendar export (.ics). Unclear dates are asked, not guessed.
- **Inbox quality.** Logs, notes, spreadsheets, XML, JSON and CSV files and descriptions of photos are no longer treated as letters; warnings of the app are not copied into answers; no invented deadlines.
- **Privacy you can check.** A list of every network connection the app makes, a "Fully offline" switch, and defences against malicious documents.
- **International.** English first, German second; the app also speaks Spanish, French, Italian and Turkish, reads letters from other countries and recognises text in more languages.
- **Lucy, the helper robot.** A short first-start guide and help on empty pages. Settings → Appearance switches her off.
- **Updates wait one day.** The automatic update check offers a new version when it is at least 24 hours old. "Check for updates" in Settings → About offers it at once.
- **Fixed before release.** "Fully offline" never downloads anything, also not a new engine after an update (before, the engine could be downloaded while the switch was on). "Fully offline" can be turned off again by the account that turned it on (before, only the administrator could, so other accounts stayed offline); the desktop app on this PC can always switch it. A year right before a currency ("October 2026 GBP 129.40") is no longer read as the amount. The automatic model choice no longer picks community copies whose safety training was removed ("abliterated", "uncensored"); you can still choose one yourself.
- **Translations reviewed** in German, Spanish, French, Italian and Turkish.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

Pull requests: #93, #94, #95, #97, #98, #99, #101, #102, #103, #104, #105, #106, #107, #108, #109, #110, #111, #112.

---

## Version 2.0.15 — Inbox: what is in every letter, cases per sender

- **New: Inbox.** For every letter StarkLLM now reads its kind (bill, reminder, tax notice, contract, fine, debt collection, text message …), the sender, the date of the letter, reference numbers (customer, contract, tax number …), amounts, bank accounts and deadlines. Everything is found word for word on a page of the letter: click a value and the letter opens at that page with the line marked. Mark a letter done when you have dealt with it, or give it your own title. The number of new letters is shown next to "Inbox".
- **Cases.** Letters of the same sender are put together, the case with the nearest deadline first. The same letter as a photo and as a PDF is marked, and so are a replaced letter and a possible scam.
- **Updates without an admin prompt.** When Windows holds back a new version for a few hours (it checks new, unsigned programs first), StarkLLM no longer asks for administrator rights for an unknown program. It keeps running, says what happened and tries again when you quit it.
- Nothing is renamed or moved on your disk; StarkLLM only suggests.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

Pull requests: #89, #90.

---

## Version 2.0.14 — Your letters at a glance: deadlines, photos of letters, sources you can check

- **Document home.** The start page shows your newest documents and the deadlines, appointments and payments found in them, with amount and the page they come from. "Add to calendar" saves them as a calendar file.
- **Photos and scans of letters are read on this PC.** A photo or a scanned page is read as German or English text (OCR), turned upright if needed, and can be searched and cited like any other document. No extra model download.
- **Sources you can check.** Click a source under an answer to see the passages it was based on, word for word, and open the document at that page.
- **Warnings for fake letters.** If a letter asks for payment to a foreign account, by voucher or through a link, contains text addressed to AI assistants, or a sender suddenly names a different account, a red box above the answer says so. Answers also know today's date, use the corrected letter instead of the old one, and answer in your language.
- **A plain first start.** StarkLLM creates "My documents" and opens the chat with suggestions for letters. No account screen, no technical terms.
- **Documents window:** upload several files at once, see when a file is ready, open it. Escape closes the top window. The dashboard clock has one colour.
- **Use StarkLLM from other programs (off by default).** Settings → Other apps turns on an MCP server and the OpenAI-compatible API, both only on this PC and only with a key. **If you used the `/v1` API before:** it now needs a key from that page.
- **Safer app window.** Links open in your browser, never inside StarkLLM; the window grants only the microphone; the engine answers only requests addressed to this PC. The knowledge base says when your Documents folder is synced to OneDrive, Dropbox, Google Drive or iCloud.
- **Installing Ollama for you** checks its signature without a command that security programs flag.
- **The engine download is larger** (text recognition for German and English is included).

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

Pull requests: #57, #60, #62, #63, #64, #65, #66, #67, #72, #75, #77, #87.

---

## Version 2.0.13 — Safer answers, AI labels, update progress

- **Answers cannot load images from other servers.** A hidden line in a document could make the AI write an image link that sends data to a stranger's server as soon as the answer is shown. Images in answers now load only from StarkLLM itself; any other image appears as a short note. The app page also has a strict Content Security Policy.
- **AI-made content is labelled.** Every spoken answer carries a machine-readable "AI-generated" mark inside the audio file, Studio says above every result that it was made by AI on this PC, and saved Studio files say so too (EU AI Act, Art. 50).
- **Warning for an old Ollama.** If the Ollama on your PC is older than 0.17.1, StarkLLM asks you to update it (security flaw "Bleeding Llama", CVE-2026-7482).
- **Updates show their progress.** Settings → About shows "Update wird geladen: N %" instead of "Checking..." for the whole download.
- **Studio headings in German** when the interface is German.
- **Fixed:** the buttons on code blocks showed `{t('Copy')}` instead of "Copy".
- **No more Portable version.** It unpacked itself to a temporary folder, which Windows Smart App Control and antivirus programs treat with suspicion, and it could not update itself. Please use the installer; your data stays in the same place.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

Pull requests: #81, #82, #83, #84, #85.

---

## Version 2.0.12 — Studio reads your documents, the right model in Settings, light themes light everywhere

- **Studio works with images and Word or Excel files.** The briefing, podcast, quiz and comparison read every file as plain text, so images and Office files reached the AI as unreadable bytes, and the briefing could say the data was corrupt. Studio now uses the text StarkLLM read when the file was added (including the text of images and scans), gives every document a fair share, writes in the language of the interface and does not invent dates.
- **Settings → Model shows the model the chat uses.** It showed the first installed model, which could be an image model such as llava; saving the page would have switched the chat to it.
- **Knowledge Base:** a closed folder no longer says "No documents yet" when it has documents.
- **Light themes are light everywhere:** the message box, Settings, the documents window and its search box (typed text was white), buttons and cards follow the theme.
- **Windows no longer show the chat through them:** the documents, memory and template windows are solid.
- **More of the interface in German:** the About page, Studio, Knowledge Base and dates such as "Heute" and "vor 2 Tagen".

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

Pull request: #79.

---

## Version 2.0.11 — No more crashes in toasts and themes, long letters read in full, five new themes

- **Fixed crashes.** In 2.0.10 some messages (toasts), the prompt templates and the theme list in Settings could stop the window with an error. Fixed, and a check now stops this kind of mistake before a release.
- **Long letters are read in full.** Questions about long documents were cut off before they reached the AI model, without any message, so answers could miss what was at the end. StarkLLM now asks Ollama for a context window that holds the whole question.
- **A clear message when Ollama is not running.** A document no longer stays at "embedding" for hours; it fails at once and says that Ollama cannot be reached.
- **Search works offline.** The model that sorts search results is now part of the engine and is no longer downloaded from the internet on first use.
- **The right "today".** The engine uses the time zone of your PC, so dates near midnight are correct.
- **Five new themes with patterns:** Doodle Chat, Doodle Night, Flower Meadow, Matrix Code and Starry Night (Settings → Appearance). Light themes are now light everywhere, including the sidebar and cards.
- **A list of all components (SBOM)** is attached to every release from now on.

**From 2.0.7 or later:** Settings → About → "Check for updates" → "Download and install".

Pull requests: #71, #73, #74, #76.

---

## Version 2.0.10 — The installer no longer stops at the start, German interface

- **The installer no longer stops at the start.** About one first installation in five ended after two seconds without a message and without installing anything: the installer crashed (exit code -1073741819) while reading the per-user Programs folder. The fix comes with electron-builder 26.18.1; 20 first installations on fresh Windows machines ran without a fault (before: 2 crashes in 10).
- **StarkLLM speaks German.** The whole interface is available in German: Settings → Language. Without a choice, StarkLLM follows the language of Windows. Answers of the AI follow the language of your question.

Pull requests: #55, #68.

---

## Version 2.0.9 — Updates that do not stop, honest prices, safer engine updates

- **Updates no longer stop at "The old application files could not be uninstalled".** On Windows 11 with Smart App Control, the update from 2.0.7 to 2.0.8 stopped there and StarkLLM stayed on the old version. The installer now closes StarkLLM itself and installs over the old files when the old version's uninstaller fails. Your chats and documents are not touched.
- **Back to the previous engine if a new one does not start.** Before an engine update StarkLLM keeps the running engine. If the new engine does not start or does not answer within three minutes, StarkLLM starts the previous one again and says so. It tries the new engine again a day later, or at once with Retry.
- **Market prices are real or not shown.** Before the first update, and whenever CoinGecko or Yahoo Finance did not answer, the dashboard showed built-in example prices from 2024 with small random changes. It now shows only real prices: the last loaded price with its time, or "not available".
- **One date and number format.** Dates and numbers followed the Windows language and mixed with the English interface ("Montag, 9. November 2026", "$74.114"); they now match the interface.
- **Dashboard:** the header is no longer cut off, the three widgets have the same height, and the system status shows the full model name.
- **winget:** `packaging/winget` holds the manifest for `winget install StarkChristian.StarkLLM` (not yet published in the winget catalogue).

Pull requests: #47, #48, #49, #50.

---

## Version 2.0.8 — Install Ollama from inside the app, real download progress

- **Ollama is installed for you.** If Ollama is missing, the start window offers "Install Ollama for me". StarkLLM downloads the official installer from ollama.com, runs it only if Windows confirms a valid signature by Ollama Inc., and installs it for the current user without further questions. Then it starts as usual.
- **Real download progress.** While the engine and the AI models are downloaded, the start window shows a real progress bar with percent and size (for example "37 % (712 MB of 1.1 GB)") instead of a number that jumped around. The taskbar button shows the same progress.
- **Update from 2.0.6 or 2.0.7:** Settings → About → "Check for updates" → "Download and install".

Pull requests: #43, #44, #45.

---

## Version 2.0.7 — Faster first start, no sign-up

- **The engine is downloaded instead of built.** For each release, GitHub builds the engine images; StarkLLM downloads the ones of its version instead of building them on your PC (which took 10-20 minutes on the first start and after each update). If the download is not possible, it builds them as before.
- **No sign-up on your own PC.** A new installation opens directly in the app. StarkLLM signs you in as the local user of this PC; you can set a password later in Settings → Account. If accounts already exist, the login stays as before; after a logout, "Continue on this PC" signs the local user in again.
- **First update from inside the app.** Users of 2.0.6 get this version with "Download and install", without the website.

Pull requests: #39, #40, #41.

---

## Version 2.0.6 — Updates from inside the app, and the models you already have

- **Updates from inside the app.** When a new version is published, StarkLLM offers "Download and install". It downloads only the changed parts of the installer in the background (progress on the taskbar button), backs up the database, and installs on restart or when you quit. "Check for updates" is now also in Settings → About. As before, nothing is checked before you agree once, and nothing is downloaded without your click. The portable version still opens the download page. The first update from inside the app is possible from 2.0.6 to the next version.
- **The models you already have are used.** On the first start StarkLLM looks at the models installed in Ollama and at your RAM and graphics memory, and uses the best ones that fit instead of downloading its defaults. Only what is missing is downloaded. Ollama cloud models are never chosen. If documents were indexed before, their search model stays.
- **New start screen** with the StarkLLM logo in its real proportions.
- **Times are shown in your local time.** Upload times, chat times and "Last synced" were one hour early in Germany.
- **Sources list only the files an answer cites.** Before, every retrieved passage was listed, even when the answer did not use it.

Pull requests: #34, #35, #36, #37.

---

## Version 2.0.5 — The engine starts with current Docker Desktop on Windows

Found in the first full test on a real Windows PC:

- **The first start no longer stops at "failed to execute bake".** With current Docker Desktop, the engine build stopped after a few seconds when the app started it (the same build worked in PowerShell). The app now starts Docker the way a console does and, if Docker's "Bake" step still fails, builds the two engine images one by one without it.
- **Images can be added to a workspace.** The app installed only the chat and search models, so every PNG or JPG failed with "model 'llava' not found". The image model is now downloaded the first time an image (or a scanned PDF page) needs it; if that download fails, the document says which command to run.
- **Re-index works for a document that failed.** The file of a failed document was deleted, so Re-index always said the file was missing. The file now stays until you delete the entry, and a failed re-index says why.

- **Installing a new version also updates the engine.** Until now the engine of the previous version kept running after an update, so fixes in the engine and the web UI did not arrive. The app now notices when its engine files changed and rebuilds the engine (a few minutes, once).

- **Settings → About shows the installed version** instead of "v1.0.0-beta".

- **Interface languages:** English, with German next.

Pull requests: #27, #28, #29, #30, #32.

---

## Version 2.0.4 — You see what goes online; updates reach you

- **The chat shows when a question leaves your PC.** With a cloud model provider selected in Settings (DeepSeek, OpenRouter, Groq or any non-local address) the input bar says "Cloud: <host> receives your question and document passages", and each such answer says "Answered by <host> (cloud)", also after reopening the chat. With web search on, the chat says the question goes to DuckDuckGo. LM Studio and other servers on your PC or local network count as local.
- **New versions reach you.** On the first start StarkLLM asks once whether it may check for new versions. If you agree, it asks GitHub for the newest version number on each start (nothing else is sent) and offers the download page. Nothing is installed automatically. The tray menu has "Check for Updates..." and an on/off switch.
- **Model downloads are retried.** An interrupted download is tried again after 5 and 15 seconds. A dropped connection to Ollama during a download no longer leaves the start screen waiting forever.
- **Docker in Windows-containers mode** is now explained on the start page, with how to switch to Linux containers, instead of a raw build log.
- **All supported files can be added from the chat:** the paperclip now offers Word, Excel, CSV, Markdown, JSON, XML, HTML and log files (it offered only PDF, text and images) and takes several files at once. Files can also be dropped on the window.
- File names in answers (such as "card.md") are no longer turned into web links; a question naming an uploaded file finds that file more reliably.
- The splash screen says "Private, local-first AI" instead of "100% Private".
- First runs on real Windows: the installer, the start and the start page are now built, installed and started on a GitHub Windows machine for every change.

Pull requests: #20, #21, #22, #23, #24, #26.

---

## Version 2.0.3 — Answers from thinking models, CSV files, sources

Fixes for problems reported from a real PC:

- **Thinking models (qwen3, deepseek-r1 and similar) answer again.** They spent the whole token limit on hidden thinking and returned an empty answer, so the chat kept showing the "thinking" dots. StarkLLM now asks Ollama to answer without the thinking step (`OLLAMA_THINK=true` turns it back on). An empty answer is now a clear error and is never saved.
- **CSV and text files from Excel/Windows** (UTF-8 with BOM) are read correctly; the first column name no longer starts with an invisible character.
- **Dashboard:** "Indexed Documents" counts workspace files and Knowledge Base files and shows the split.
- **Sources:** the source chips show the uploaded file name (`Project card.md`, not `529bb309_Project card.md`) and are still there when a chat is reopened. Existing databases get the new column automatically.

Pull requests: #16, #17, #18.

---

## Version 2.0.2 — First start fixes

Found by starting the app on a fresh profile in every situation (no Docker, Docker stopped, no Ollama, missing models, a failing model download, a busy port):

- **Chat works right after installation.** The interface sent the model `llama3.2:3b` with every chat until a model was picked by hand, so on a new PC every chat failed with "Model 'llama3.2:3b' not found". It now uses the default model (the one the app downloads). AI Studio no longer falls back to a fixed model either.
- **Clearer start page when a model is missing:** it names the missing model and the reason instead of "running without its AI runtime".
- Error messages in the chat no longer show a tokens-per-second badge.
- `engine.log` records why Docker could not be used.

---

## Version 2.0.1 — The desktop app starts its own engine; reliability, privacy and security fixes

- **The installer and the portable exe now work on a new PC.** v2.0.0 only opened a window on `localhost:5173` and contained no engine, so it always ended on an error page unless the engine had been started from a source checkout. The app now ships the engine and on every start: finds Docker (also right after Docker Desktop was installed), starts Docker Desktop if needed, starts Ollama if installed, downloads missing AI models with progress on the splash screen, builds and starts the engine (`docker compose up --build`; the first start takes 10-20 minutes and needs internet), and opens StarkLLM. Data lives in `%APPDATA%\StarkLLM`, the Knowledge Base folder is `Documents\StarkLLM Knowledge Base`, and every installation gets its own secret key. When something is missing the window says what and how to fix it, with the engine log.
- **Code runner:** numpy and pandas work under the memory limit.
- **Clear messages:** a document that cannot be embedded because Ollama is missing says what to do instead of showing a connection error.

Found by running a pre-registered scenario suite (S01-S13) against v2.0.0: 52 of 213 checks failed; after these fixes 10 remain, each analysed (watcher architecture, a missing export feature, test assumptions, or deliberate behaviour).

- **Security:** registration is validated (username/password rules, case-insensitive unique names); backup and restore are administrator-only, restore rejects unsafe or broken archives before touching anything; model and voice routes need a login; memory deletion is scoped to its workspace.
- **Privacy:** live market prices are off until you turn them on; the Google Fonts import is gone; the price proxy needs login and consent.
- **Code runner:** the chat's Python runner checks the code first and runs it in a clean environment with memory, time and output limits (a convenience limit, not a security boundary).
- **Errors you can act on:** Ollama out-of-memory, timeout and "not reachable" now say what to do; errors are never saved as the assistant's answer; `/health` shows the real version.
- **Data hygiene:** deleting a workspace removes its files, vectors, chats and memories; `%` and `_` in search are literal; invalid prompt templates and truncate values are rejected; dashboard counts only indexed documents; model status no longer matches by prefix; Python requirements are pinned.
- **Knowledge Base:** folders must be inside the KB directory; selecting folders for a workspace works; csv, json, xlsx, xml, log and markdown files are indexed; sync reports failed documents honestly.

Pull requests: #4, #5, #6, #7, #8, #9.

---

**Current Version:** StarkLLM Desktop v2.0.0  
**Release Date:** 2026-10-18  
**Status:** Official Windows Desktop Release (v2.0.0)

---

## Version 2.0.0 — Standalone Native Desktop Application *(v2.0.0)*

StarkLLM transitions from a browser-hosted interface to a **dedicated native desktop application** (Electron Desktop Shell), identical in behavior and experience to modern desktop AI applications like Cursor and Claude Desktop.

### Major Additions & Enhancements:

1. **Standalone Native Desktop App Window**:
   - Packaged as a true Windows application (`StarkLLM.exe`).
   - Opens in its own frameless/native styled window (1440x920) with midnight indigo theme framing.
   - Includes custom launch splash screen (`splash.html`), system tray icon with quick actions, and single-instance process lock.
   - Distributed as both an installer (`StarkLLM-v2.0.0-Setup.exe`) and portable executable (`StarkLLM-v2.0.0-Portable.exe`).

2. **Chat Folders & Sidebar Organization**:
   - Custom folders allow categorizing research, client projects, and coding sessions.
   - Folders support collapse/expand, renaming, drag/assignment, and real-time session filtering.

3. **Universal 4-Format Conversation Export**:
   - One-click export into Markdown (`.md`), clean JSON (`.json`), standalone HTML (`.html`), and Plain Text (`.txt`).
   - Timestamps, citation locators, word counts, and speed stats are fully preserved in exported documents.

4. **8 Curated Visual Themes**:
   - 8 bespoke palettes with frosted glassmorphism: Midnight Indigo (default), OLED Pitch Black, Liquid Glass, Cyberpunk Rose, Matrix Emerald, Sunset Amber, Arctic Frost, and Daylight Minimal.
   - Instant quick-switch popover in sidebar footer.

5. **Interface Languages**:
   - Localization engine: English is the active default; German is next.

6. **Hardware Telemetry & Live VRAM Dashboard**:
   - Real-time GPU video memory tracking, container status monitor, indexed chunk counters, and recent chats quick jump list.

---

## Before 2.0: the research beta

*Historical notes of the research beta of 2025, kept for reference. They do not describe current versions: StarkLLM no longer needs Docker or WSL2, and most limitations listed here are solved (backup and restore, web search, indexing progress).*

### Phase 2 — Local Tools (Local MCP Host) *(branch: phase-2-mcp-host)*

StarkLLM provides in-process local read-only tool calling for the running FastAPI backend and React frontend. (Note: this is an in-process local host, not a third-party JSON-RPC network client; no third-party MCP servers are supported).

#### A. Scope & Built-in Read-Only Tools

1. **`list_workspace_files`**:
   - Inspects and lists document metadata (filename, size, type, chunk count, timestamp) in the active workspace only (tenant-isolated).
   - Read-only; no modifications.

2. **`search_local_kb`**:
   - Performs hybrid vector & BM25 retrieval over the user's personal Knowledge Base index.
   - Returns passage snippets with canonical, honest citations and locators (`Page N`, `Section: ... Chunk N`, `Chunk N`).

3. **`fetch_cited_chunk`**:
   - Fetches the exact text passage for a specific document citation locator from Chroma vector collections.
   - Strict vector boundary; rejects raw filesystem traversal.

#### B. Security, Execution Gate & User Confirmation

- **Server-Side Execution Gate**: `POST /api/v1/mcp/execute` requires a valid single-use `call_id` registered server-side from parsed assistant output. Direct invocation without an authorized pending ID is rejected with HTTP 403 Forbidden.
- **Explicit UI Confirmation**: Every tool call requires manual user confirmation in the UI before execution.
- **Visible & Editable Arguments**: Users can review and edit arguments directly in the confirmation card before running.
- **Non-Destructive Cancellation**: Rejecting or cancelling a tool call drops the pending call ID and leaves the chat session intact.
- **Stream Resilience**: Malformed or broken JSON tool calls emitted by the model render an Error Chip (`⚠️ Malformed Tool Call JSON`) without killing the chat stream or crashing the UI.
- **Local Persistence Only**: Tool toggles, host enablement, and local server configs persist exclusively in `data/mcp_config.json`. No cloud or external registry is contacted.
- **RAG Prompt Injection Defence**: Fenced ` ```tool_call ``` ` blocks found inside retrieved document chunks are stripped before the context reaches the LLM prompt, so adversarial document content cannot trigger interactive tool cards.

#### C. Explicit Non-Goals (Out of Scope for Phase 2)
- No write tools (`write_file`, shell execution, system commands).
- No internet access or web search tool execution in MCP host.
- No third-party external MCP server installer or marketplace.
- No OS-wide overlays or window injections.
- No changes to Docker localhost 127.0.0.1 port bindings.

---

### Phase 1.5 — Honest Citations + Live KB Folder Watcher *(branch: phase-1.5-citations-and-gkb-sync)*

#### A. Citations — page / section locators

- **PDF**: Source headers now show `filename (Page N)` using the 1-indexed PDF page number stored in Chroma metadata.
- **DOCX**: Parser groups paragraphs by heading style (Heading 1/2, Title). Each group emits a `Section: 'Title' ChunkN` locator — no invented paragraph numbers.
- **TXT / MD / HTML / CSV / JSON**: Each semantic chunk carries a `Chunk N` locator.
- **Images**: Vision-described images carry an `Image` locator.
- All locators flow from `rag_service.py` (workspace RAG) and `kb_service.py` (personal KB indexer) into Chroma metadata, then through `_build_citation_label()` in `chat.py` into the LLM context window and the `X-WS-Sources` / `X-KB-Sources` response headers.
- Source headers in the UI now display `filename (Page 4)` instead of bare filenames.
- WS and KB source labels are delimited with `|` (not `,`) in HTTP headers to avoid ambiguity with locator text that may itself contain commas.

#### B. Global Knowledge Base — Real Windows folder mapping & interval-poll sync

- **Windows folder mapping (Phase 1.5B)**:
  - The native Windows launcher (`start.exe`) allows mapping local Windows folders via `start.exe --add-folder` or the `[A]` command.
  - When a folder is mapped, the launcher copies files into `./knowledge_base_data/<slug>/` using a one-way `robocopy /E` background process (`/MON:1 /MOT:1`).
  - The initial copy pass completes synchronously before indexing begins.
  - Changes in a mapped Windows folder appear within about one minute (robocopy `/MOT:1` plus KB poll interval). Not a live, continuous, or kernel watcher.
  - Raw user files on Windows are never deleted or modified. Existing files in destination outside the source tree are preserved.
- **Explicit rejection of Windows paths in UI**:
  - The web UI detects Windows paths (e.g. `C:\...`) and prevents submission, explaining the launcher mirror workflow.
  - The backend returns HTTP 422 if a Windows path is sent directly, preventing un-indexable configurations.
  - Inaccessible paths log a `WARNING` in the watcher (no silent skipping at DEBUG level).
- **Supported KB file formats**:
  - Knowledge Base indexes: **PDF**, **DOCX**, **PNG**, **JPG**, **JPEG**, **TXT**, **MD**, **HTML**.
  - **CSV** and **JSON** are intentionally excluded from KB indexing until dedicated tabular chunkers are implemented (they remain supported in Workspace uploads).
- **Sync & Polling details**:
  - `KBService` background thread (`KB-Folder-Sync-Watcher`) polls active folders every `KB_AUTO_SYNC_INTERVAL_SECONDS` (default **30 s**, env-tunable).
  - **Detection mechanism**: `os.walk` + `os.path.getmtime` — **not** a kernel filesystem watcher. Changes are detected within the poll interval.
  - File-system changes are debounced for `KB_SYNC_DEBOUNCE_SECONDS` (default **3 s**) before triggering `sync_folder()`.
  - Overlap-safe via `_acquire_sync_lock()` — duplicate in-flight syncs are skipped.

---

### Overview

This is an official frozen research-beta snapshot of StarkLLM, designed for local-first privacy, document RAG, and personal knowledge base exploration using Docker and native Ollama on Windows.

---

### What Works

- **Clean Docker Startup**: Automatic database initialization on clean volume creation without Alembic schema collision.
- **Pre-Configured Environment**: Ready-to-run `.env` shipped directly in the distribution archive with secure research defaults.
- **Default Models**:
  - Chat / Completion: `qwen2.5:7b` (default; `qwen2.5:3b` for lightweight setups)
  - Document Embeddings: `nomic-embed-text` (default)
  - Vision (optional): `llava`
- **Robust Launchers (Phase 1 Hardened)**:
  - `start.exe`, `start.cmd`, and `start.bat` perform automated container cleanup before launch to prevent naming and port conflicts.
  - Preflight checks verify Docker Desktop engine status, WSL2 kernel availability, Ollama reachable on host, required local models, and free local ports (8000/5173).
  - Generates `preflight_report.txt` for instant diagnostic and support triage.
  - Launchers poll backend `/health` before launching the browser to eliminate HTTP 502 Bad Gateway race conditions.
- **Onboarding Wizard Resilience**: Exponential backoff and automated retry handling during backend container initialization.
- **Verified Packaging**: Complete standalone distribution ZIP with all frontend/backend source assets, launchers, and offline TTS models included.

---

### Required Host Software & Prerequisites

1. **Operating System**: Windows 10 / 11 with WSL2 enabled.
2. **Docker Desktop**: Installed and running in the system tray.
3. **Ollama**: Installed natively on Windows host from [ollama.com](https://ollama.com).
4. **Recommended Models**:
   ```bash
   ollama pull qwen2.5:7b
   ollama pull nomic-embed-text
   ```

---

### Known Limitations

- **Backup / Restore UI**: Full automated database and vector backup/restore UI is not yet implemented (manual volume backups supported).
- **TTS Languages**: High-quality local Piper TTS models are included for English and German.
- **Web Search**: Optional live external web search toggle is not integrated; all queries operate exclusively on local documents and knowledge base.
- **Indexing Progress**: Real-time per-chunk indexing progress indicators in the Knowledge Base UI are basic.
- **Authentication Key**: The `SECRET_KEY` included in the default `.env` is a research default intended for local single-user research installations. Change it in `.env` if exposing on local network.

---

## Disclaimer

StarkLLM is provided "as is" under the Apache License 2.0, without warranty of any kind.
