"""An error the user can see on the screen.

The answer carries, next to the English `detail` (for logs and other programs), a short fixed `code` and the values of
the sentence (`params`). The page shows the sentence of the code in the user's language (frontend/src/utils/
engineTexts.js). A code is never renamed; the English sentence may change freely.
"""
from fastapi import HTTPException


class UserError(HTTPException):
    def __init__(self, code: str, status_code: int, detail: str, params: dict | None = None, headers: dict | None = None):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code = code
        self.params = {k: str(v) for k, v in (params or {}).items()}


def error_body(exc: HTTPException) -> dict:
    """The JSON body of an error answer: {"detail"} and, for a UserError, {"code", "params"} as well."""
    body = {"detail": exc.detail}
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code:
        body["code"] = code
        body["params"] = getattr(exc, "params", None) or {}
    return body
