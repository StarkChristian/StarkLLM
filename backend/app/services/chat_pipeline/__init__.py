"""The stages of a chat answer (api/chat.py: chat()), as plain functions.

chat() checks the request, searches the documents, the web and the memory, and then hands the results to these
modules: intent.py decides whether the question is about the documents, prompt.py writes the system prompt,
reminders.py the reminders and the model's options, notices.py the notices in front of the answer and
answer_headers.py the headers of the answer. Each function gets what it needs as arguments and returns its result;
nothing here keeps state between requests.

Services must not import app.api (scripts/check-architecture.py). The searches (_fetch_rag, _fetch_web,
_fetch_memory) and the request checks stay in api/chat.py: they use helpers of that module that the tests replace.
"""
