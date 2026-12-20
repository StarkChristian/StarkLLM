"""Temporary: a tool call, a reply held to a schema and a chat with qwen3:4b, as today and with the ended thought."""
import json, sys, time, urllib.request
sys.path.insert(0, "engine/backend")
ENDED = "The question is clear.\n\nConsidering the limited time by the user, I have to give the solution based on the thinking directly now.\n"
TOOLS = [{"type": "function", "function": {"name": n, "description": d, "parameters": {"type": "object", "properties": p, "required": list(p)}}} for n, d, p in (
    ("open_url", "Open a web address", {"url": {"type": "string"}}),
    ("click", "Click an element by its number", {"element": {"type": "integer"}}),
    ("type_text", "Type text into a field", {"element": {"type": "integer"}, "text": {"type": "string"}}),
    ("finish", "End the task with the answer for the user", {"answer": {"type": "string"}}))]
FORMAT = {"type": "object", "properties": {"action": {"type": "string", "enum": ["open", "click", "type", "finish"]}, "ref": {"type": "integer"}, "text": {"type": "string"}, "reason": {"type": "string"}}, "required": ["action", "ref", "text", "reason"]}
SYS = {"role": "system", "content": "You do a task in a web browser, one step at a time. Choose exactly one next step."}
PAGE = "Task: {t}\n\nThe page now:\nhttps://shop.example/\n[1] link Home\n[2] text field Search\n[3] button Search\n[4] link Cart (1)\nDelivery in Germany takes 3 days."
ASKS = {"click": "Open the cart.", "type": "Search the shop for a red umbrella.", "finish": "How long does delivery in Germany take?"}
OLD = [{"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "click", "arguments": {"element": 4}}}]}, {"role": "tool", "content": "The cart is open: 1 umbrella, 12.50 EUR.", "tool_name": "click"}]
for model in sys.argv[1:]:
    for way in ("today", "ended"):
        for kind, extra in (("tools", {"tools": TOOLS}), ("after a tool", {"tools": TOOLS}), ("schema", {"format": FORMAT})):
            for name, t in ASKS.items():
                if kind == "after a tool" and name != "click": continue
                msgs = [SYS, {"role": "user", "content": PAGE.format(t="Open the cart and tell me the price." if kind == "after a tool" else t)}] + (OLD if kind == "after a tool" else [])
                body = {"model": model, "messages": msgs, "stream": False, "think": False, "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 900}, **extra}
                if way == "ended":
                    body.update(think=True, messages=msgs + [{"role": "assistant", "content": "", "thinking": ENDED}])
                began = time.time()
                try:
                    d = json.loads(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1500).read())
                    m = d["message"]
                    print("PROBE", model, way, "|", kind, "|", name, "|", round(time.time() - began, 1), "s", d.get("eval_count"), "tokens | tool:", json.dumps([c["function"] for c in m.get("tool_calls") or []])[:200], "| content:", repr(m.get("content"))[:260], "| thought:", len(m.get("thinking") or ""), flush=True)
                except Exception as e:
                    print("PROBE", model, way, kind, name, "ERROR", e, getattr(e, "read", lambda: b"")()[:200], flush=True)
