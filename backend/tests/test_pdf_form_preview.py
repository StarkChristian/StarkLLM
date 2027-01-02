"""The page preview of a form before it is saved (docs/design/pdf-forms.md, part 2): drawn from a copy kept in memory,
nothing is written to disk and the original stays as it was."""
import io
import os

import pytest
from PIL import Image

from app.services import pdf_form, pdf_form_preview
from pdf_form_samples import form, parent_form


def _file(tmp_path, data: bytes, name="form.pdf") -> str:
    path = tmp_path / name
    path.write_bytes(data)
    return str(path)


def _ids(path):
    return {f["name"]: f["id"] for f in pdf_form.read(path)["fields"]}


def test_the_preview_shows_the_values_and_writes_nothing(tmp_path):
    path = _file(tmp_path, form())
    original = open(path, "rb").read()
    ids = _ids(path)
    empty = pdf_form_preview.preview(path, {}, 1)
    filled = pdf_form_preview.preview(path, {ids["street"]: "Lindenweg 7", ids["married"]: True}, 1)
    assert empty.startswith(b"\x89PNG") and filled.startswith(b"\x89PNG")
    a, b = Image.open(io.BytesIO(empty)), Image.open(io.BytesIO(filled))
    assert a.size == b.size and max(a.size) <= pdf_form_preview.LONGEST
    assert a.tobytes() != b.tobytes(), "the values are drawn on the page"
    assert open(path, "rb").read() == original
    assert os.listdir(tmp_path) == ["form.pdf"], "no copy is written to disk"


def test_a_page_for_paper_is_sharper_and_also_writes_nothing(tmp_path):
    path = _file(tmp_path, form())
    screen = Image.open(io.BytesIO(pdf_form_preview.preview(path, {}, 1)))
    paper = Image.open(io.BytesIO(pdf_form_preview.preview(path, {}, 1, pdf_form_preview.PRINT_LONGEST)))
    assert max(screen.size) == pdf_form_preview.LONGEST and max(paper.size) == pdf_form_preview.PRINT_LONGEST
    assert os.listdir(tmp_path) == ["form.pdf"]


def test_a_page_the_form_does_not_have_is_refused(tmp_path):
    path = _file(tmp_path, form())
    with pytest.raises(ValueError):
        pdf_form_preview.preview(path, {}, 2)


@pytest.fixture
def env(monkeypatch, tmp_path):
    import uuid
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    name = f"preview_{uuid.uuid4().hex[:8]}"
    path = _file(tmp_path, form())
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Forms", user_id=u.id)
        db.add(ws)
        db.commit()
        doc = models.Document(workspace_id=ws.id, filename="form.pdf", filepath=path, file_type="pdf")
        db.add(doc)
        db.commit()
        ids = (ws.id, doc.id)
    finally:
        db.close()
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    return TestClient(app), headers, ids, path


def test_the_preview_endpoint_gives_a_picture_and_no_new_document(env):
    from app.db import models
    from app.db.session import SessionLocal
    client, headers, (ws_id, doc_id), path = env
    url = f"/api/v1/documents/{ws_id}/documents/{doc_id}/form/preview"
    r = client.post(url, headers=headers, json={"values": {_ids(path)["street"]: "Lindenweg 7"}, "page": 1})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "image/png" and r.content.startswith(b"\x89PNG")
    assert r.headers.get("cache-control") == "no-store"
    db = SessionLocal()
    try:
        assert db.query(models.Document).filter(models.Document.workspace_id == ws_id).count() == 1
    finally:
        db.close()
    assert client.post(url, headers=headers, json={"values": {}, "page": 7}).status_code == 422
    paper = client.post(url, headers=headers, json={"values": {}, "page": 1, "for_print": True})
    assert paper.status_code == 200 and len(paper.content) > len(r.content), "sharper for paper"
    assert client.post(url, json={"values": {}}).status_code in (401, 403)


def test_the_preview_is_not_for_another_user_or_when_forms_are_off(env, monkeypatch):
    import uuid
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    client, headers, (ws_id, doc_id), _ = env
    url = f"/api/v1/documents/{ws_id}/documents/{doc_id}/form/preview"
    other = f"other_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=other, hashed_password=get_password_hash("y" * 12)))
        db.commit()
    finally:
        db.close()
    stranger = {"Authorization": f"Bearer {create_access_token({'sub': other})}"}
    assert client.post(url, headers=stranger, json={"values": {}}).status_code == 404
    monkeypatch.setenv("STARKLLM_PDF_FORMS", "off")
    assert client.post(url, headers=headers, json={"values": {}}).status_code == 404


def test_the_printed_page_shows_the_date_in_the_cells_when_the_cells_are_set_on_the_field_above(tmp_path):
    """The print path of the #1225 check (form/preview with for_print): Anmeldung München keeps the comb flag and
    MaxLen on the field and not on its box. The page drawn from "01.02.2027" is the page drawn from the digits
    "01022027" (and "1.2.2027" in 6 cells the page of "010227"), not the page of "01.02.20" that came out on paper."""
    path = _file(tmp_path, parent_form([
        ("/T (einzug) /TU (Einzugsdatum: Reihenfolge: Tag - Monat - Jahr) /Ff 29360130 /MaxLen 8",
         (118, 673, 249, 687)),
        ("/T (kurz) /TU (Datum: Tag - Monat - Jahr) /Ff 16777216 /MaxLen 6", (118, 640, 220, 654)),
    ]))
    ids = _ids(path)

    def page(einzug, kurz):
        png = pdf_form_preview.preview(path, {ids["einzug"]: einzug, ids["kurz"]: kurz}, 1,
                                       pdf_form_preview.PRINT_LONGEST)
        return Image.open(io.BytesIO(png)).convert("RGB").tobytes()

    typed = page("01.02.2027", "1.2.2027")
    assert typed == page("01022027", "010227"), "the cells show the digits, with all four digits of the year"
    assert typed != page("01.02.20", "1.2.20"), "not the dots and the cut year of the failed print"
