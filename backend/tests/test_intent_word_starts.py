"""A letter about the flat is not a question about the user's documents (roadmap: "in my flat" in an English letter must
not switch to the documents only). The keywords of chat_pipeline/intent.py were found inside other words: "paper" in
"wallpaper", "file" in "profile", "section" in "intersection", "the table" in "the tablet", "the author" in "the
authority", "report" in "reported", and the answer had to come from the documents alone (STRICT DOCUMENT RAG MODE)."""
import pytest

from app.services.chat_pipeline.intent import names_documents

LETTERS = [
    "Write a letter to my landlord: the wallpaper in my flat is coming off.",
    "Write a letter to my landlord: the tablet I left in my flat was stolen during the repair.",
    "Please write an email to the authority about the noise in my flat.",
    "Write a letter about the leaking roof of my house, it has been reported twice.",
    "Write a short note to my landlord: the profile of the door in my flat is damaged.",
    "Write a letter to the city about the dangerous intersection near my apartment.",
    "Write to my landlord that the landslide damaged the garden of my house.",
    "Write to the garage: the dashboard graphics in my car flicker.",
    # Portuguese, the eleventh language (the ten others: test_intent_in_my.py)
    "Escreva uma carta ao meu senhorio sobre o aquecimento do meu apartamento.",
    "Escreva um e-mail ao meu vizinho sobre o barulho no meu pr\u00e9dio.",
]

QUESTIONS = [
    "What do my documents say about the deposit?",
    "Summarize the uploaded file.",
    "Which papers did I upload last week?",
    "What is in the report about the heating costs?",
    "What does the table on page 3 show?",
    "Who is the author of the article?",
    "Quote the section about pets from lease.pdf.",
    "Is there an attachment with the invoice?",
    "In the files, what is the notice period?",
    "Qual \u00e9 o prazo no documento?",                    # a Romance word that starts with a keyword, as before
    "R\u00e9sume les documents, s'il te pla\u00eet.",
]


@pytest.mark.parametrize("sentence", LETTERS)
def test_a_letter_about_the_flat_is_not_a_document_question(sentence):
    assert not names_documents(sentence)


@pytest.mark.parametrize("sentence", QUESTIONS)
def test_document_questions_stay_document_questions(sentence):
    assert names_documents(sentence)
