"""The engine log names a document by its id, never by its file name or path (they are the user's): no logging call of
the engine passes a value whose name says it is a file name, a path or a folder of the user."""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
USERS = {"filename", "file_name", "filepath", "file_path", "abs_filepath", "display_name", "safe_name", "folder_path",
         "folder_path_str", "pdf_path", "image_path", "audio_path", "full_path", "rel_path", "relpath", "basename"}
LEVELS = {"debug", "info", "warning", "error", "exception", "critical"}
# folders of the engine itself (index folders, copies of the database, models): nothing of the user's in their names
OWN_FOLDERS = {"chroma_store.py", "upgrade_backup.py", "speech_models.py", "collection_names.py", "index_space.py",
               "protection_migration.py"}


def _named(node):
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and n.id in USERS:
            yield n.id
        elif isinstance(n, ast.Attribute) and n.attr in USERS:
            yield n.attr


def test_no_log_line_names_a_users_file():
    found = []
    for path in sorted(APP.rglob("*.py")):
        if path.name in OWN_FOLDERS:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in LEVELS
                    and isinstance(node.func.value, ast.Name) and node.func.value.id in ("logger", "log", "logging")):
                names = sorted({n for arg in node.args for n in _named(arg)})
                if names:
                    found.append(f"{path.relative_to(APP)}:{node.lineno} {', '.join(names)}")
    assert found == [], "name the document by its id:\n" + "\n".join(found)
