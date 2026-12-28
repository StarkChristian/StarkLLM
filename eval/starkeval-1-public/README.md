# StarkEval-1, public part (eval branch only)

The public documents and questions of StarkEval-1 in German, Persian and English, with the runner that asks them
through a running StarkLLM engine. It is here so that the answer stages of PRs #932, #933, #934, #939 and #951 can be
measured with and without each stage on GitHub's CPU runners (`.github/workflows/eval-stages-cpu.yml`).

- Everything is invented: names, companies, IBANs with an all-zero bank code, `000 555` phone numbers, `.example`
  addresses. No document is a real letter.
- Only the public split is here (dev and train questions, 22 documents per language). The hidden split and the full
  kit (writer, validator, scorer) are kept on the test server and are never copied to a repository.
- `tools/run_app.py`: one workspace per language with all documents, then each question in a new chat; a follow-up
  question goes into the chat it follows, after the earlier answer is complete. After every answer it checks Ollama's
  loaded models and stops when the engine answered with another model than the one asked for.
- `tools/kitlib.py`: the file readers of the kit, nothing else.
- English `doc_03` is not written yet; only train questions use it, the workflow asks the dev questions.
