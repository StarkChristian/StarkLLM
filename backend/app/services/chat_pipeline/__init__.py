"""The chat answer of POST /chat/ (app/api/chat.py), split into modules (issue #564, roadmap Q3).

web_search     the web search of an answer
own_search     the same with the user's own key of a search service
citations      passages, citation labels and evidence
answer_text    language, notices, answers by rule, the model and tools of a request
letter_checks  which documents a question is about, warnings about documents
"""
