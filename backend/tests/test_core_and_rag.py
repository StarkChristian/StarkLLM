import os
import sys
from datetime import timedelta
import pytest

# Ensure backend root is on python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api.auth import create_access_token, get_password_hash, verify_password
from app.core.config import settings
from app.services.rag_service import rag_service, HTMLTextExtractor
from jose import jwt


def test_password_hashing():
    pw = "SuperSecurePassword123!"
    hashed = get_password_hash(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_token_creation_and_decode():
    username = "test_developer"
    token = create_access_token({"sub": username}, expires_delta=timedelta(minutes=30))
    assert isinstance(token, str)
    assert len(token) > 20

    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    assert payload.get("sub") == username
    assert "exp" in payload


def test_html_text_extractor():
    parser = HTMLTextExtractor()
    html_content = """
    <html>
        <head><title>Ignore Me</title><style>.hidden { display: none; }</style></head>
        <body>
            <h1>StarkLLM Private AI</h1>
            <script>console.log("malicious or irrelevant script");</script>
            <p>Welcome to <strong>secure</strong>, local-first RAG.</p>
        </body>
    </html>
    """
    parser.feed(html_content)
    extracted = parser.get_data()
    assert "StarkLLM Private AI" in extracted
    assert "Welcome to secure, local-first RAG." in extracted
    assert "console.log" not in extracted
    assert ".hidden" not in extracted


def test_rag_recursive_chunking():
    short_text = "This is a single sentence for local RAG."
    chunks = rag_service._chunk_text_recursive(short_text, chunk_size=200, overlap=20)
    assert len(chunks) == 1
    assert chunks[0] == short_text

    long_text = ("StarkLLM is a high performance local AI system for technical users. " * 30).strip()
    chunks = rag_service._chunk_text_recursive(long_text, chunk_size=250, overlap=30)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk) <= 350


def test_rag_where_filter_builder():
    single_filter = {"user_id": 42}
    built_single = rag_service._build_where_filter(single_filter)
    assert built_single == {"user_id": {"$eq": 42}}

    list_filter = {"folder_id": [1, 2, 3]}
    built_list = rag_service._build_where_filter(list_filter)
    assert built_list == {"folder_id": {"$in": [1, 2, 3]}}

    multi_filter = {"user_id": 42, "is_active": True}
    built_multi = rag_service._build_where_filter(multi_filter)
    assert "$and" in built_multi
    assert len(built_multi["$and"]) == 2

    empty_filter = {}
    assert rag_service._build_where_filter(empty_filter) is None


def test_rag_context_compression():
    chunks = [
        {"content": "StarkLLM runs on local hardware with zero telemetry. It keeps data private."},
        {"content": "It keeps data private. Windows users can organize workflows into Workspaces."}
    ]
    compressed = rag_service._compress_context(chunks)
    assert len(compressed) == 2
    # The duplicate sentence "It keeps data private." should only appear once
    all_text = " ".join(c["content"] for c in compressed)
    assert all_text.count("It keeps data private.") == 1


def _units(text, parts):
    """Each part is its own sentence for compression: a later passage of only that part is left out as a repeat."""
    return all(len(rag_service._compress_context([{"content": text}, {"content": part}])) == 1 for part in parts)


def test_compression_splits_persian_arabic_chinese_and_japanese_sentences():
    """MSI test of 11 Dec 2026: Persian SMS 4 and 5 were missing, German and English had all five. Compression split
    only after . ? ! and a space, so a Persian piece with U+061F was one "sentence", kept or dropped as a whole."""
    # Persian: "When is the rent paid? How much is the next instalment? The deadline is the fifteenth."
    assert _units("\u0627\u062c\u0627\u0631\u0647 \u06a9\u06cc \u067e\u0631\u062f\u0627\u062e\u062a \u0645\u06cc\u200c\u0634\u0648\u062f\u061f \u0642\u0633\u0637 \u0628\u0639\u062f\u06cc \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f \u0645\u0647\u0644\u062a \u062a\u0627 \u067e\u0627\u0646\u0632\u062f\u0647\u0645 \u0627\u0633\u062a.",
                  ["\u0627\u062c\u0627\u0631\u0647 \u06a9\u06cc \u067e\u0631\u062f\u0627\u062e\u062a \u0645\u06cc\u200c\u0634\u0648\u062f\u061f", "\u0642\u0633\u0637 \u0628\u0639\u062f\u06cc \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f", "\u0645\u0647\u0644\u062a \u062a\u0627 \u067e\u0627\u0646\u0632\u062f\u0647\u0645 \u0627\u0633\u062a."])
    # Arabic: "Did you pay the rent? Yes, I paid it. Thanks"
    assert _units("\u0647\u0644 \u062f\u0641\u0639\u062a \u0627\u0644\u0625\u064a\u062c\u0627\u0631\u061f \u0646\u0639\u0645\u060c \u062f\u0641\u0639\u062a\u0647\u06d4 \u0634\u0643\u0631\u0627", ["\u0647\u0644 \u062f\u0641\u0639\u062a \u0627\u0644\u0625\u064a\u062c\u0627\u0631\u061f", "\u0646\u0639\u0645\u060c \u062f\u0641\u0639\u062a\u0647\u06d4", "\u0634\u0643\u0631\u0627"])
    assert _units("房租已付。下个月到期！还有问题吗？", ["房租已付。", "下个月到期！", "还有问题吗？"])
    assert _units("家賃は払いました。次は十五日です。", ["家賃は払いました。", "次は十五日です。"])
    assert _units("SMS 1: rent paid\nSMS 2: fee due", ["SMS 1: rent paid", "SMS 2: fee due"])  # a line break
    assert rag_service._compress_context([{"content": "房租已付。下个月到期！"}])[0]["content"] == "房租已付。下个月到期！"


def test_compression_removes_a_repeated_persian_sentence_and_keeps_a_new_one():
    # Persian: "SMS 3: was the rent paid? Yes." and "SMS 4: instalment of 500 euros by the fifteenth."
    chunks = [{"content": "\u067e\u06cc\u0627\u0645\u06a9 \u06f3: \u0627\u062c\u0627\u0631\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u062f\u061f \u0628\u0644\u0647."},
              {"content": "\u067e\u06cc\u0627\u0645\u06a9 \u06f3: \u0627\u062c\u0627\u0631\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u062f\u061f \u067e\u06cc\u0627\u0645\u06a9 \u06f4: \u0642\u0633\u0637 \u06f5\u06f0\u06f0 \u06cc\u0648\u0631\u0648 \u062a\u0627 \u067e\u0627\u0646\u0632\u062f\u0647\u0645."}]
    out = rag_service._compress_context(chunks)
    assert len(out) == 2
    assert out[1]["content"] == "\u067e\u06cc\u0627\u0645\u06a9 \u06f4: \u0642\u0633\u0637 \u06f5\u06f0\u06f0 \u06cc\u0648\u0631\u0648 \u062a\u0627 \u067e\u0627\u0646\u0632\u062f\u0647\u0645."
    # a lower-ranked passage with nothing new is still left out whole
    assert len(rag_service._compress_context(chunks[:1] + [{"content": "\u067e\u06cc\u0627\u0645\u06a9 \u06f3: \u0627\u062c\u0627\u0631\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u062f\u061f"}])) == 1


def test_compression_of_english_is_unchanged():
    assert _units("First sentence. Second one? Third! Fourth", ["First sentence.", "Second one?", "Third!", "Fourth"])
    assert not _units("e.g.3.5 percent stays", ["e.g."])  # no space after the stop: no split, as before
    out = rag_service._compress_context([{"content": "A b. C d."}, {"content": "C d. E f."}])
    assert [c["content"] for c in out] == ["A b. C d.", "E f."]


def test_compression_keeps_the_line_breaks_of_a_list():
    """Bills, bank statements and SMS lists are read line by line: a removed line takes only itself away."""
    first = {"content": "01.12. Miete 950 EUR"}
    rows = {"content": "01.12. Miete 950 EUR\n03.12. Strom 62 EUR\n05.12. Internet 30 EUR"}
    assert rag_service._compress_context([first, rows])[1]["content"] == "03.12. Strom 62 EUR\n05.12. Internet 30 EUR"
    # Persian: "SMS 1: the rent was paid." and "SMS 2: instalment by the fifteenth. Yes"
    sms = {"content": "\u067e\u06cc\u0627\u0645\u06a9 \u06f1: \u0627\u062c\u0627\u0631\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u062f.\n\n\u067e\u06cc\u0627\u0645\u06a9 \u06f2: \u0642\u0633\u0637 \u062a\u0627 \u067e\u0627\u0646\u0632\u062f\u0647\u0645. \u0628\u0644\u0647"}
    assert rag_service._compress_context([sms])[0]["content"] == sms["content"]  # nothing removed: as it was
