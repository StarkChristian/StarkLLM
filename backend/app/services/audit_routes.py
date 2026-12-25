"""Which requests leave a line in the activity log (services/audit_log.py), decided after the request by one middleware
(main.py `phone_requests`) instead of a call in every route: the largest route files stay as they are, and the list of
what is logged stands in one place. Only a request that succeeded (status below 300) and named its account
(core/request_account.py, filled by get_current_user) is logged. What is kept is the event and a short code from this
table; never a path, a file name, a question or an address. A workspace number is taken from the address when the
route has one."""
import re

# (method, path below the API prefix as a pattern, event, actor, target)
ROUTES = (
    ("POST", r"/documents/(\d+)/upload", "document_added", "user", "file"),
    ("POST", r"/documents/(\d+)/ingest-url", "document_added", "user", "web"),
    ("POST", r"/documents/(\d+)/ingest-page", "document_added", "user", "web_task_page"),
    ("POST", r"/documents/(\d+)/ingest-youtube", "document_added", "user", "youtube"),
    ("POST", r"/documents/(\d+)/ingest-github", "document_added", "user", "github"),
    ("POST", r"/documents/(\d+)/ingest-note", "document_added", "user", "note"),
    ("DELETE", r"/documents/(\d+)/documents/\d+", "document_deleted", "user", "document"),
    ("POST", r"/chat/web-task", "web_task_run", "ai", None),
    ("POST", r"/chat/export/docx", "export", "user", "chat_docx"),
    ("GET", r"/dashboard/dates\.ics", "export", "user", "dates_calendar"),
    ("GET", r"/dashboard/deadlines\.ics", "export", "user", "deadlines_calendar"),
    ("POST", r"/mcp/execute", "tool_used", "ai", "local_tool"),
    ("PUT", r"/privacy/offline(/desktop)?", "settings_changed", "user", "privacy.offline"),
    ("PUT", r"/privacy/level(/desktop)?", "settings_changed", "user", "privacy.level"),
    ("DELETE", r"/privacy/network-log", "settings_changed", "user", "privacy.network_log_cleared"),
    ("GET", r"/privacy/network-log/export", "export", "user", "network_log"),
    ("POST", r"/system/backup/create", "export", "user", "encrypted_backup"),
)
_COMPILED = tuple((m, re.compile(p + r"/?\Z"), e, a, t) for m, p, e, a, t in ROUTES)


def match(method: str, path: str, prefix: str = "/api/v1"):
    """(event, actor, target, workspace id or None) for a request that is logged, else None."""
    if not path.startswith(prefix):
        return None
    rest = path[len(prefix):]
    for m, pattern, event, actor, target in _COMPILED:
        if m != method:
            continue
        found = pattern.match(rest)
        if found:
            ws = found.group(1) if pattern.groups and event.startswith("document_") else None
            return event, actor, target, int(ws) if ws and ws.isdigit() else None
    return None


def after(method: str, path: str, status: int, user_id=None, prefix: str = "/api/v1") -> bool:
    """Called by the middleware after the route answered, with the account the request named. Never raises."""
    try:
        if status >= 300:
            return False
        hit = match(method, path, prefix)
        if not hit or not user_id:
            return False
        from app.services import audit_log
        event, actor, target, ws = hit
        return audit_log.record(user_id, event, actor=actor, target=target, workspace_id=ws)
    except Exception:
        return False
