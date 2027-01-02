"""Deep research (docs/design/deep-research.md): a question answered in short steps, with a source for every sentence.

The steps are fixed in code (run.py); the model only fills in small JSON forms (plan.py, notes.py, write.py), and the
program decides what counts (checks.py): a note survives only as a literal quote of its source, a sentence only with its
sources and with every date, amount and number found in them. The modules here are pure: no database, no network, no
settings. The model (`ask`) and the search (`search_documents`) are handed in, so the tests run with fakes.
"""
