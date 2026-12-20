# Opening and reading a web page from the chat

"Open starkllm.com", "mach die Seite ... auf", "was steht auf ...": before, the chat model answered that it has no
access to the internet. Now code recognises the address and the wish, and the chat shows a button.

## What the user sees

| The message | The chat offers |
|---|---|
| a wish to open a page, or only an address | **Open {site}** |
| a question about what a page says | **Read {site} and answer**, and **Open {site}** |
| a question whose web search gave nothing | under the answer: **Search in the browser** (DuckDuckGo with the question) |
| a page or a search that is open in StarkLLM's own window | **Use this page for the answer** |

Nothing is opened, read or sent before the click. On Windows a page opens in StarkLLM's own browser window, in a new tab
when the window is open already. On a Mac that window is off (`desktop/platform-features.js`), so the browser of the system
opens the page, and "Use this page for the answer" does not exist there. A check that asks for a human is shown to the
user like every other page; StarkLLM does not answer it.

A job on a site ("book a table at ...") is still offered as a web task first. The messages with the buttons are not kept in
the chat history; a question answered from a page is, with the page as its source.

## What is recognised

`frontend/src/utils/openSite.js`: one address in a short message of the user's own (240 characters, two lines, three
sentences), with a word for opening or reading in one of the ten languages. `https://` is not needed; a spoken dot
("punkt", "dot", "nokta", ...) is understood. Not recognised: e-mail addresses, file names, addresses of this PC or the home
network, addresses with a user name in front, a refusal or the question whether an address is safe, and messages with an
amount, a payment, a parcel or an account.

Before a button is shown, the engine checks the address (`POST /web-pages/check`, no connection): not when it stands in a
letter that the inbox marks as a possible scam, nor in a scam text pasted earlier in the chat, nor while StarkLLM is
Offline or Confidential. The check is made again when the page is read.

## How the page reaches the answer

1. `POST /web-pages/read` fetches the page through `core/netguard.py` (recorded as `web_import`, 20 seconds, size limit, no
   way from the internet to the home network) and returns address, title and text. "Use this page for the answer" takes
   the text the window shows instead (`webTask.pageText`), without a connection.
2. The question goes to `POST /chat` with `page`. The text stands where web results stand, inside the same block for
   untrusted data, and the page is the source of the answer. No search is made and the documents are not searched. Of a long
   page the beginning and the parts that fit the question are used (`services/web_page.py`).

`X-Web-Failed` of an answer says why a web search gave nothing: `blocked_by_check`, `no_results`, `unreachable`, or empty.

When a question names an address without a wish ("What is example.com used for?" is already a question about the page;
"Compare example.com with ..." is not), the model is told that the app can open pages and how, so it does not say that
it has no internet access. Only clients that show the buttons ask for this (`opens_pages`).
