# iOS: the direction of answers with mixed Persian/Arabic and English text

Design note, no code yet. It compares how the iOS app chooses the direction of an answer today with the desktop
rule in `frontend/src/utils/answerBidi.js`, and proposes moving iOS to the desktop rule, block by block.

## Today on iOS: one direction per message, from its first letter

- `StarkCore/Chat.swift`, `readsRightToLeft(_:)`: the first alphabetic character of the whole text decides. If it is
  in the Hebrew/Arabic ranges (U+0590–08FF, FB1D–FDFF, FE70–FEFF), the text reads right to left.
- `MarkdownView` sets that one `layoutDirection` on the whole answer, so every paragraph, heading, list item and quote
  takes it. A text without letters (a number or a date) keeps the app's direction. `QuestionView` does the same for
  the user's question. Code blocks are always left to right.
- Inside a paragraph nothing is isolated. CoreText applies the plain Unicode bidi algorithm, as a browser would.

What goes wrong with mixed answers (the cases the desktop rule was written for):

1. A Persian answer whose first word is Latin ("StarkLLM …", "Docker …", "Windows 11 …") is laid out left to right
   as a whole: aligned left, list markers on the left.
2. An English answer that quotes a Persian paragraph shows that paragraph left-aligned and left to right. A Persian
   answer with one English paragraph shows that paragraph right to left.
3. Inside a right-to-left paragraph, Latin terms with digits or signs are shown out of order:
   - "Windows 11" becomes "11 Windows", "16 GB" becomes "GB 16", "C++" becomes "++C";
   - telephone numbers are reversed;
   - a closing bracket or full stop jumps to the other end.
4. While an answer streams in, its first word decides for the whole answer. A Persian answer that begins with a
   Latin name starts left to right and stays that way.
5. Lists and (once #335 is merged) tables follow the whole answer, not the majority of their items or cells.

## Desktop: per block (`answerBidi.js`, owner 3 Dec 2026: "very important")

- `answerDirection`: the answer has one main direction. It is the page's, unless the text clearly reads the other
  way: every block of at least three words votes with its words.
- `blockDirection` / `decideDirection`: each paragraph, heading, list item, table cell and quote gets its own
  direction. A block that only starts with a foreign name keeps the answer's side. A block of one or two foreign
  words keeps the answer's side, and those words are isolated as a whole.
- A list takes the direction of most of its items; a table takes the direction of most of its cells.
- Inside a right-to-left block, Latin runs with a digit or a sign are isolated (`latinRuns`, `ltrRuns`, telephone
  numbers, units). Inside a left-to-right block, right-to-left runs are isolated (`rtlRuns`). A quotation in the other
  direction is isolated as a whole.
- Inline code and code blocks are left to right; right-to-left runs inside code are isolated.
- Streaming: a direction is left only when at least three words speak against it.
- Tested by `frontend/tests/answerDirection.test.mjs` on the samples in `tests/fixtures/mixedDirectionSamples.mjs`.

## Proposal: the same rule on iOS

1. **Port the rule to `StarkCore`** as `AnswerDirection.swift`. It is pure, with no SwiftUI, so it is testable on
   macOS like the rest of the package. Port `decideDirection`, `answerDirection`, `blockDirection`, `latinRuns`,
   `rtlRuns` and `quotedRuns` with the same thresholds: three words, sentence words, units and the telephone pattern.
   `readsRightToLeft` stays for the few places that need one direction for a short text, such as a chat title.
2. **One set of cases for both apps.** Write the samples and their expected directions and runs to a JSON fixture
   that `answerDirection.test.mjs` already reads, or generate it from the `.mjs` file. The Swift tests then check the
   same cases. If the two implementations drift apart, one of the two test suites fails.
3. **`MarkdownView`:**
   - The answer's main direction comes from `answerDirection` over its blocks.
   - Each block view gets `.environment(\.layoutDirection, blockDirection(...))`.
   - Lists (and tables, after #335) get their majority direction.
   - The `item` marker follows its list's direction.
4. **Isolation in `inline(_:)`:** wrap each run in the Unicode isolate characters LRI U+2066 or RLI U+2067 and PDI
   U+2069. CoreText supports them, and SwiftUI has nothing like `<bdi>`.
   - Copying: `textSelection` would copy the invisible characters. The Copy button strips U+2066–2069; selection
     copy needs a check.
   - VoiceOver: the isolate characters are not spoken; to be confirmed in the Simulator.
5. **Streaming:** `ChatModel` keeps the answer's last direction and passes it as `prior`, so the three-word rule
   holds while the text grows and the answer does not flip back and forth.
6. **The question bubble** uses `blockDirection` with the app's direction as the context.

## Tests and checks

- StarkCore unit tests over the shared fixture.
- Snapshot pictures in fa, ar and en of the cases above, at 320 pt and with the largest text: Persian with "StarkLLM"
  first, "Windows 11" and "16 GB" inside Persian, an English answer quoting Persian, a mixed list, a telephone number.
- `LowScreenTests` style runs with `-testLanguage fa` in CI.

## Open questions

- Should the Android app take the same rule? It has its own `ui/Markdown.kt`. The shared fixture would serve it too.
- Answer text that is cut at the end while streaming (an open quotation): the desktop treats it as quoted until the
  end. iOS would do the same.

Effort: about one PR for the StarkCore port with tests, and one for `MarkdownView`, copying and pictures.
