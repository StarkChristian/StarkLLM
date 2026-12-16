"""The arguments of a tool call against the tool's input schema, before anything runs (#569).

A model's tool call is checked against the "parameters" schema of the tool it names (the built-in tools of
services/mcp_service.py and the tools of the user's MCP servers and n8n, as the desktop app sends them). When they do
not match, the tool does not run: the model is told in one short note what is wrong and may call once more (chat.py
_call_prepare); a second wrong call is not shown and not run, and the model answers without tools. The MCP endpoint
checks again right before it runs a built-in tool (api/mcp.py), with the arguments the user may have edited.

The check covers what tool schemas use: type, required, properties, additionalProperties: false, enum, const, items,
minItems/maxItems, minLength/maxLength, minimum/maximum and anyOf/oneOf/allOf. Anything else ($ref, format, pattern)
is accepted as it is. Two small allowances for what models write: an optional argument given as null counts as not
given, and a whole number written as 5.0 is an integer. The desktop app has the same check (desktop/tool-args.js).
"""
from typing import Any, Iterable, List, Optional

MAX_PROBLEMS = 3
_DEPTH = 12

_TYPES = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: (isinstance(v, int) and not isinstance(v, bool))
    or (isinstance(v, float) and v.is_integer()),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
    "null": lambda v: v is None,
}


def _where(path: str) -> str:
    return f'argument "{path}"' if path else "the arguments"


def _type_ok(value: Any, kind) -> bool:
    kinds = kind if isinstance(kind, list) else [kind]
    known = [k for k in kinds if k in _TYPES]
    return not known or any(_TYPES[k](value) for k in known)


def problems(value: Any, schema: Any, path: str = "", depth: int = 0) -> List[str]:
    """What does not match, as short English lines (empty: it matches)."""
    if not isinstance(schema, dict) or depth > _DEPTH:
        return []
    out: List[str] = []
    for key in ("anyOf", "oneOf"):
        options = schema.get(key)
        if isinstance(options, list) and options and not any(not problems(value, o, path, depth + 1) for o in options):
            out.append(f"{_where(path)} matches none of the allowed forms")
    if isinstance(schema.get("allOf"), list):
        for part in schema["allOf"]:
            out += problems(value, part, path, depth + 1)
    kind = schema.get("type")
    if kind is not None and not _type_ok(value, kind):
        name = " or ".join(kind) if isinstance(kind, list) else kind
        return out + [f"{_where(path)} must be {'an' if str(name)[:1] in 'aeiou' else 'a'} {name}"]
    if isinstance(schema.get("enum"), list) and value not in schema["enum"]:
        allowed = ", ".join(str(x) for x in schema["enum"][:8])
        out.append(f"{_where(path)} must be one of: {allowed}")
    if "const" in schema and value != schema["const"]:
        out.append(f"{_where(path)} must be {schema['const']!r}")
    if isinstance(value, dict):
        out += _object(value, schema, path, depth)
    elif isinstance(value, list):
        out += _array(value, schema, path, depth)
    elif isinstance(value, str):
        if isinstance(schema.get("minLength"), int) and len(value) < schema["minLength"]:
            out.append(f"{_where(path)} is too short")
        if isinstance(schema.get("maxLength"), int) and len(value) > schema["maxLength"]:
            out.append(f"{_where(path)} is too long (at most {schema['maxLength']} characters)")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if isinstance(schema.get("minimum"), (int, float)) and value < schema["minimum"]:
            out.append(f"{_where(path)} must be at least {schema['minimum']}")
        if isinstance(schema.get("maximum"), (int, float)) and value > schema["maximum"]:
            out.append(f"{_where(path)} must be at most {schema['maximum']}")
    return out


def _object(value: dict, schema: dict, path: str, depth: int) -> List[str]:
    out: List[str] = []
    props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    required = [r for r in schema.get("required") or [] if isinstance(r, str)] \
        if isinstance(schema.get("required"), list) else []
    for key in required:
        if value.get(key) is None:
            out.append(f'{_where(_join(path, key))} is missing')
    for key, item in value.items():
        if item is None and key not in required:
            continue  # an optional argument given as null: as if not given
        if key in props:
            out += problems(item, props[key], _join(path, key), depth + 1)
        elif schema.get("additionalProperties") is False:
            out.append(f'{_where(_join(path, key))} is not a parameter of this tool')
    return out


def _array(value: list, schema: dict, path: str, depth: int) -> List[str]:
    out: List[str] = []
    if isinstance(schema.get("minItems"), int) and len(value) < schema["minItems"]:
        out.append(f"{_where(path)} needs at least {schema['minItems']} item(s)")
    if isinstance(schema.get("maxItems"), int) and len(value) > schema["maxItems"]:
        out.append(f"{_where(path)} has more than {schema['maxItems']} items")
    if isinstance(schema.get("items"), dict):
        for i, item in enumerate(value[:100]):
            found = problems(item, schema["items"], f"{path}[{i}]", depth + 1)
            if found:
                return out + found
    return out


def _join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def schema_of(name: str, tools: Iterable[dict]) -> Optional[dict]:
    """The input schema of the tool of this name among the tools of the turn, or None."""
    for t in tools or []:
        if isinstance(t, dict) and t.get("name") == name and isinstance(t.get("parameters"), dict):
            return t["parameters"]
    return None


def note(name: str, found: List[str]) -> str:
    """The app's short word to the model after a call whose arguments do not match."""
    what = "; ".join(found[:MAX_PROBLEMS]) + (f"; and {len(found) - MAX_PROBLEMS} more" if len(found) > MAX_PROBLEMS else "")
    return (f"The app did not run the tool {name}: {what}. Call the tool once more with arguments that match its "
            "parameters, or answer without the tool.")[:600]


def problem_note(call: Optional[dict], tools: Iterable[dict]) -> Optional[str]:
    """For a parsed tool call ({"name", "arguments"}) of a tool offered in this turn: the note when its arguments do
    not match the tool's schema, else None (also for no call, or a tool that is not offered: other rules see to it)."""
    if not call or not isinstance(call.get("name"), str):
        return None
    schema = schema_of(call["name"], tools)
    if schema is None:
        return None
    args = call.get("arguments")
    found = problems(args if isinstance(args, dict) else {}, {**schema, "type": "object"})
    return note(call["name"], found) if found else None


def dropped(response: dict, refuse) -> dict:
    """A model's (non-streamed) response, emptied when its answer is a tool call that refuse(text) gives a reason
    against: nothing of it is run or shown, and the app asks once more without tools."""
    text = ((response or {}).get("message") or {}).get("content") or ""
    if not refuse(text):
        return response
    return {**response, "message": {"role": "assistant", "content": ""}}
