# Three drafts for StarkLLM's browser window (#696)

Design only, no app code. The owner finds the window too dry and wants one obvious button that opens it.
Start with [the overview](shots/0-overview.png), then open a draft in any browser; the dark line at the bottom switches
view, theme and language (it is not part of the design).

| | A "Familiar" | B "Side" | C "With Lucy" |
|---|---|---|---|
| File | [a-familiar.html](a-familiar.html) | [b-side.html](b-side.html) | [c-lucy.html](c-lucy.html) |
| Tabs | at the top, as in most browsers | in a column at the side, with the favourites above | pills in one line; the open tab is the address field |
| Start page | Lucy looks over the search field, favourites, often used | greeting, often used, the last pages (favourites stay in the column) | Lucy in full, "Search myself" or "Let Lucy do it", favourites, often used |
| Lucy works / needs you | a line under the address | a card in the column with the last steps | a line of her own at the bottom |
| Lists | beside the page (History shown) | in place of the column (Downloads shown) | a full page, "Library" |
| Button in StarkLLM | "Browser" in the menu, below Chat | a large button above the menu | a card with Lucy at the bottom of the menu |
| Colours | cool grey | warm paper | Lucy's blue |
| Good | nothing to learn, most room for the address, smallest change | many tabs stay readable, steps visible | most character, nearest to what is special about StarkLLM |
| Less good | least surprising | a habit to learn; the column takes 268 px | short address field, few tabs fit, a line always takes room at the bottom |
| Cost | **M**, about four small pull requests | **L**: new column, resizing, narrow form | **L**: new tab line, and a way from the window to the chat |

S is under a day, M one to three days, L more than three: estimates, nothing was tried in the app.

## Recommendation: A

A user is at home in it at once, the true address has the most room, and the line of a task stays where it is today.
From C it should take one thing, the mark "opened by Lucy" in the history. The button of A is best too: always in the same
place, it looks like the rest of the menu, and it shows "Needs you".

Order: 1. the button; 2. the start page; 3. tabs in the title bar, new colours, site icons; 4. lists beside the page, the
step in the line. 1 and 2 are the same work for every draft.

## What every draft keeps

- **A web page cannot imitate the window.** Tabs, address, Lucy's line and frame are drawn by the app outside the page, as
  today. The line touches the frame or the window's edge, where a page cannot draw.
- **The question is answered only in the chat card.** The window says "Your turn" and has "Go to the chat", no Yes or No.
- **StarkLLM in control is always visible**: violet frame, violet line, Lucy's sign on the tab, her own pointer; green and
  dashed when it is the user's turn. Never colour alone: the words
  and the style of the line change too.
- **"Take over" is the pause**, with Esc, and Stop is beside it. Same words as today.
- **The real address is always there.** The part that names the owner of the site is strong (tickets.**talbahn.example**);
  when room is short, only the end is cut. It comes from the window, never from the page. A site icon is never put in the
  address field, where it could look like the lock.
- "Local tool allowed" and the frame's behaviour while the user clicks stay as they are; they are not drawn here.

## Privacy

- **Site icons** are not loaded today ([browser-features.md](../../docs/browser-features.md)); this would be new. Rule: only
  the icon the visited page names, only while the user or a task is on that page, only from the same site, through the
  network layer, never from an icon service. Small, turned into a plain picture by the app, kept encrypted with the
  favourites. Without one: the first letter. The entry D12 in [privacy-network.md](../../docs/privacy-network.md) must say it.
- **The start page makes no request.** Better than today: now a new window loads duckduckgo.com at once. The page is part
  of the app; the search goes out only with Enter, and nothing is sent while typing.
- **Often used** is counted from the history on this PC, per account, encrypted, not sent. Lucy's visits should not count.
  It goes with "Clear history" and needs a switch to turn it off.

## To decide when building

- Fully offline: the button still opens the window, with the start page and one line that says why nothing loads?
- Where the browser does not exist (macOS today, the Docker version), the button is not shown.
- Texts here are drafts in English and Persian; the app needs all ten languages.

## Pictures and checks

`node tools/build.mjs` writes the three pages from `src/`, `node tools/shots.mjs` the pictures in `shots/` (1440 x 900 and
700 x 900) with Chrome. It also checks every view for text contrast (WCAG AA), cut or lost text, a cut site name and
missing Persian texts. Long tab titles and the end of an address may be shortened. The contrast of icons and lines was
judged by eye. `python tools/overview.py` writes the overview. All sites, names and prices are made up.
