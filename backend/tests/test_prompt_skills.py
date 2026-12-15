"""#562: rule blocks the system prompt gets only when the turn needs them, and leaner tool schemas."""
import json
from pathlib import Path

from app.services import prompt_skills as ps

# Persian text lives in a fixture file (scripts/check-languages.py: no Arabic script in code)
FA_NAME = json.loads((Path(__file__).parent / "fixtures" / "context_fa" / "prompt_skills.json")
                     .read_text(encoding="utf-8"))["contract_file"]

ONE = "[Document: Rechnung.txt (Page 1)]\nRechnung 4711 ...\n\n[Document: Rechnung.txt (Page 2)]\nBetrag 120 EUR"
TWO = ONE + "\n\n[Document: Mietvertrag.txt (Chunk 1)]\nKaltmiete 850 EUR"
FA_TWO = (f"[Document: {FA_NAME} (Page 1)]\n...\n\n"
          "[Personal KB Document: 合同.docx (Section: 'Overview', Chunk 1)]\n...")
SUMMARY = "[Summary of book.pdf, the whole document (pages 1-300)]\nA story ...\n\n" + ONE


def test_one_letter_gets_no_rules_about_several_letters():
    sk = ps.document_skills(ONE)
    assert sk == {"several": "", "disagree": "", "summaries": ""}
    assert ps.files_in(ONE) == {"Rechnung.txt"}


def test_several_files_get_the_rules_about_several_letters_and_disagreeing_passages():
    for passages in (TWO, FA_TWO):
        sk = ps.document_skills(passages)
        assert sk["several"] == ps.SEVERAL_FILES and sk["disagree"] == ps.DISAGREE and not sk["summaries"]
    assert ps.files_in(FA_TWO) == {FA_NAME, "合同.docx"}


def test_summaries_get_their_rule():
    sk = ps.document_skills(SUMMARY)
    assert sk["summaries"] == ps.SUMMARIES and sk["several"] == ps.SEVERAL_FILES   # the book and the letter
    assert ps.document_skills("") == {"several": "", "disagree": "", "summaries": ""}


def test_the_blocks_end_with_a_new_line_so_they_drop_into_the_rule_list():
    for block in (ps.SEVERAL_FILES, ps.DISAGREE, ps.SUMMARIES):
        assert block.startswith("- ") and block.endswith("\n") and not block.endswith("\n\n")


def test_tool_schemas_lose_only_what_does_not_help_to_call_the_tool():
    params = {"$schema": "http://json-schema.org/draft-07/schema#", "type": "object", "title": "Args",
              "additionalProperties": False, "required": ["path", "title"],
              "properties": {"path": {"type": "string", "title": "Path", "description": "A folder"},
                             "title": {"type": "string", "enum": ["a", "b"], "default": "a"}}}
    text = ps.schema_text(params)
    back = json.loads(text)
    assert back == {"type": "object", "required": ["path", "title"],
                    "properties": {"path": {"type": "string", "description": "A folder"},
                                   "title": {"type": "string", "enum": ["a", "b"], "default": "a"}}}
    assert len(text) < len(json.dumps(params, ensure_ascii=False)) and ", " not in text
    assert ps.schema_text({}) == "{}" and ps.schema_text(None) == "{}"
