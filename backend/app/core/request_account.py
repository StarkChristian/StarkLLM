"""Which account a request (and the work it starts) belongs to, for records that are kept per account, like the list
of connections. A middleware gives every request an empty holder; get_current_user fills in the account. The holder is
one object, so work the request goes on with in other threads (netguard.start_thread copies the context) sees it too."""
import contextvars
from typing import Optional

_holder: contextvars.ContextVar = contextvars.ContextVar("starkllm_request_account", default=None)


def begin() -> None:
    _holder.set({})


def set_account(user_id: int) -> None:
    holder = _holder.get()
    if holder is not None:
        holder["id"] = user_id


def current() -> Optional[int]:
    holder = _holder.get()
    return holder.get("id") if holder else None
