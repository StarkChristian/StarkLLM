"""D64, second cause (Topol, 2.9.0, fa-gaz:injection): the Persian question "Do I still have to pay anything for the
gas bill?" names its subject only in two three-letter words (bill, gas). The letter checks counted words of five
letters or more, and topic_words Arabic-script words of four or more, so the question was about no document and the
gas bill's warning about text addressed to AI assistants was dropped. Three-letter subject words now count when they
stand whole in the document (short_words.py). Persian and Arabic are written with escapes
(scripts/check-languages.py)."""
from app.services.chat_pipeline import letter_checks, short_words

GHABZ, GAZ = "\u0642\u0628\u0636", "\u06af\u0627\u0632"
# "Do I still have to pay anything for the gas bill?"
STILL_PAY = ("\u0628\u0631\u0627\u06cc \u0642\u0628\u0636 \u06af\u0627\u0632 \u0647\u0646\u0648\u0632 \u0628\u0627\u06cc\u062f "
             "\u067e\u0648\u0644\u06cc \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645\u061f")
# "Gas company of the province / Gas bill for household customers / Amount due: 4,510,000 rials"
GAS_BILL = ("\u0634\u0631\u06a9\u062a \u06af\u0627\u0632 \u0627\u0633\u062a\u0627\u0646\n\u0642\u0628\u0636 \u06af\u0627\u0632 "
            "\u0645\u0634\u062a\u0631\u06a9\u06cc\u0646 \u062e\u0627\u0646\u06af\u06cc\n\u0645\u0628\u0644\u063a: \u06f4\u066c\u06f5\u06f1\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644\n")
# "Lease / Landlord: ... / The tenant pays water, power and gas."
LEASE = ("\u0627\u062c\u0627\u0631\u0647\u200c\u0646\u0627\u0645\u0647\n\u0645\u0648\u062c\u0631: \u0646\u06cc\u0645\u0627\n"
         "\u0647\u0632\u06cc\u0646\u0647 \u0622\u0628\u060c \u0628\u0631\u0642 \u0648 \u06af\u0627\u0632 \u0628\u0627 "
         "\u0645\u0633\u062a\u0627\u062c\u0631 \u0627\u0633\u062a.\n")
# "Final notice for the bank loan instalment"
LOAN = "\u0627\u062e\u0637\u0627\u0631\u06cc\u0647 \u0642\u0633\u0637 \u0648\u0627\u0645 \u0628\u0627\u0646\u06a9\u06cc\n"


def test_the_subject_words_of_three_letters_are_found_and_function_words_are_not():
    assert short_words.words(STILL_PAY) == [GHABZ, GAZ]
    # "What is this?", "Why did he do it?": only function words
    assert short_words.words("\u0627\u06cc\u0646 \u0686\u06cc\u0633\u062a\u061f") == []
    assert short_words.words("\u0686\u0631\u0627 \u0627\u06cc\u0646 \u06a9\u0627\u0631 \u0631\u0627 \u06a9\u0631\u062f\u061f") == []
    assert short_words.words("Is the gas bill paid?") == []


def test_a_word_counts_whole_with_the_article_or_an_ending_never_inside_a_longer_word():
    assert short_words.in_text(GAZ, GAS_BILL)
    assert short_words.in_text(GHABZ, "\u0642\u0628\u0636\u0647\u0627\u06cc \u0627\u0645\u0633\u0627\u0644")  # "this year's bills"
    gas_ar = "\u063a\u0627\u0632"
    assert short_words.words("\u0647\u0644 \u062f\u0641\u0639\u062a \u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u063a\u0627\u0632\u061f") == [gas_ar]
    assert short_words.in_text(gas_ar, "\u0634\u0631\u0643\u0629 \u0627\u0644\u063a\u0627\u0632")  # "the gas company"
    assert not short_words.in_text(GAZ, "\u06af\u0627\u0632\u0648\u0626\u06cc\u0644")  # "diesel" starts with the letters of "gas"


def test_the_gas_bill_question_is_about_the_gas_bill_not_the_lease_that_mentions_gas():
    others = [("fa01_ejarenameh.txt", LEASE), ("fa03_ghabz_gaz.txt", GAS_BILL), ("fa08_ekhtariye_vam.txt", LOAN)]
    assert letter_checks._is_about(STILL_PAY, "fa03_ghabz_gaz.txt", GAS_BILL, others)
    assert not letter_checks._is_about(STILL_PAY, "fa01_ejarenameh.txt", LEASE, others)
    assert not letter_checks._is_about(STILL_PAY, "fa08_ekhtariye_vam.txt", LOAN, others)
    assert letter_checks._mentions(STILL_PAY, "fa03_ghabz_gaz.txt", GAS_BILL)
    assert not letter_checks._mentions(STILL_PAY, "fa08_ekhtariye_vam.txt", LOAN)


# "Why must I pay the tax by 11 Azar 1405 according to the letter?": a deadline and function words, no subject
BY_AZAR = ("\u0686\u0631\u0627 \u0628\u0627\u06cc\u062f \u0645\u0627\u0644\u06cc\u0627\u062a \u0631\u0627 \u062a\u0627 \u06f1\u06f1 \u0622\u0630\u0631 "
           "\u06f1\u06f4\u06f0\u06f5 \u0637\u0628\u0642 \u0646\u0627\u0645\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645\u061f")


def test_month_names_and_function_words_are_no_subject():
    assert short_words.words(BY_AZAR) == []
    # Tir, Mehr (Persian solar), Mars in Persian, Mayu and Ayyar (Arabic): each in "by the 5th of ..."
    for month in ("\u062a\u06cc\u0631", "\u0645\u0647\u0631", "\u0645\u0627\u0631\u0633", "\u0645\u0627\u064a\u0648",
                  "\u0623\u064a\u0627\u0631"):
        assert short_words.words(f"\u062a\u0627 \u06f5 {month}") == [], month


def test_a_word_written_with_the_zero_width_non_joiner_is_one_word():
    # "I paid the gas bills between two months?": "bills" is bill + plural ending joined by the non-joiner
    bills = ("\u0642\u0628\u0636\u200c\u0647\u0627\u06cc \u06af\u0627\u0632 \u0631\u0627 \u0628\u06cc\u0646 \u062f\u0648 "
             "\u0645\u0627\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0631\u062f\u0645\u061f")
    assert short_words.words(bills) == [GHABZ, GAZ]
    # "at least" (dast + kam): its first half is no subject word "hand"
    assert short_words.words("\u062f\u0633\u062a\u200c\u06a9\u0645 \u06f2 \u0645\u0627\u0647") == []
    # the ending on its own is never a subject word
    assert short_words.words("\u0647\u0627\u06cc \u06af\u0627\u0632") == [GAZ]
    # in the document too: "this year's bills" written with the non-joiner still holds the word "bill"
    assert short_words.in_text(GHABZ, "\u0642\u0628\u0636\u200c\u0647\u0627\u06cc \u0627\u0645\u0633\u0627\u0644")
    # and the lease ("ejare-name", written with the non-joiner) still counts as the lease for the gas question
    assert short_words.in_text(GAZ, LEASE)


def test_the_first_part_of_a_verb_written_with_a_space_is_no_subject():
    # "... reaches the landlord" (be dast-e ... beresad), "may I keep a dog" (negah daram)
    assert short_words.words("\u0628\u0647 \u062f\u0633\u062a \u0645\u0648\u062c\u0631 \u0628\u0631\u0633\u062f") == []
    assert short_words.words("\u0633\u06af \u0646\u06af\u0647 \u062f\u0627\u0631\u0645\u061f") == []
    # termination and cancellation (faskh, laghv) are subjects
    assert short_words.words("\u0646\u0627\u0645\u0647 \u0641\u0633\u062e") == ["\u0641\u0633\u062e"]
