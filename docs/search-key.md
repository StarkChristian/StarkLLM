# Web search with the user's own key

Settings > Answers and AI model > For experts ("Web search with your own key") lets an experienced user enter a key of
an official search service. With web search on, this service is asked first. Without a key nothing changes: the usual
web search (E1 in [privacy-network.md](privacy-network.md)) answers.

## What is sent

`backend/app/services/search_service.py`, through `core/netguard.py` as the feature `web_search_key` (a line of its own in
the list of connections; refused in Offline and Confidential, and never used for a question from a paired phone):

| | Brave Search | Mojeek |
|---|---|---|
| Address | `https://api.search.brave.com/res/v1/web/search` | `https://api.mojeek.com/search` |
| Key | header `X-Subscription-Token` | `api_key` in the address: the service takes it only there |
| Also sent | the question (at most 400 characters and 75 words), its language, the number of results (5), `User-Agent: StarkLLM (https://starkllm.com)` | the same |

No documents, no other message of the chat, nothing about the user. "Test the key" sends one search for the word "test".

When the service refuses the key, its quota is used up, it gets too many questions at once or it cannot be reached, the
answer says so and the usual web search follows. When it answers and finds nothing, no other service is asked.

## Where the key is

As the key of an online AI service ([cloud-key.md](cloud-key.md)), with the same code (`desktop/cloud-key.js`): one per
account, wrapped by the key store of the computer, in a file of its own (`search-keys.json`). The engine gets it in memory
before a question with web search (`POST /api/v1/search-key/internal/set`, only for the desktop app, encrypted) and
forgets it at sign-out and at the end. No endpoint gives it out; it is in no backup, export or log. A page in a plain
browser has no place for it, so there the setting is not shown.

## What the terms of the services ask for

Read on 19 December 2026. Check them again before a service is added or a release changes what happens to results.

| | Brave Search API (terms of 1 September 2026) | Mojeek Web Search API |
|---|---|---|
| Use with AI | not for making, training or testing AI models (3(b)(xiii)); the service offers the interface for assistants | allowed for assistants (1.6.1); generated answers are allowed (1.6.8.2) |
| Keeping results | no, only for the moment they are needed (3(b)(i)) | no, at most one hour for the same user, unless the plan includes storage (1.6.8.1) |
| Naming the service | optional; with its logo and fixed words when used as a mark (4(d)) | not needed (1.6.4) |
| Key | kept secure, not shared (4(a)) | - |

What StarkLLM does about it: the pages found go to the answer and to the screen once. They are not saved with the chat
(`services/chat_pipeline/own_search.py`, `saved()`), not written to a log and left out of exports; an opened chat says so.
There is no cache. The evaluation tools of this repository must not use Brave Search.

**Linkup is left out.** Its terms let it use the questions to develop and train its product (6.5) and allow the content
of the pages only for text and data mining (4.1). That does not fit what StarkLLM promises.

## Files

`backend/app/services/search_service.py`, `search_keys.py`, `chat_pipeline/own_search.py`, `backend/app/api/search_key.py`,
`frontend/src/utils/searchKey.js`, `searchKeyText.js`, `frontend/src/components/SearchKeyRow.jsx`, `WebServiceNote.jsx`.
Tests, with made-up keys and answers only: `backend/tests/test_search_key.py`, `desktop/test/cloud-key.test.js`,
`frontend/tests/searchKey.test.mjs`.
