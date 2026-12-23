"""An error the user sees carries a fixed code and its values, so the page can show it in the user's language."""
import ast
from pathlib import Path

from fastapi import HTTPException

from app.core.user_error import UserError, error_body

APP = Path(__file__).resolve().parents[1] / "app"


def test_a_user_error_answers_with_detail_code_and_params():
    e = UserError("tax_password_short", status_code=422, detail="The password needs at least 8 characters.", params={"n": 8})
    assert isinstance(e, HTTPException) and e.status_code == 422
    assert error_body(e) == {"detail": "The password needs at least 8 characters.", "code": "tax_password_short", "params": {"n": "8"}}


def test_another_error_keeps_its_body():
    assert error_body(HTTPException(status_code=404, detail="Chat not found")) == {"detail": "Chat not found"}
    assert error_body(HTTPException(status_code=409, detail={"code": "scam"})) == {"detail": {"code": "scam"}}


def test_the_answer_of_the_engine_carries_the_code():
    import asyncio
    import json

    from starlette.requests import Request

    from app.main import http_exception_handler

    answer = asyncio.run(http_exception_handler(Request({"type": "http", "headers": []}),
                                                UserError("wrong_login", status_code=401, detail="Incorrect username or password")))
    assert answer.status_code == 401
    assert json.loads(answer.body) == {"detail": "Incorrect username or password", "code": "wrong_login", "params": {}}


def test_every_user_error_names_its_code_as_plain_text_and_keeps_an_english_detail():
    for path in APP.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "UserError":
                code = node.args[0]
                assert isinstance(code, ast.Constant) and code.value.replace("_", "").isalnum() and code.value == code.value.lower(), path
                assert any(k.arg == "detail" for k in node.keywords), path
