"""Instruction blocks the system prompt gets only when the question needs them ("skills", issue #562).

The system prompt was about 3k tokens for every question: rules for summaries that were not in the prompt, for letters
that disagree when only one letter was found, full JSON schemas of every tool. A small local model reads every line
and follows lines that do not apply. Here each block has a test on what the turn really holds (the passages, the
tools); chat.py puts in only the blocks whose test is true. Each block is the same text as before, so the answer to a
question that needs it does not change.

The tests look at data, never at the wording of the question, so they work the same in every language.
"""
import json
import re

# the label in front of every passage (api/chat.py: "[Document: <name> (Page 2)]", "[Personal KB Document: ...]",
# summaries.py: "[Summary of <name>, ...]")
_LABEL = re.compile(r"\[(?:Personal KB Document|Document): ([^\]\n]+?)(?: \([^()\n]*\))?\]|\[Summary of ([^,\]\n]+)")

SEVERAL_FILES = (
    "- If the question fits several letters (for example \"my contribution\" with health insurance, car insurance and a gym),\n"
    "  answer for each of them with its value and file instead of asking back.\n")
DISAGREE = (
    "- If passages disagree (for example an old and a new version of the same contract or manual), answer with the "
    "current, valid one first. A passage that says it was replaced, superseded or is no longer valid is outdated: mention "
    "its value only as outdated, never as an equal alternative.\n")
SUMMARIES = (
    "- Passages that start with [Summary of <file>, ...] were written by StarkLLM from the whole document, part by part. Use\n"
    "  them for questions about the whole document (what it is about, what happens, how it ends, who appears); for exact\n"
    "  quotes, numbers and details prefer the document's own passages. Name the file and the pages they cover.\n")


def files_in(passages: str) -> set:
    """The names of the files the passages come from."""
    return {(a or b).strip() for a, b in _LABEL.findall(passages or "")}


def document_skills(passages: str) -> dict:
    """The optional rule lines of the document modes for these passages: {"several", "disagree", "summaries"}, each
    the rule text or "". Several files: the rules about several letters and about passages that disagree; summaries:
    the rule about StarkLLM's own summaries."""
    several = len(files_in(passages)) > 1
    return {"several": SEVERAL_FILES if several else "",
            "disagree": DISAGREE if several else "",
            "summaries": SUMMARIES if "[Summary of " in (passages or "") else ""}


# ------------------------------------------------------------------------------------------------ tool schemas

# keys of a JSON schema that tell the model nothing about how to call the tool
_SCHEMA_NOISE = ("$schema", "$id", "title", "additionalProperties")


def _lean(schema):
    """schema without _SCHEMA_NOISE; the names under "properties" are parameter names and always stay."""
    if isinstance(schema, list):
        return [_lean(v) for v in schema]
    if not isinstance(schema, dict):
        return schema
    out = {}
    for k, v in schema.items():
        if k in _SCHEMA_NOISE:
            continue
        if k in ("properties", "definitions", "$defs") and isinstance(v, dict):
            out[k] = {name: _lean(sub) for name, sub in v.items()}
        else:
            out[k] = _lean(v)
    return out


def schema_text(params: dict) -> str:
    """The parameters of a tool as compact JSON without the keys that do not help to call it (#562: up to 30 tools,
    each with its whole schema, were a large part of the prompt)."""
    return json.dumps(_lean(params or {}), ensure_ascii=False, separators=(",", ":"))
