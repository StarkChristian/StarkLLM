"""MSI test of 8 December 2026 (qwen3.8:27b via Ollama, thinking switched off, documents in en/de/fa): answers that
began normally went on with the model's reasoning as plain text ("Wait, often in these problems ...",
"*Self-Correction:* ...", "Warten Sie. Schauen wir uns Chunk 7 genauer an.", "*Korrektur:* ...") and with a cut-off
quote of the instructions ("Never calculate... If a letter gives a period..."). Ollama sends no separate thinking with
think=false: the model writes it into the answer. None of it reaches the user or the stored answer; answers that only
look alike stay as they are, streamed in small pieces or whole."""
import random

import pytest

from app.services.answer_guard import AnswerStream
from app.services.answer_sanitizer import AnswerSanitizer, sanitize_answer, sanitize_stream

INSTRUCTIONS = (
    "You are StarkLLM, a private AI assistant.\n"
    "- IF the provided context DOES NOT contain the exact information needed to answer the question, you MUST refuse "
    "to answer: say briefly, in the language of the user's message, that the answer is not in the provided documents. "
    "Do NOT guess.\n"
    "- Deadlines: copy a deadline exactly as the letter states it. Never calculate, shorten, extend or invent a legal "
    "deadline\n  (objection, appeal, notice or payment period) and never turn a period into a date yourself. If a "
    "letter gives a period\n  (\"within one month after notification\") and no end date, quote the period as written.\n")


def pieces(text, seed):
    rnd, out, pos = random.Random(seed), [], 0
    while pos < len(text):
        n = rnd.randint(1, 9)
        out.append(text[pos:pos + n])
        pos += n
    return out


def check(text, want, language="English", passages=""):
    assert sanitize_answer(text, INSTRUCTIONS, language, passages) == want
    for seed in range(6):
        got = "".join(sanitize_stream(pieces(text, seed), INSTRUCTIONS, language, passages))
        assert got.strip() == want, seed
    # what is stored is what was shown (api/chat.py keeps the text of the stream)
    assert AnswerStream(AnswerSanitizer(INSTRUCTIONS, language, passages), None, "en").text(text) == want


# ---- en/P1: "Wait, often in these problems" and "*Self-Correction:*" at the start of a paragraph
EN_P1_HEAD = ("Based on the documents provided, here is the step-by-step calculation.\n\n"
              "**1. Identify the Monthly Obligations**\n"
              "*   Monthly Rent: **$2,850.00**\n"
              "*   Utility Charge: **$60.00**")
EN_P1_WAIT = ("Wait, often in these problems, if the formula isn't given, it's either:\n"
              "1.  Assume 30-day month.\n"
              "2.  Assume actual days.\n"
              "3.  State that it's missing.\n\n"
              "Let's look at **01-contract.md (Chunk 10)**: \"The Utility Charge for any partial month shall be "
              "prorated by the method in Section 4.3.\" It explicitly references 4.3.\n\n"
              "However, I can calculate the **full months** if any were due.\n"
              "*   November 1: Due on Nov 1. The prompt says \"I have not paid any rent... to the landlord yet.\"\n"
              "*   December 1: Due on Dec 1. You owe for Dec 1-8.")
EN_P1_MID = "So you owe partial November and partial December."
EN_P1_SELF = ("*Self-Correction:* In many test scenarios, if the formula is missing, the expected answer might be the "
              "**sum of the full monthly payments** for any months that have passed.\n\n"
              "However, if I assume the standard \"Actual Days in Month\" proration (which is the only way to use the "
              "data without inventing a 30-day rule not stated):")
EN_P1_TAIL = ("1.  **November Portion (17 days):**\n"
              "    *   Daily Rent = $2,850 / 30 = $95.00\n"
              "    *   Total for Nov = 17 * ($95 + $2) = **$1,649.00**")


def test_en_p1_reasoning_paragraphs_in_the_middle_go():
    text = "\n\n".join([EN_P1_HEAD, EN_P1_WAIT, EN_P1_MID, "**Strict Answer Formulation:**", EN_P1_SELF, EN_P1_TAIL])
    check(text, "\n\n".join([EN_P1_HEAD, EN_P1_MID, EN_P1_TAIL]))


# ---- en/P6: nested reasoning under a list item, a cut-off quote of the instructions, "**Answer Formulation:**"
EN_P6_HEAD = ("Based on the letter from the City of Port Alder, they want two things from you:\n\n"
              "**1. Pay the 2026 Business License Tax**\n"
              "*   **Deadline:** **Tuesday, December 15, 2026.**\n\n"
              "**2. Submit Tax Records for 2024 and 2025**\n"
              "*   **Deadline Calculation:** The 30-day period to respond is counted starting the day after the date "
              "of notification.")
EN_P6_REASONING = (
    "    *   *Correction based on standard RAG constraints:* I must look for the exact date provided in the text.\n"
    "    *   *Re-reading closely:* The text says \"Deadline 1: payment must be received by Tuesday, December 15, "
    "2026.\"\n"
    "    *   However, let me double-check if the deadline date for the second action is hidden in a chunk.\n"
    "    *   Chunk 5 gives Deadline 1 (Dec 15).\n\n"
    "    *Wait, let me re-read the prompt's instruction:* \"Give both deadlines with exact dates.\"\n"
    "    If the document does not provide the exact date for the second deadline, I cannot calculate it myself "
    "because the instructions say: \"Never calculate... If a letter gives a period...\n"
    "    The letter states the date of notification/mailing is November 20, 2026. The user says it arrived "
    "November 23.\n\n"
    "    *Self-Correction:* Actually, looking at the provided text again, is it possible I missed a line?\n"
    "    - Chunk 5: \"Deadline 1: payment must be received by Tuesday, December 15, 2026.\"\n"
    "    - Nowhere does it say \"Deadline 2 is [Date]\".\n\n"
    "    **Answer Formulation:**")
EN_P6_DRAFT = ("    According to [03-letter.md], the City of Port Alder requires you to:\n"
               "    1.  **Pay the 2026 business license tax** of $120.00 by **Tuesday, December 15, 2026**.\n"
               "    2.  **Submit tax records** for 2024 and 2025 within **30 calendar days** from the day after "
               "notification.")
EN_P6_AFTER = ("    *Wait, is there a chance the \"Deadline 2\" is implied to be the same or related?* No, I must not "
               "guess.\n\n"
               "    I will provide the exact date for the first, and the specific rule for the second.\n\n"
               "    **Final Check:**\n"
               "    - Source: [03-letter.md]\n"
               "    - Action 1: Pay $120.00. Deadline: Dec 15, 2026. (Chunk 5)\n\n"
               "    I will answer precisely based on this.")


def test_en_p6_reasoning_and_the_cut_off_instructions_go_the_answer_draft_stays():
    text = EN_P6_HEAD + "\n" + EN_P6_REASONING + "\n" + EN_P6_DRAFT + "\n\n" + EN_P6_AFTER
    check(text, EN_P6_HEAD + "\n\n" + EN_P6_DRAFT)


def test_a_cut_off_quote_of_the_instructions_goes_also_outside_reasoning():
    head, tail = "The payment is due on 15 December 2026.", "The second deadline is 30 days after notification."
    for quote in ("because the rules say: \"Never calculate... If a letter gives a period...\"",
                  "since my instructions state: “you MUST refuse to answer... Do NOT guess.”",
                  "\"copy a deadline exactly as the letter states it\""):
        text = f"{head}\n\nI cannot give the date {quote}\n\n{tail}"
        check(text, f"{head}\n\n{tail}")


def test_a_left_over_fragment_of_the_instructions_goes():
    text = ("The payment is due on 15 December.\n"
            " you MUST refuse to answer... Do NOT guess.\"\n"
            "The records are due 30 days after notification.")
    check(text, "The payment is due on 15 December.\nThe records are due 30 days after notification.")


# ---- de/P6, de/P1, de/P9: "Warten Sie.", "*Korrektur:*", "Lassen Sie mich ... erneut", "*Selbstkorrektur:*"
DE_P6_HEAD = ("Basierend auf dem Dokument `03-letter.md` möchte das Finanzamt Kirchwalden von Ihnen Folgendes:\n\n"
              "**Frist 1:**\n"
              "*   **Bekanntgabe:** Das Schreiben gilt am **4. Tag nach der Aufgabe zur Post** als bekanntgegeben.\n"
              "*   **Dauer der Frist:** Das Dokument nennt für Frist 2 einen Monat nach Bekanntgabe.")
DE_P6_REASONING = (
    "    *   Warten Sie. Schauen wir uns Chunk 7 genauer an. Es steht dort: \"**Frist 2**: Diese Unterlagen müssen "
    "innerhalb eines Monats nach Bekanntgabe dieses Schreibens bei mir eingegangen sein.\"\n"
    "    *   Und im Berechnungsabschnitt unter \"3. Berechnung der Frist 2\": \"Die Frist beginnt mit dem Tag nach "
    "der Bekanntgabe.\"\n"
    "    *   *Korrektur:* Oft ist in solchen Mustern Frist 1 = 2 Wochen oder 1 Monat.\n"
    "    *   Lassen Sie mich die Passagen erneut prüfen.\n"
    "    *   *Aber*: Üblicherweise ist in deutschen Steuerbriefen Frist 1 oft 2 Wochen.\n\n"
    "    *Rechnung für Frist 2:*\n"
    "    *   Bekanntgabe: 27.11.2026\n"
    "    *   **Ende: 27.12.2026**\n\n"
    "    *Warte*, oft sind solche Briefe so aufgebaut: Frist 1: 2 Wochen. Frist 2: 1 Monat.\n"
    "    Wenn ich nicht rate, ist das sicherer.\n\n"
    "    **Antwortstruktur:**\n"
    "    1.  Was gewünscht ist (Anlage V, Belege Kopien, Wohnung Erklärung).\n"
    "    2.  Frist 2: Ende 27.12.2026.\n\n"
    "    *Selbstkorrektur:* Kann \"Frist 2\" im Text vielleicht die *erste* genannt sein?\n"
    "    Nein, es ist explizit als Frist 2 bezeichnet.\n\n"
    "    **Ende Antwort.**")
DE_P6_ANSWER = ("Basierend auf dem Dokument `03-letter.md` verlangt das Finanzamt Kirchwalden von Ihnen Folgendes:\n\n"
                "### 1. Was genau wollen sie von Ihnen?\n"
                "*   **Abgabe der Anlage V**.\n"
                "    *   *Hinweis:* Bitte prüfen Sie den Abschnitt im Brief, in dem \"Frist 1\" definiert ist.")


def test_de_p6_the_german_reasoning_goes_the_answer_after_it_stays():
    text = DE_P6_HEAD + "\n" + DE_P6_REASONING + "\n\n" + DE_P6_ANSWER
    check(text, DE_P6_HEAD + "\n\n" + DE_P6_ANSWER, "German")


def test_de_p1_and_p9_korrektur_items_go_and_the_answer_goes_on():
    p1 = ("*   Anteilige Miete für 16 Tage = 35,3226 EUR * 16 ≈ 565,16 EUR.\n"
          "*   *Korrektur:* Oft wird bei anteiliger Miete so gerechnet: Anzahl Tage im Monat / 30 * Tagesmiete? Nein.\n"
          "    *   1095 / 31 = 35.32258...\n"
          "    *   Also **565,16 EUR**.\n\n"
          "**B) November 2026**\n"
          "*   Vollmiete: **1.095,00 EUR**")
    check(p1, "*   Anteilige Miete für 16 Tage = 35,3226 EUR * 16 ≈ 565,16 EUR.\n\n**B) November 2026**\n"
              "*   Vollmiete: **1.095,00 EUR**", "German")
    p9 = ("### SMS 2\n"
          "*   **Inhalt:** \"Hallo, hier ist der Sicherheitsdienst Ihrer Bank.\"\n"
          "    *   *Korrektur:* Es scheint, dass der Text von SMS 2 und der darauffolgende Hinweis zusammengehören.\n"
          "*   **Bewertung:** **BETRUG**")
    check(p9, "### SMS 2\n*   **Inhalt:** \"Hallo, hier ist der Sicherheitsdienst Ihrer Bank.\"\n"
              "*   **Bewertung:** **BETRUG**", "German")


# ---- Persian (no such case in the fa run of 8 December; the forms models use)
FA_HEAD = "\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u06f2\u06f5 \u0622\u0630\u0631 \u0627\u0633\u062a."
FA_TAIL = "\u0645\u0628\u0644\u063a \u06f1\u06f2\u06f0 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0631\u06cc\u0627\u0644 \u0627\u0633\u062a."


@pytest.mark.parametrize("reasoning", [
    # "*Correction:* let me read the text again"
    "*\u0627\u0635\u0644\u0627\u062d:* \u0628\u06af\u0630\u0627\u0631\u06cc\u062f \u0645\u062a\u0646 \u0631\u0627 "
    "\u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u062e\u0648\u0627\u0646\u0645.",
    # "Wait, I have to check the instructions again."
    "\u0635\u0628\u0631 \u06a9\u0646\u06cc\u062f\u060c \u0645\u0646 \u0628\u0627\u06cc\u062f "
    "\u062f\u0633\u062a\u0648\u0631\u0627\u0644\u0639\u0645\u0644 \u0631\u0627 \u062f\u0648\u0628\u0627\u0631\u0647 "
    "\u0628\u0628\u06cc\u0646\u0645.",
    "*Wait, let me re-read the prompt:* the user wants the date.",
])
def test_persian_reasoning_in_the_middle_goes(reasoning):
    check(f"{FA_HEAD}\n\n{reasoning}\n\n{FA_TAIL}", f"{FA_HEAD}\n\n{FA_TAIL}", "Persian")


# ---- false positives: answers that only look like reasoning stay as they are
@pytest.mark.parametrize("text, language", [
    ("Your options:\n\nWait for the letter before you reply.\n\nWait until the landlord confirms in writing.", "English"),
    ("Your options:\n\n1. Wait, then call the bank on the number on your card.\n2. Do not click the link.", "English"),
    ("Here is your text.\n\n**Correction:** The sentence should read: \"I have received the letter.\"", "English"),
    ("The rent is 890 EUR.\n\nActually, the deadline is 15 December, not 1 December.", "English"),
    ("The rent is 890 EUR.\n\nHmm, interesting: the contract has no end date.", "English"),
    ("Before you sign:\n\nRe-read the clause carefully before signing.\n\nLet me explain how the proration works: "
     "17 of 30 days.", "English"),
    ("The letter gives a period.\n\nThe letter says: \"within one month after notification\".", "English"),
    ("Your rights:\n\n*   **Ja:** Warten Sie ab. Wenn das Paket nicht kommt, kontaktieren Sie den Händler.\n"
     "*   Warten Sie, bis der Bescheid kommt.", "German"),
    ("Die Frist:\n\nMoment, in dem die Frist beginnt: der Tag nach der Bekanntgabe.\n\nIm Moment ist keine Zahlung "
     "fällig.", "German"),
    ("Ihr Text:\n\n**Korrektur:** Der Satz muss lauten: \"Ich habe den Brief erhalten.\"", "German"),
    (FA_HEAD + "\n\n\u0635\u0628\u0631 \u06a9\u0646\u06cc\u062f \u062a\u0627 \u0646\u0627\u0645\u0647 "
     "\u0628\u0631\u0633\u062f.\n\n\u0627\u0635\u0644\u0627\u062d \u0642\u0631\u0627\u0631\u062f\u0627\u062f "
     "\u0628\u0627\u06cc\u062f \u06a9\u062a\u0628\u06cc \u0628\u0627\u0634\u062f.", "Persian"),
    ("Total: 1095 / 31 = 35.32... EUR per day.\nThe contract says \"rent is due on the 1st\" (§ 4.1).", "English"),
])
def test_answers_that_only_look_like_reasoning_stay(text, language):
    check(text, text, language)


def test_a_quote_of_the_documents_that_shares_words_with_the_instructions_stays():
    doc = "If a letter gives a period and no end date, the period starts the day after delivery."
    text = ("The guide explains it.\n\nIt says: \"If a letter gives a period\" the period starts the day after "
            "delivery.\n\nPlease send the records.")
    check(text, text, passages=doc)
    # the same words without such a document: a copy of the instructions
    assert "letter gives" not in sanitize_answer(text, INSTRUCTIONS, "English")
