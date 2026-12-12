"""The stages of a chat answer (api/chat.py: chat()), as plain functions.

chat() checks the request, searches the documents, the web and the memory, and then hands the results to these
modules: intent.py decides whether the question is about the documents, prompt.py writes the system prompt,
reminders.py the reminders and model options, and answer_headers.py the headers of the answer. Each function gets what it needs as
arguments and returns its result; nothing here keeps state between requests. Services must not import app.api
(scripts/check-architecture.py), so the helpers of api/chat.py that tests replace stay there.
"""
