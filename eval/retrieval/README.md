# Retrieval evaluation (StarkLLM 2.7: reranker, "no good source", questions in other scripts)

Measures whether the passages that go to an answer come from the right page, before and after the optional
multilingual reranker (`backend/app/services/reranker.py`), and whether "no good source"
(`backend/app/services/source_quality.py`) fires on questions the documents cannot answer, without firing on ones
they can.

- `corpus.py`: one folder PDF per language (de, en, fr, es, it, tr). Page 1 is the language's test letter
  (`backend/tests/fixtures/letters`); pages 2-6 are a tenancy agreement, a car insurance policy, a cardiology
  appointment, an internet contract and a payslip, written so that they share vocabulary (amounts, dates, "monthly",
  "notice"). All six folders and the other fixtures (`tests/fixtures/msi`, the US invoice) go into one workspace: 47
  passages, letters of the other languages compete too. 48 questions with their page (8 per language, paraphrased:
  "Can I have breakfast before my heart test?") and 12 without an answer (a passport; household insurance next to the
  car insurance).
- `run.py`: indexes with the engine's own pipeline and local embeddings (nomic-embed-text), asks every question
  through `RAGService.query_merged` (the chat's call, 5 passages) per variant, scores hit@1 / hit@3 (the passage at
  rank 1 / within 3 comes from the right file and page) and the "no good source" decisions. How to run it: see the
  docstring. Results go to `results/` (not committed).

## Results (28 Nov 2026, test server, engine image 2.4.0 with this branch's code)

| variant | hit@1 | hit@3 |
|---|---|---|
| today (hybrid search + the bundled English reranker) | 39/48 = 81 % | 46/48 = 96 % |
| **with the reranker** (gte-multilingual-reranker-base int8, 20 candidates, fused with the first-stage order) | **46/48 = 96 %** | **48/48 = 100 %** |
| same, 30 candidates | 45/48 = 94 % | 48/48 = 100 % |
| same, the reranker's order alone (not fused) | 35/48 = 73 % | 46/48 = 96 % |
| cross-encoder/mmarco-mMiniLMv2-L12 (119 MB) instead, 30 candidates, fused (first run) | 40/48 = 83 % | 46/48 = 96 % |
| same, its order alone | 11/48 = 23 % | 23/48 = 48 % |

Per language with the reranker, hit@1: de 8/8, en 8/8, fr 8/8, es 7/8, it 8/8, tr 7/8 (today: 6, 7, 6, 7, 7, 6).

Time of the reranker per question, 20 candidates, on a Ryzen 9 7940HS shared with other jobs: median 760 ms, p95 902 ms
(8 threads); 953 ms with 4 threads, 1523 ms with 2. 30 candidates: median 1183 ms. The whole retrieval without the
reranker: median 52 ms. The engine cuts the number of candidates to stay within 1.5 s and skips the reranker on a PC too
slow for 8 candidates (`reranker.plan`).

For comparison, a Qwen3-Reranker-0.6B-class model through Ollama (yes/no log-probabilities of `qwen3:0.6b`, one request
per passage; Ollama has no rerank endpoint): 10.4 s for 30 passages on the same CPU.

## "No good source"

Thresholds are chosen so that none of the 48 answerable questions is flagged (a wrong notice hides a correct answer):

| variant | unanswerable caught | answerable wrongly flagged |
|---|---|---|
| without the reranker (similarity + shared words) | 0 of 12 | 0 of 48 |
| with the reranker (score + shared words) | 2 of 12 (DU2, SU2: passport) | 0 of 48 |

This is the honest limit of scores from the retrieval itself. The best reranker score of an unanswerable question
(0.26-0.50) overlaps the scores of answerable ones (from 0.325): "household insurance" next to a car insurance policy
scores like a real answer, and the embedding similarity of unanswerable questions is even higher than that of many
answerable ones. The notice therefore fires only on clearly weak retrieval; the remaining cases are left to the model's
refusal rules in the prompt and the term check of `chat.py`. Next step if more is wanted: an answerability check by
the chat model itself (one short extra call) or a reranker trained for "does this passage answer it".

# Questions in other scripts (StarkLLM 2.7, fix27/intl)

Scenario test §49 asked 12 questions in Arabic, Persian, Chinese and Japanese about the English persona's letters; 3
were answered right. The search returned passages of the English e-book (Alice in Wonderland) instead of the letters:
nomic-embed-text and the keyword search are both blind across scripts.

- `intl.py`: the scenario kit 2.6.1 (`~/scenario-kit-2.6.1`), one workspace per persona (de, en, es, fr, it, tr) with
  its letters and its e-book (the recording is left out). Questions: the 12 of `intl/expected-intl.json` in the English
  workspace (their source files are in `INTL_SOURCES`, the kit does not name them) and the personas' own questions
  with source files (42; follow-ups, image and web questions left out), so a change for one group does not hurt the
  other. hit@1 / hit@3: the passage at rank 1 / one of the first 3 comes from a source file of the question, through
  `RAGService.query_merged` (the chat's call, 5 passages). Every embedding model sees the same passages (chunked once).
- `intl_answers.py`: the 12 questions through the engine's real chat endpoint with a local chat model, with a rough
  check of answer language and amounts (a first filter; read the answers).

## Results (29 Nov 2026, test server, engine image 2.4.0 with this branch's code, Ollama on CPU)

Before = 2.7 main (nomic-embed-text, hybrid search, no reranker). After = this branch: a question in another script
than the documents is searched with its translation into the documents' language, made by the chat model
(`services/query_bridge.py`, qwen2.5:7b here). Cells: hit@1 / hit@3 of the questions with a source file (ja-03 has
none: there is no car insurance).

| | ar (3) | fa (3) | zh (3) | ja (2) | **intl (11)** | de (7) | en (7) | fr (7) | es (7) | it (7) | tr (7) | **Latin (42)** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| before | 1/1 | 0/1 | 2/2 | 0/1 | **3/5** | 6/6 | 6/7 | 5/7 | 5/7 | 4/5 | 6/7 | **32/39** |
| **after** | 3/3 | 3/3 | 2/2 | 2/2 | **10/10** | 6/6 | 6/7 | 5/7 | 5/7 | 4/5 | 6/7 | **32/39** |
| before, reranker installed | 1/1 | 0/1 | 1/2 | 1/1 | 3/5 | 5/7 | 6/6 | 6/7 | 7/7 | 6/6 | 7/7 | 37/40 |
| after, reranker installed | 2/3 | 3/3 | 2/2 | 2/2 | 9/10 | 5/7 | 6/6 | 6/7 | 7/7 | 6/6 | 7/7 | 37/40 |

Latin-script questions take no bridge, so their rows are identical by construction. The one intl miss left is zh-03
("the dentist's bill"): the translation's "bill" pulls the Skyline mobile bills ahead of the Smilewell invoice.

### Embedding models (same eval; all pulled into Ollama, sizes as Ollama lists them)

| model | size | indexing 742 passages | plain: intl | plain: Latin | bridge: intl | with reranker: intl | with reranker: Latin |
|---|---|---|---|---|---|---|---|
| nomic-embed-text (default) | 274 MB | 46 s | 3/5 | 32/39 | **10/10** | 3/5 (bridge 9/10) | 37/40 |
| qwen3-embedding:0.6b | 639 MB | 174-186 s | 7/9 | 36/40 | 9/10 | 11/11 | 39/42 |
| bge-m3 | 1.2 GB | 110 s | 7/9 | 36/39 | 10/10 | 11/11 | 38/42 |
| snowflake-arctic-embed2 | 1.2 GB | 108 s | 6/8 | 34/39 | 10/10 * | 10/11 | 37/42 |
| granite-embedding:278m | 562 MB | 39 s | 5/7 | 34/40 | 9/11 * | 8/10 | 40/42 |
| embeddinggemma | 621 MB | 52 s | 7/8 | 33/41 | 10/11 * | 11/11 | 39/42 |
| paraphrase-multilingual | 562 MB | 32 s | 6/8 | 32/39 | 10/10 * | 9/11 | 37/42 |

\* first round, with the untranslated question still fused at weight 0.5 (see below); the others with the final setting.

Decision: **nomic-embed-text stays the default.** With the bridge it reaches the multilingual models on these
questions (10/10 hit@1 of 11), its Latin results are unchanged, it is the smallest download and the fastest to index
(a whole book on a laptop CPU), and existing indexes stay valid with nothing to re-index. The multilingual models are
better on the Latin personas without the reranker (bge-m3 and qwen3-embedding 36 against 32 hit@1 of 42), but with the
reranker installed the difference is 1-2 questions, and they need 2-4x the download and indexing time. Switching the
default for new installs would also need a re-index offer for existing ones (the vectors of two models cannot be mixed)
and the per-model "no good source" thresholds below; it is left as a separate decision. The desktop app already picks
an installed qwen3-embedding, bge-m3 or embeddinggemma over nomic on a fresh profile (`desktop/models.js`).

### Settings chosen with this eval

- **Weight of the untranslated question** (`RAGService.BRIDGE_ORIGINAL_WEIGHT`): 0, the translation alone is searched.
  nomic-embed-text, intl hit@1/hit@3: weight 0: 10/10, 0.25: 7/10, 0.5: 7/10, 1: 7/10 (the untranslated question's
  e-book passages still push the letters down). qwen3-embedding: 0: 9/10, 0.5: 10/11; bge-m3: 10/10 at 0, 0.25 and 0.5.
- **Which text the multilingual reranker reads** (`RAGService.RERANK_WITH_BRIDGE`): the question itself (it is
  cross-lingual). Intl hit@1 with the reranker, reading the question vs. the translation: nomic-embed-text 9 vs. 9,
  qwen3-embedding 10 vs. 9, bge-m3 10 vs. 10.
  The small English FlashRank reranker (used when the multilingual one is not installed) reads the translation.
- **The translating model.** Same eval, nomic-embed-text, intl hit@1/hit@3: qwen2.5:7b 10/10, qwen2.5:3b 9/10,
  qwen3:0.6b 10/10 (but it turned fa-02 "summarise the tax letter" into "Provide a translation of the document.").
  The chat uses the model the user chose for the answer: it is loaded already. Time of the translation on this
  server's CPU: median 1.5 s per question (once per question; the search reuses it). A cloud model never translates.

### "No good source" for these questions

In §49, ar-03 invented "€150 from 1 March 2026". Its passages were all from the e-book, and the notice did not fire:
`source_quality.about_documents` did not see a question ending in U+061F (the Arabic question mark), and the similarity of the e-book
passages (0.48) was above the threshold (0.45). Now the Arabic and the full-width question marks (U+061F, U+FF1F) count, a few possessive and document
words of ar/fa/zh/ja count, and the translation's words count as shared words. With the bridge the right letter is
found, so the notice has nothing to do on the 11 answerable questions (fired wrongly on none of the 53 answerable
questions in any variant with the bridge).

The similarity scale depends on the embedding model: lowest best similarity of an answerable question in this eval,
nomic-embed-text 0.58, bge-m3 0.42, qwen3-embedding 0.31-0.33, snowflake-arctic-embed2 0.28, embeddinggemma 0.35,
granite-embedding 0.66, paraphrase-multilingual 0.36. The single threshold 0.45 would have hidden correct
qwen3-embedding answers (ar-01, fa-01 and fa-03 flagged in the first round). `source_quality.VECTOR_WEAK_NO_WORDS_BY_MODEL`
now has one threshold per measured model, a little under its lowest answerable question; a model not measured gives
no notice from similarity alone (a wrong notice hides a correct answer).

### Answers end to end (`intl_answers.py`, qwen2.5:7b on the test server's CPU, English interface)

The 12 questions through the real chat endpoint, read by hand (the script's own amount check expects "£", the answers
write "pound sterling" and "pound" in Arabic and Persian, "英镑", "ポンド"):

| id | §49 (2.6.1, MSI) | this branch | note |
|---|---|---|---|
| ar-01 | wrong | partly | Workhub £195.00 by 7 Dec only; the other three December bills missing |
| ar-02 | right | right | scam, do not pay |
| ar-03 | wrong, in English, invented €150 | **right**, Arabic | £1,150 → £1,225 from February 2027, +£75 |
| fa-01 | wrong | partly | 31 December 2026 right; adds a wrong "1 October 2027" |
| fa-02 | partly | **right** | £5,975.10 by 31 Jan 2027, £2,583.40 + £3,391.70, appeal by 20 Dec 2026 |
| fa-03 | wrong | partly | £26.20 by 15 December 2026 right; the reason (roaming charge removed) garbled |
| zh-01 | wrong | partly | Skyline £26.20 and Workhub £195.00; Brightwater and Smilewell missing |
| zh-02 | right | right | scam |
| zh-03 | wrong (e-book) | **right** | £306.00 by 24 December 2026, SW-26-04127 |
| ja-01 | wrong, in English | **right**, Japanese | £1,150 → £1,225 from 1 February 2027 |
| ja-02 | wrong | **right** | £384.00 → £446.40, +£62.40 (16.25 %) |
| ja-03 | right | right | no car insurance in the documents |

All 12 answers are in the language of the question (two were in English in §49). 8 right, 4 partly, against 3 right
in §49. Two of the partial answers are the "what do I pay in December" lists: the payment overview is in the prompt (the
translated question is recognised as a payment question), but the 7B model lists only some of its letters when it
answers in Arabic or Chinese. That is the overview's wording and the model, not the search.

# Same language, ten languages (StarkLLM 2.8.1, `same_lang.py`)

Does every piece an answer needs reach the prompt? The model-compare pack (contract, law summary, letter, five SMS)
in all ten app languages, k=24 pieces as a local model gets them, through `retrieval_plan.retrieve`. Material and how
to run it: the docstring of `same_lang.py`. For fa, de and en the needed pieces are the MSI key of 12 Dec 2026
(2.8.1-beta.1, qwen3:8b); this eval reproduces the app's piece lists there: 239 of the 240 pieces sent for the 30
questions are the same as in the MSI log.

Cells: questions with every needed piece in the prompt, after the neighbouring pieces chat.py adds (as the answer
gets them). "before": main at #512; "after": this branch. Chunks: nomic-embed-text for every model (as the MSI);
cross-language translations: qwen2.5:3b (qwen3:8b does not fit the server's 3 GB test container), cached, the same
text before and after.

| model | | en | zh | es | ar | fr | de | ja | tr | fa | it | all | cross |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nomic-embed-text (default) | before | 8/10 | 9/9 | 5/9 | 3/9 | 5/9 | 4/10 | 9/9 | 3/9 | 8/10 | 6/9 | 60/93 | 4/10 |
| | after | 10/10 | 9/9 | 6/9 | 6/9 | 5/9 | 7/10 | 9/9 | 6/9 | 9/10 | 7/9 | 74/93 | 10/10 |
| bge-m3 | before | 8/10 | 9/9 | 6/9 | 5/9 | 7/9 | 5/10 | 9/9 | 5/9 | 8/10 | 7/9 | 69/93 | 8/10 |
| | after | 9/10 | 9/9 | 6/9 | 7/9 | 7/9 | 7/10 | 9/9 | 6/9 | 9/10 | 8/9 | 77/93 | 10/10 |
| qwen3-embedding:0.6b | before | 7/10 | 9/9 | 5/9 | 6/9 | 7/9 | 6/10 | 9/9 | 5/9 | 8/10 | 6/9 | 68/93 | 8/10 |
| | after | 9/10 | 9/9 | 6/9 | 8/9 | 8/9 | 8/10 | 9/9 | 5/9 | 9/10 | 8/9 | 79/93 | 9/10 |

No language and no cross-language case is lower after, with any of the three models.

What made the difference:

- Keyword search (`keyword_search.py`): the stop words of every language, folded like the text (Persian and Arabic
  ones were never removed, accented ones never matched), BM25 with numbers left out of a piece's length (a piece of
  SMS with dates and amounts counted as twice as long), word endings (Turkish "mesaja" finds "mesaj"). Persian P9:
  SMS 4 and 5 from rank 29 to 9.
- Neighbouring pieces (`neighbours.py`): ids of text and Markdown pieces have no page and never matched, so #512 (the
  small document completed first) did nothing for them; the MSI pack is Markdown.
- Documents of the question (`focus_documents.py`): documents with little weight among the k places keep their two
  best pieces, the rest of their places go to the documents the question is about.
- Compression after the choice (`retrieval_plan.py`): a sentence is removed from a piece only when a piece that is
  sent holds it (German annex piece: 697 > 607 characters before, 697 > 681 now); lines without letters or digits
  (table rules) are never removed.
- Query bridge: a Latin question about Latin documents in another language (Turkish about Spanish) is translated
  too when its language is sure.

Still missed with nomic-embed-text: de P4 (the annex "Anlage B", rank 29), de P5, de P10 (a law-summary piece, rank
31-32), fa P4 (piece 18, rank 33), and in es, fr, ar, tr, it mostly contract questions (P1, P2, P4, P10: needed pieces
at rank 24-48; two Turkish ones not among the 48 candidates at all). They need a better ranking of the pieces themselves (an embedding model or the reranker), not
another share of the 24 places.
