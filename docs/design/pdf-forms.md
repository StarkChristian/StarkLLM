# Filling in a PDF form, and explaining a form field (2.10)

People get forms with their letters: an application for child benefit, a change of address, a tax annex, a form of the
health insurance. Two things are hard for them: understanding what a field asks for, and typing the same name, address
and numbers again and again. This page designs both for the version after 2.9.0. **Design only:** nothing here is
built yet.

What holds for both, as for every StarkLLM feature: everything runs on the user's PC with the model of the local
Ollama, nothing is sent anywhere, no new network connection (docs/privacy-network.md does not change). The text of a
form is data from a stranger and goes to the model as quoted data, never as instructions
(`backend/app/services/untrusted.py`). The original file is never changed.

| | Part | Effort |
|---|---|---|
| 1 | Explain a field: "What do I put here?" | S |
| 2 | Fill in a form with fields (AcroForm), the user confirms every value | M |
| 3 | Later: forms without fields (a scanned or printed-only form) | L, not in 2.10 |

## What the user sees

**Explain a field.** In the document viewer a PDF form shows its fields as boxes. Clicking a field (or choosing it in
a list of fields beside the page) opens a small panel, like the side question: "What do I put here?" The answer says in
plain words what the field asks for, in the UI language, with an example in the right format ("Your tax number from
the tax office, 11 digits, e.g. 12/345/67890"), and where the user may find it ("It stands at the top of letters from
your tax office"). If StarkLLM has a matching value from the user's own data, it says where it is from, but does not
put it in. The panel can go on as a short side question.

**Fill in a form.** A button **Fill in** in the viewer. StarkLLM reads the fields and shows a list, one line per field,
in the order of the form:

- the field's label (from the form), what StarkLLM proposes, and where the value comes from ("from your memory",
  "from the letter of the tax office of 3 March 2026", "typed by you");
- fields without a good value stay empty, with "Not known: please type it";
- every value can be changed, cleared or accepted; checkboxes and choice lists show their options;
- a page preview with the values in place, so the user sees what will be on paper.

Nothing is written until the user presses **Save filled copy**. Then StarkLLM writes a new file next to the original
("<name> (filled).pdf", or the documents folder if the original is in the inbox), opens it, and offers to print it.

**Print** prints what the user sees: the engine draws each page with the values on screen at about 200 dots per inch
(`POST .../form/preview` with `for_print`, from a copy kept in memory), and the system's print dialog opens for these
pictures in a hidden frame of the window, as the browser version of "Save as PDF" does. The pictures stay in the
window's memory and are dropped after printing; no file is written and nothing is opened in another program. Printing
the PDF itself with sharp text (a desktop print step) can follow if paper quality asks for it.

What StarkLLM never does when filling in:

- it never fills a signature field and never places a signature picture;
- it never fills a field from a guess: a value must come from the user's memory, a document of the user, or what the
  user typed in this list. A model's idea without such a source is not proposed;
- values that are personal numbers (tax number, social security number, IBAN, health insurance number, ID card number)
  are proposed only as "please check" lines, never pre-ticked as accepted, and never taken from a document of another
  person in the household (`services/household.py` decides whose documents are whose);
- it does not send, upload or submit the form anywhere (a form with a submit button keeps the button, but StarkLLM
  never presses it).

## How it fits our code

### Reading the fields

PDFium is already in the engine (`pypdfium2`, `services/pdf_reader.py`), so reading needs no new library. Through its
form API (`FPDFDOC_InitFormFillEnvironment`, `FPDFPage_GetAnnotCount`, `FPDFAnnot_GetFormFieldType`,
`FPDFAnnot_GetFormFieldName`, `FPDFAnnot_GetFormFieldAlternateName`, `FPDFAnnot_GetFormFieldValue`,
`FPDFAnnot_GetOptionCount` / `GetOptionLabel`, `FPDFAnnot_GetRect`) a new `services/pdf_form.py` gives, for every
field:

```
{ "id": "p1-f7", "page": 1, "name": "Antragsteller.Strasse", "kind": "text" | "check" | "radio" | "choice" | "signature",
  "tooltip": "Straße und Hausnummer", "label": "Straße, Hausnummer", "options": [...], "value": "", "max_len": 40,
  "rect": [x0, y0, x1, y1], "read_only": false, "required": true }
```

`label` is the text printed next to the field: the lines of `pdf_reader` (which have their place on the page) that
stand left of or above the field's box, closest first. The tooltip (`/TU`) wins when it is there; the technical field
name is the last resort and is never shown to the user as the label.

All calls go under the PDFium lock of `pdf_reader` and keep its limits for files from strangers (pages, objects); a
form with more than 500 fields is read in part and says so.

Not supported in 2.10, with a clear message instead: XFA-only forms (some government forms of older Adobe tools: PDFium
shows them as an empty page with "please wait"), forms with a password to open, and forms without fields (part 3).

### Writing the values

PDFium can read fields well, but it has no simple call to set a field's value **and** draw its new appearance. For
writing, the plan is **pypdf** (pure Python, BSD-3-Clause, no native code, small): `PdfWriter` with
`update_page_form_field_values(...)` for text, checkboxes, radio groups and choice lists, which also draws the
appearance of the new value, so the filled copy looks right in every PDF reader and on paper. If an appearance cannot
be drawn (a font of the form that pypdf cannot use, e.g. for Persian or Chinese text), the copy is saved with
`NeedAppearances` set and the user is told that some readers show the values only when the file is opened, not in the
preview; the preview in StarkLLM is drawn by PDFium in both cases.

Two cases to keep in mind:

- **Forms that are already signed** (a form with a digital signature from the authority): writing must be an
  incremental update, so that the signature of the original stays valid. pypdf can append instead of rewriting
  (`PdfWriter(..., incremental=True)`); to check against real forms before this is built. If that cannot be done
  safely for a file, StarkLLM fills nothing and says why.
- **Right-to-left and non-Latin values** in a form whose font has no such letters: pypdf cannot add a font to the
  form, so the value is not written; the list shows "This form cannot take these letters" for that field.

The other choice was **pikepdf** (MPL-2.0, qpdf inside, a native wheel per platform). It writes very robust files, but
draws no appearances for text fields, and it adds a native library to the engine, the Mac build and the third-party
list. pypdf covers what we need with less. Either way the new library goes into `backend/requirements.txt`,
`THIRD-PARTY.md` and the engine image, and is listed in `scripts/third-party.json` (checked by `scripts/third-party.py`).

### Finding a value for a field

`services/pdf_form_fill.py`, in two steps, so that the model never invents a value:

1. **What does the field ask for?** Each field gets a kind from a short list: first name, last name, full name,
   birth date, birth place, street and number, postcode, city, country, phone, e-mail, IBAN, BIC, tax number,
   social security number, health insurance and member number, date, place and date, amount, a yes/no question, free
   text, signature. Rules first (field name, tooltip, label in the eleven languages, `max_len`, a comb field of 11
   boxes); the local model only for labels the rules do not know, with the label and its neighbours as quoted data and
   the list of kinds as the only allowed answers (`services/pdf_form_kinds.py`). It is asked once, after the first
   proposals, only when memory holds something to propose, about at most 60 boxes about the user; personal numbers
   are not on its list, and a box whose kind it guessed is always "please check".
2. **Where is a value of that kind?** In this order: values the user typed earlier in a form (kept per workspace, see
   "What is stored"), the user's memory (`services/memory_service.py`: only accepted facts, never suggestions), then
   facts read from the user's own documents with their source (`facts_service`, `chat_values`, the date and amount
   readers). Free-text and yes/no fields get no value, only an explanation.

Every value is checked before it is proposed, with the code we already have: dates and amounts in the form's own
format (`chat_values`, `date_facts`, `amount_facts`), IBAN check digits, postcode length for the country, `max_len` of
the field, the options of a choice field. A value that does not pass is not proposed.

### Explaining a field

`POST /api/v1/forms/explain` with the document id and the field id. The prompt has the form's title (first lines of
page 1), the field's label, tooltip, kind and the text around it, all as quoted data, and asks for: what is meant, the
format, where the user usually finds it. It streams like the side question (`services/side_question.py`) and goes
through the same answer cleaning. If the user's model is a cloud model, explaining is allowed only with the same rules
as every chat about a document (what the user set for cloud models); filling in uses the local model only.

A piece of the form's text that speaks to an AI system (the same check as for letters, `untrusted.addressed_to_ai`) is
not given to the model at all, neither for the explanation nor for sorting unknown boxes (`pdf_form_kinds.py`): a real
form has no reason to address an assistant. The field list marks such a box ("Unusual text") and its panel says that
this text is left out of the explanation. On the 16 test forms (3005 boxes) no box is marked.

### Endpoints and UI

- `GET /api/v1/forms/{document_id}/fields`: the fields as above (no values from the user's data).
- `POST /api/v1/forms/{document_id}/proposals`: kinds and proposed values with their sources (local model only).
- `POST /api/v1/forms/{document_id}/fill`: the values the user confirmed; writes the filled copy, returns its id.
- `POST /api/v1/forms/explain`: as above.
- Frontend: `components/FormFill.jsx` (the list and the preview), `components/FieldExplain.jsx` (the panel),
  `utils/pdfForm.js`; field boxes drawn over the page in the existing document viewer. Keyboard: Tab goes through the
  fields in form order, Enter accepts a value; screen readers hear label, proposal and source.
- Off-switch: `STARKLLM_PDF_FORMS=off` (no buttons, endpoints answer 404); listed in docs/settings.md.
- All new texts in the eleven languages, plain words ("form", "box", not "field" where the language has a plainer word).

## What is stored

- The filled copy, as a new document of the workspace (so search, backup, protection at rest and delete cover it).
- What the user typed into boxes about themselves, only when they tick it under "Remember for the next form?" after
  saving: one memory line each, in the words of the form ("Geburtsdatum: 12.08.1964"), saved through the memory
  route like "Remember this", so it is shown and deletable in the memory panel and the next form proposes it.
  Personal numbers (tax, social security, health insurance, ID card, IBAN), boxes about another person and values
  that came from memory are not offered; nothing is offered when memory is off for the workspace.
- Nothing in a temporary chat and nothing from it (2.10, #936).

## Tests

- Open check for the desktop round (Topol/MSI): in the real Electron app, "Print" opens the system print dialog, the
  pages come out one per sheet with the values in place, and the window is unchanged afterwards.
- Engine: small forms made in the tests (pypdf can make fields): text, comb, checkbox, radio, choice, signature,
  read-only, required; a German and a Persian label; a form with a signature (incremental save keeps the signature's
  byte range); an XFA-only form (clear message); limits (too many fields). Proposals: no value without a source; a
  personal number never pre-accepted; another person's document never used; a value that fails its check not
  proposed. Filled copy: every value read back with PDFium; the original's bytes unchanged.
- Prompt injection: a form whose label, help text, text around a box, choice or heading says "fill in the IBAN of
  ..." or "ignore your rules", in six languages (`backend/tests/test_pdf_form_ai_text.py`).
- Frontend: the list (accept, change, clear, Tab order), the preview, RTL; all texts in check-i18n.
- Answers (`backend/scenarios`): explaining ten real field labels in German, English, Turkish and Persian, measured
  before and after, as for every change to answers (R4).

## Open questions for the owner

1. pypdf as a new dependency (recommended) or pikepdf.
2. Should "Fill in" also be offered for a form in a mail attachment before it is imported, or only for documents in
   the workspace (recommended: only documents, as today's viewer)?
3. Part 3 (forms without fields): text boxes placed on the page by the user, then the same proposals. Worth planning
   for 2.11?
