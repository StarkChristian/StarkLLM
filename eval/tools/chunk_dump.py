"""Every piece of the engine's search index, without its text: id, file, page, a hash of the text and of the vector.
Run inside the engine container (docker exec), from /app: python /tmp/chunk_dump.py > dump.json
For the scenario A/A (eval/tools/scenario_trace.py): two engine starts read the same letters; this shows whether they
stored the same pieces with the same vectors."""
import hashlib
import json
import os
import struct
import sys

import chromadb

path = os.path.abspath(os.environ.get("CHROMA_PERSIST_DIRECTORY") or "data/chroma")
client = chromadb.PersistentClient(path=path, settings=chromadb.config.Settings(anonymized_telemetry=False))
out = {}
for col in client.list_collections():
    col = client.get_collection(col if isinstance(col, str) else col.name)
    got = col.get(include=["documents", "metadatas", "embeddings"])
    rows = []
    for i, doc, meta, emb in zip(got["ids"], got["documents"], got["metadatas"], got["embeddings"]):
        meta = meta or {}
        vec = [float(x) for x in emb] if emb is not None else []
        rows.append({
            "id": i,
            "file": os.path.basename(str(meta.get("source") or meta.get("file_path") or "")),
            "page": meta.get("page"), "chunk": meta.get("chunk_index"),
            "text": hashlib.sha256((doc or "").encode()).hexdigest()[:16], "chars": len(doc or ""),
            "vec": hashlib.sha256(struct.pack("%df" % len(vec), *vec)).hexdigest()[:16],
            "vec4": hashlib.sha256(",".join("%.4f" % x for x in vec).encode()).hexdigest()[:16],
            "v0": round(vec[0], 7) if vec else None,
        })
    out[col.name] = sorted(rows, key=lambda r: (r["file"], str(r["page"]), str(r["chunk"]), r["id"]))
json.dump(out, sys.stdout)
