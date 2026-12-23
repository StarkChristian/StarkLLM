"""Makes prompts.json: what the app sends to the model for the letters of kit.json, once without the letter lines
("docs-none") and once with them ("docs-lines"; backend/app/services/letter_lines.py). Run from the folder backend:

    python -m pytest -q ../eval/model-languages/letters-documents/make_prompts.py

It uses the chat of the app with the search and the model of the tests; every document of the kit is in the prompt, as in
a small workspace. Then: python run.py --prompts letters-documents/prompts.json --models qwen3:14b (--langs fa).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend" / "tests"))
from test_chat_pipeline_characterization import env  # noqa: E402, F401 (the fixture)


def test_make_the_prompts(env, monkeypatch):  # noqa: F811
    from app.db import models
    from app.db.session import SessionLocal
    from app.services import letter_lines, rag_service
    kit, out = json.loads((HERE / "kit.json").read_text(encoding="utf-8")), []
    for lang in ("fa", "tr"):
        documents = kit[lang]["documents"]
        with SessionLocal() as db:
            db.query(models.Document).filter(models.Document.workspace_id == env["ids"]["letters"]).delete()
            for name in documents:
                db.add(models.Document(workspace_id=env["ids"]["letters"], filename=name, filepath=f"/kit/{name}", file_type="txt",
                                       status=models.DocStatus.INDEXED))
            db.commit()
        passages = [{"id": name, "content": text, "score": 0.9, "metadata": {"source": f"/kit/{name}", "page": 0, "locator": "Page 1"}}
                    for name, text in documents.items()]
        monkeypatch.setattr(rag_service.rag_service, "query_merged", lambda *a, _p=passages, **k: ([dict(p) for p in _p], []))
        for letter in kit[lang]["letters"]:
            for mode in ("docs-none", "docs-lines"):
                with monkeypatch.context() as m:
                    if mode == "docs-none":
                        m.setattr(letter_lines, "for_chat", lambda ct: "")
                        m.setattr(letter_lines, "today_for_chat", lambda ct: "")
                    before = len(env["model"].calls)
                    env["ask"](letter["ask"], workspace="letters", language=lang)
                messages = env["model"].calls[before]["messages"]
                assert all(text.split("\n")[0] in messages[0]["content"] for text in documents.values())
                who = letter_lines._LANGUAGES[{"fa": "Persian", "tr": "Turkish"}[lang]]["who"]
                assert (who in messages[-1]["content"]) == (mode == "docs-lines"), letter["id"]
                out.append({"lang": lang, "mode": mode, "id": f"{letter['kind']}-{letter['id']}", "ask": letter["ask"], "need": letter["need"],
                            "given": "\n".join(documents.values()), "days": letter["days"] + [[12, 14], [9, 23]], "messages": messages})
    assert len(out) == 24
    (HERE / "prompts.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
