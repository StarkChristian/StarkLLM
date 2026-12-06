"""Paths that come from a request. On Windows, looking at a path of another computer ("\\\\server\\share", "//server/share")
connects to it and signs in there with the Windows account; nothing of that passes the network layer of the engine. So such
a text is refused before the file system sees it."""


def names_other_place(path: str) -> bool:
    """A network path or a device path ("\\\\?\\", "\\\\.\\", "\\??\\"), or a text that is none."""
    p = str(path or "").replace("/", "\\").lstrip()
    return "\x00" in p or p.startswith("\\\\") or p.startswith("\\??\\")


def may_look_at(path: str, roots) -> bool:
    """False for a path that must not be looked at: a network or device path that is not inside one of the folders the PC is
    set up with (which may be on a file server themselves). Judged by the text alone."""
    if not names_other_place(path):
        return True
    if "\x00" in str(path):
        return False
    flat = lambda x: str(x).replace("/", "\\").rstrip("\\").lower()
    p = flat(path)
    return not any(part == ".." for part in p.split("\\")) and any(p == flat(r) or p.startswith(flat(r) + "\\") for r in roots if r)
