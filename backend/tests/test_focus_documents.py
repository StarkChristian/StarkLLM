"""focus_documents: the documents a question is about get the places for pieces (MSI test of 12 Dec 2026)."""
from app.services import focus_documents


def _piece(file, n, **more):
    return {"id": f"{file}_c{n}", "file": file, **more}


def _pieces(file, numbers, **more):
    return [_piece(file, n, **more) for n in numbers]


def _file(r):
    return r["file"]


def _ids(pieces):
    return [r["id"] for r in pieces]


def test_a_document_the_question_is_not_about_gives_up_its_lower_places():
    # the contract fills the places, the letter has two pieces near the end; the annex of the contract is 33rd
    ranked = _pieces("contract", range(20)) + _pieces("letter", [0, 1]) + _pieces("contract", [20, 21])
    ranked += _pieces("letter", range(2, 10)) + [_piece("contract", 22)]
    out = focus_documents.focus(ranked, 24, _file)
    assert "contract_c22" not in _ids(ranked[:24])  # before: the 24 best
    assert "contract_c22" in _ids(out)
    assert [r["id"] for r in out if r["file"] == "letter"] == ["letter_c0", "letter_c1"]  # its two best
    assert _ids(out) == [r["id"] for r in ranked if r in out]  # in their order


def test_two_documents_of_a_comparison_both_keep_their_pieces():
    # "Is this clause allowed?": contract and law summary share the first places; the SMS is not asked about
    ranked = []
    for i in range(6):
        ranked += [_piece("contract", i), _piece("law", i)]
    ranked += _pieces("sms", range(3)) + _pieces("law", range(6, 9)) + _pieces("contract", range(6, 16))
    out = focus_documents.focus(ranked, 24, _file)
    assert {"law_c6", "law_c7", "law_c8", "sms_c0", "sms_c1"} <= set(_ids(out)) and "sms_c2" not in _ids(out)


def test_too_few_pieces_of_the_question_s_documents_fill_up_from_the_rest():
    ranked = _pieces("contract", range(18)) + _pieces("letter", range(3)) + _pieces("sms", range(3))
    ranked += _pieces("letter", range(3, 8)) + _pieces("sms", range(3, 8))
    out = focus_documents.focus(ranked, 24, _file)
    assert _ids(out) == _ids(ranked[:24])


def test_an_exact_code_always_stays_and_one_document_is_unchanged():
    ranked = _pieces("contract", range(20)) + _pieces("letter", range(3)) + [_piece("letter", 3, _exact_code=True)]
    ranked += _pieces("contract", range(20, 30))
    out = _ids(focus_documents.focus(ranked, 24, _file))
    assert "letter_c3" in out and "letter_c2" not in out
    one = _pieces("contract", range(30))
    assert focus_documents.focus(one, 24, _file) == one
    assert focus_documents.focus([], 24, _file) == []
