// Realistic answers with mixed directions: the cases of tests/answerDirection.test.mjs and of the page to check by eye
// (tests/fixtures/mixed-direction-check.html, made by scripts/make-direction-check.mjs). Arabic and Persian are
// written as \u escapes: only the translation files hold Arabic script (scripts/check-languages.py). Each sample says
// in English what it holds and what to look for.

export const SAMPLES = [
  {
    id: 'fa-terms',
    ui: 'rtl',
    title: 'Persian paragraph with English terms, numbers with units and a version',
    look: 'Right to left. "Windows 11", "16 GB RAM", "RTX 3060", "qwen3:14b", "9.3 GB" and "2.7.2" read left to right as written; the brackets close around the version; the full stops stand at the left end.',
    // "To run StarkLLM on Windows 11 you need at least 16 GB RAM and a graphics card like RTX 3060. The model qwen3:14b takes about 9.3 GB (version 2.7.2)."
    text: '\u0628\u0631\u0627\u06cc \u0627\u062c\u0631\u0627\u06cc StarkLLM \u0631\u0648\u06cc Windows 11 \u0628\u0647 \u062d\u062f\u0627\u0642\u0644 16 GB RAM \u0648 \u06cc\u06a9 \u06a9\u0627\u0631\u062a \u06af\u0631\u0627\u0641\u06cc\u06a9 \u0645\u062b\u0644 RTX 3060 \u0646\u06cc\u0627\u0632 \u062f\u0627\u0631\u06cc\u062f. \u0645\u062f\u0644 qwen3:14b \u062d\u062f\u0648\u062f 9.3 GB \u0641\u0636\u0627 \u0645\u06cc\u200c\u06af\u06cc\u0631\u062f (\u0646\u0633\u062e\u0647 2.7.2).',
  },
  {
    id: 'fa-files',
    ui: 'rtl',
    title: 'Persian paragraph with inline code, a Windows path, a file name and a web address',
    look: 'Right to left. The path starts with "C:\\" at its left, the file name with "05-", the address with "https://" and ends with "lang=fa"; the full stop after the address stands left of it, not inside it. The file name is not broken at a hyphen: it stands whole in one line.',
    // "Open the file settings.json in the folder C:\Users\test\AppData\Roaming\StarkLLM. The report is in 05-tax-office-statement.pdf; guide: https://example.org/docs/install?lang=fa. Then run the command npm run build."
    text: '\u0641\u0627\u06cc\u0644 `settings.json` \u0631\u0627 \u062f\u0631 \u067e\u0648\u0634\u0647 C:\\Users\\test\\AppData\\Roaming\\StarkLLM \u0628\u0627\u0632 \u06a9\u0646\u06cc\u062f. \u06af\u0632\u0627\u0631\u0634 \u062f\u0631 05-tax-office-statement.pdf \u0627\u0633\u062a\u061b \u0631\u0627\u0647\u0646\u0645\u0627: https://example.org/docs/install?lang=fa. \u0633\u067e\u0633 \u062f\u0633\u062a\u0648\u0631 `npm run build` \u0631\u0627 \u0627\u062c\u0631\u0627 \u06a9\u0646\u06cc\u062f.',
  },
  {
    id: 'fa-lists',
    ui: 'rtl',
    title: 'Persian numbered list and bullet list, one item in English',
    look: 'Numbers and bullets stand at the right; item 3 is English: it reads left to right and keeps its number in its own line. "Docker Desktop 4.36" and "C++ Redistributable (x64)" are not reordered; "Ollama" stands at the right like the other bullets.',
    // "Installation steps:" 1. "Install Docker Desktop 4.36." 2. "Open the file docker-compose.yml." 3. (English) 4. "At the end also install C++ Redistributable (x64)." - "Memory: 16 GB" - "Ollama" - "Speed: 42 tok/s"
    text: '\u0645\u0631\u0627\u062d\u0644 \u0646\u0635\u0628:\n\n1. Docker Desktop 4.36 \u0631\u0627 \u0646\u0635\u0628 \u06a9\u0646\u06cc\u062f.\n2. \u0641\u0627\u06cc\u0644 `docker-compose.yml` \u0631\u0627 \u0628\u0627\u0632 \u06a9\u0646\u06cc\u062f.\n3. Run the installer as administrator and restart the PC.\n4. \u062f\u0631 \u067e\u0627\u06cc\u0627\u0646 C++ Redistributable (x64) \u0631\u0627 \u0647\u0645 \u0646\u0635\u0628 \u06a9\u0646\u06cc\u062f.\n\n- \u062d\u0627\u0641\u0638\u0647: 16 GB\n- Ollama\n- \u0633\u0631\u0639\u062a: 42 tok/s',
  },
  {
    id: 'fa-table',
    ui: 'rtl',
    title: 'Persian table with model names, sizes and one English cell',
    look: 'The first column ("model") is the rightmost one. Every cell starts at the right edge of its column, also the English cell, which reads left to right; "qwen3:14b", "9.3 GB" and "gemma3 (4b)" read left to right; "87%" has its percent sign at the right of the number, not "%87".',
    // header: model | size | note; rows: "for long letters", (English), "87% accuracy in the test"
    text: '| \u0645\u062f\u0644 | \u062d\u062c\u0645 | \u062a\u0648\u0636\u06cc\u062d |\n|---|---|---|\n| qwen3:14b | 9.3 GB | \u0628\u0631\u0627\u06cc \u0646\u0627\u0645\u0647\u200c\u0647\u0627\u06cc \u0637\u0648\u0644\u0627\u0646\u06cc |\n| llama3.2 | 2 GB | Fast, good for short questions |\n| gemma3 (4b) | 3.3 GB | \u062f\u0642\u062a 87% \u062f\u0631 \u0622\u0632\u0645\u0648\u0646 |',
  },
  {
    id: 'fa-heading-quote',
    ui: 'rtl',
    title: 'Persian heading that starts with a Latin name, an English block quote, a quoted English sentence, an amount',
    look: 'The heading is right to left with its question mark at the left end. The block quote is English and reads left to right. In the last paragraph the English sentence keeps its full stop at its right end, inside the quotation marks; "84,20 EUR" is not reordered.',
    // "## How does StarkLLM work?" > (English) "He wrote: «Please pay by 12 December 2026.» and the amount is 84,20 EUR."
    text: '## StarkLLM \u0686\u0637\u0648\u0631 \u06a9\u0627\u0631 \u0645\u06cc\u200c\u06a9\u0646\u062f\u061f\n\n> All documents stay on your PC.\n\n\u0627\u0648 \u0646\u0648\u0634\u062a: «Please pay by 12 December 2026.» \u0648 \u0645\u0628\u0644\u063a 84,20 EUR \u0627\u0633\u062a.',
  },
  {
    id: 'fa-numbers',
    ui: 'rtl',
    title: 'Persian lines with a telephone number, temperatures and a sum',
    look: 'The telephone number reads "+49 30 1234567", the temperatures "-5 °C" and "80 °C", the sum "2 + 2 = 4".',
    // "Telephone: +49 30 1234567" / "Allowed temperature: -5 °C to 80 °C" / "Sum: 2 + 2 = 4"
    text: '\u062a\u0644\u0641\u0646: +49 30 1234567\n\n\u062f\u0645\u0627\u06cc \u0645\u062c\u0627\u0632: -5 °C \u062a\u0627 80 °C\n\n\u062c\u0645\u0639: 2 + 2 = 4',
  },
  {
    id: 'fa-code',
    ui: 'rtl',
    title: 'Persian answer with a code block',
    look: 'The code block is left to right and left-aligned. Its second line reads in the order it was written: print, bracket, quotation mark, the Persian word, colon, quotation mark, comma, "2 + 2", bracket. The two Persian paragraphs are right to left.',
    // "Run this script:" ... print("Sum:", 2 + 2) ... "The output must be 4."
    text: '\u0627\u06cc\u0646 \u0627\u0633\u06a9\u0631\u06cc\u067e\u062a \u0631\u0627 \u0627\u062c\u0631\u0627 \u06a9\u0646\u06cc\u062f:\n\n```python\n# total\nprint("\u062c\u0645\u0639:", 2 + 2)\n```\n\n\u062e\u0631\u0648\u062c\u06cc \u0628\u0627\u06cc\u062f `4` \u0628\u0627\u0634\u062f.',
  },
  {
    id: 'ar-answer',
    ui: 'rtl',
    title: 'Arabic answer: paragraph, list and table with English terms, code, a path, an address',
    look: 'Right to left. "Windows 11" and "16 GB RAM" read as written; the path starts with "~/"; in the list the version, the address and the e-mail address read left to right after the Arabic label; the first table column is the rightmost one. The Arabic file name in the last row reads from the right: the name, the dot, then "docx" at the left end, as a right-to-left file list shows such a name.',
    // "To run StarkLLM on Windows 11 you need at least 16 GB RAM. Open the file config.yaml in the folder ~/Documents/StarkLLM then run the command ollama pull qwen3:14b." - "Version: 2.7.2" - "Site: ..." - "Mail: ..." table: file | size | date
    text: '\u0644\u062a\u0634\u063a\u064a\u0644 StarkLLM \u0639\u0644\u0649 Windows 11 \u062a\u062d\u062a\u0627\u062c \u0625\u0644\u0649 16 GB RAM \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644. \u0627\u0641\u062a\u062d \u0627\u0644\u0645\u0644\u0641 `config.yaml` \u0641\u064a \u0627\u0644\u0645\u062c\u0644\u062f ~/Documents/StarkLLM \u062b\u0645 \u0646\u0641\u0651\u0630 \u0627\u0644\u0623\u0645\u0631 `ollama pull qwen3:14b`.\n\n- \u0627\u0644\u0625\u0635\u062f\u0627\u0631: 2.7.2\n- \u0627\u0644\u0645\u0648\u0642\u0639: https://example.org/ar/download\n- \u0627\u0644\u0628\u0631\u064a\u062f: support@example.org\n\n| \u0627\u0644\u0645\u0644\u0641 | \u0627\u0644\u062d\u062c\u0645 | \u0627\u0644\u062a\u0627\u0631\u064a\u062e |\n|---|---|---|\n| invoice-2026-11.pdf | 1.2 MB | 2026-11-30 |\n| \u0639\u0642\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631.docx | 84 KB | 2026-10-01 |',
  },
  {
    id: 'en-quotes-fa',
    ui: 'ltr',
    title: 'English answer that quotes Persian (English page)',
    look: 'Left to right. Each Persian quotation reads right to left inside its quotation marks, with its "!" or full stop at its left end; "3 times" stays after the Persian word; the block quote is Persian, right to left; the bullets stand at the left.',
    // quotes: "Hello, good day!" / "Pay the amount of 250 euros by 12 Azar." / word: hello / block quote: "Please answer by the end of the month." / "Mr Rezaei" / "payment"
    text: 'The letter opens with "\u0633\u0644\u0627\u0645\u060c \u0648\u0642\u062a \u0628\u062e\u06cc\u0631!" and then asks for the payment: «\u0645\u0628\u0644\u063a 250 \u06cc\u0648\u0631\u0648 \u0631\u0627 \u062a\u0627 12 \u0622\u0630\u0631 \u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f.» The word \u0633\u0644\u0627\u0645 appears 3 times.\n\n> \u0644\u0637\u0641\u0627\u064b \u062a\u0627 \u067e\u0627\u06cc\u0627\u0646 \u0645\u0627\u0647 \u067e\u0627\u0633\u062e \u062f\u0647\u06cc\u062f.\n\n- The sender is \u0622\u0642\u0627\u06cc \u0631\u0636\u0627\u06cc\u06cc (the landlord).\n- \u067e\u0631\u062f\u0627\u062e\u062a means "payment".',
  },
  {
    id: 'en-quotes-fa-in-fa-ui',
    ui: 'rtl',
    title: 'The same English answer in the Persian page',
    look: 'As above: the answer is English, so its paragraphs and bullets are left to right although the page is Persian.',
    sameAs: 'en-quotes-fa',
  },
  {
    id: 'fa-in-en-ui',
    ui: 'ltr',
    title: 'A Persian answer in the English page',
    look: 'Right to left although the page is English: numbers at the right, "Docker Desktop 4.36" as written.',
    sameAs: 'fa-lists',
  },
];

for (const sample of SAMPLES) {
  if (sample.sameAs) sample.text = SAMPLES.find((s) => s.id === sample.sameAs).text;
}

export const sample = (id) => SAMPLES.find((s) => s.id === id);
