#!/usr/bin/env python3
"""Shared helpers of the eval jobs: one part of a question list, and the CPU a run ran on.

A part keeps a follow-up question with the question it follows, so each part can be asked on its own:

    pick_part(questions, "2/3", parent_key="followup_of")   # StarkEval-1 (run_app.py --part 2/3)
    python3 -I parts.py scenarios kit/backend 1/2           # ids of backend/scenarios, for run.py --only

Parts are contiguous runs of whole groups (a question and its follow-ups), as even in size as the groups allow; the
parts 1/N .. N/N together hold every question once. Only the standard library.
"""
import os
import platform
import sys


def parse_part(spec):
    """'2/3' -> (2, 3); '' or None -> (1, 1)."""
    if not spec:
        return 1, 1
    k, _, n = str(spec).partition("/")
    k, n = int(k), int(n)
    if not 1 <= k <= n:
        raise ValueError("part must be K/N with 1 <= K <= N, not %r" % spec)
    return k, n


def groups(items, id_key="id", parent_key="followup_of"):
    """Whole groups in list order: a question with every question that follows it (directly or further down)."""
    root, order, out = {}, [], {}
    for q in items:
        p = q.get(parent_key)
        r = root.get(p, q[id_key]) if p else q[id_key]
        root[q[id_key]] = r
        if r not in out:
            out[r] = []
            order.append(r)
        out[r].append(q)
    return [out[r] for r in order]


def pick_part(items, spec, id_key="id", parent_key="followup_of"):
    """The questions of part K of N (see the module text)."""
    k, n = parse_part(spec)
    gs = groups(items, id_key, parent_key)
    total = sum(map(len, gs))
    picked, seen = [], 0
    for g in gs:
        # a group belongs to the part its first question falls in, counted over all questions
        if (seen * n) // max(total, 1) + 1 == k:
            picked.extend(g)
        seen += len(g)
    return picked


def cpu_model():
    """The CPU's model name (Linux /proc/cpuinfo, else what platform knows), for the result rows."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine() or "unknown"


def _scenario_ids(backend, spec):
    sys.path.insert(0, os.path.abspath(backend))
    from scenarios.questions import QUESTIONS  # noqa: E402
    return [q["id"] for q in pick_part(QUESTIONS, spec, parent_key="after")]


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "scenarios":
        sys.exit("usage: parts.py scenarios <backend dir> K/N")
    print(",".join(_scenario_ids(sys.argv[2], sys.argv[3])))
