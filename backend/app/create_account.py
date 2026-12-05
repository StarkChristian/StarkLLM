"""Creates an account from the command line, for StarkLLM in Docker without the desktop app:

    docker compose exec backend python -m app.create_account NAME

It asks for the password (or reads it from the first line of standard input)."""
from app.core import onnx_quiet  # noqa: F401  (before anything that may load onnxruntime)

import getpass
import sys


def main(argv) -> int:
    if len(argv) != 2 or argv[1].startswith("-"):
        print("Usage: python -m app.create_account NAME", file=sys.stderr)
        return 2
    from fastapi import HTTPException
    from pydantic import ValidationError
    from app.api import auth
    from app.db.schema import SchemaFailed, ensure_schema
    from app.db.session import SessionLocal, engine
    password = getpass.getpass("Password (at least 6 characters): ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\r\n")
    try:
        ensure_schema(engine)
    except SchemaFailed as e:
        print(f"{e} Close other programs that use the database and try again.", file=sys.stderr)
        return 1
    db = SessionLocal()
    try:
        user = auth.register(auth.UserCreate(username=argv[1], password=password), db=db)
        print(f"Account created: {user.username}")
        return 0
    except ValidationError:
        print("The name must not be empty and the password needs 6 to 72 characters.", file=sys.stderr)
    except HTTPException as e:
        print(e.detail, file=sys.stderr)
    finally:
        db.close()
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
