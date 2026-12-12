"""focus_documents: the documents a question is about get the places for pieces (MSI test of 12 Dec 2026)."""
from app.services import focus_documents


def _piece(file, n, **more):
    return {"id": f"{file}_c{n}", "file": file, **more}


def _file(r):
    return r["file"]


def _ids(pieces):
    return [r["id"] for r in pieces]


def test_a_document_the_question_is_not_about_gives_up_its_lowest_places():
    # the contract fills the first places, the letter has one piece among them; the annex of the contract is 27th
    ranked = [_piece("contract", i) for i in range(10)] + [_piece("letter", 0)] + [_piece("contract", i) for i in range(10, 13)]
    ranked += [_piece("letter", i) for i in range(1, 13)] + [_piece("contract", 22)]
    out = focus_documents.focus(ranked, 24, _file)
    assert "contract_c22" not in _ids(ranked[:24])  # before: the 24 best
    assert len(out) == 24 and "contract_c22" in _ids(out)
    assert "letter_c12" not in _ids(out)  # the letter gave up its lowest place
    assert _ids(out) == [r["id"] for r in ranked if r in out]  # in their order


def test_two_documents_of_a_comparison_both_keep_their_pieces():
    # "Is this clause allowed?": contract and law summary share the first places; the SMS is not asked about
    ranked = []
    for i in range(6):
        ranked += [_piece("contract", i), _piece("law", i)]
    ranked += [_piece("sms", 0), _piece("sms", 1)] + [_piece("law", i) for i in range(6, 9)]
    ranked += [_piece("contract", i) for i in range(6, 16)]
    out = focus_documents.focus(ranked, 24, _file)
    assert {"law_c6", "law_c7", "law_c8", "sms_c0"} <= set(_ids(out)) and "sms_c1" not in _ids(out)


def test_too_few_pieces_of_the_question_s_documents_fill_up_from_the_rest():
    ranked = [_piece("contract", i) for i in range(11)] + [_piece("letter", 0), _piece("contract", 11)]
    ranked += [_piece("letter", i) for i in range(1, 20)]
    out = focus_documents.focus(ranked, 24, _file)
    assert _ids(out) == _ids(ranked[:24])


def test_an_exact_code_always_stays_and_one_document_is_unchanged():
    ranked = [_piece("contract", i) for i in range(12)] + [_piece("letter", 0), _piece("letter", 1, _exact_code=True)]
    assert "letter_c1" in _ids(focus_documents.focus(ranked, 24, _file))
    one = [_piece("contract", i) for i in range(30)]
    assert focus_documents.focus(one, 24, _file) == one
    assert focus_documents.focus([], 24, _file) == []
