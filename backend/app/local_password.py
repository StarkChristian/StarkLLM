"""Chooses a password for the account "local" from the command line, for StarkLLM in Docker without the desktop app:

    docker compose exec backend python -m app.local_password

It asks for the password twice (or reads it from the first line of standard input); it is never an argument. Only for an
account that has no password yet or was made by 2.7.0 or older; a chosen password is changed in Settings."""
from app.core import onnx_quiet  # noqa: F401  (before anything that may load onnxruntime)

import getpass
import sys


def main(argv) -> int:
    if len(argv) != 1:
        print("Usage: python -m app.local_password (the password is asked for)", file=sys.stderr)
        return 2
    from pydantic import ValidationError
    from app.api import auth
    from app.db.schema import SchemaFailed, ensure_schema
    from app.db.models import User
    from app.db.session import SessionLocal, engine
    try:
        ensure_schema(engine)
    except SchemaFailed as e:
        print(f"{e} Close other programs that use the database and try again.", file=sys.stderr)
        return 1
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == auth.LOCAL_USERNAME).first()
        if user is None:
            print("There is no account \"local\".", file=sys.stderr)
            return 1
        if auth.password_state(user) == 1:
            print("The account \"local\" has a chosen password already; it is changed in Settings.", file=sys.stderr)
            return 1
        if sys.stdin.isatty():
            password = getpass.getpass("New password for \"local\" (at least 6 characters): ")
            if getpass.getpass("The same password again: ") != password:
                print("The two passwords are not the same.", file=sys.stderr)
                return 1
        else:
            password = sys.stdin.readline().rstrip("\r\n")
        try:
            auth.ChangePasswordRequest(new_password=password)
        except ValidationError:
            print("The password needs 6 to 72 characters.", file=sys.stderr)
            return 1
        user.hashed_password = auth.get_password_hash(password)
        user.own_password = 1
        db.commit()
        from app.services import connections_service
        connections_service.delete_keys_of(user.id)
        print("The password is saved. Sign in with the name \"local\" and this password.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
