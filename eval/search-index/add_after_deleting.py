"""Adding passages to a search index after most of it was deleted. By hand, not part of the test run:

  cd backend
  python ../eval/search-index/add_after_deleting.py check [minutes=5] [processes=3]   14 rounds of adding and deleting
  python ../eval/search-index/add_after_deleting.py check 5 3 --chromadb-alone        the same without StarkLLM's code
  python ../eval/search-index/add_after_deleting.py times [1000 10000 50000]          how long a rebuild takes

check: each process makes new collections in a temporary folder: one passage that stays, then 14 times 100 passages are
added and deleted again. It prints how many processes ended by themselves. Unused memory is filled on macOS and Linux,
which shows a fault far sooner; Windows has no such switch here, so give it more minutes. No model and no network."""
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROUNDS, SECONDS, DIM = 14, 20, 384


def _service(folder):
    """The engine's own search index on `folder`."""
    sys.path.insert(0, os.getcwd())
    os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)
    from app.core.config import settings
    settings.CHROMA_PERSIST_DIRECTORY = folder
    from app.core import chroma_store
    from app.services import rag_service as rag_module
    rag_module.protection.vector_mode = lambda: "chroma"
    service = rag_module.RAGService.__new__(rag_module.RAGService)
    service.chroma_client = chroma_store.open_chroma(folder, maintained=True)
    service._index_lock, service._moves_checked = threading.RLock(), None
    chroma_store.set_compactor(service.compact_collection)
    return service


def _round_child(folder, alone):
    import numpy as np
    rnd = random.Random(0)
    vectors = [np.array([[rnd.random() for _ in range(DIM)] for _ in range(100)], dtype=np.float32).tolist()
               for _ in range(ROUNDS)]
    if alone:
        import chromadb
        client = chromadb.PersistentClient(path=folder, settings=chromadb.config.Settings(anonymized_telemetry=False))
        open_, drop = client.get_or_create_collection, client.delete_collection
    else:
        service = _service(folder)
        open_, drop = service._open_or_create, service.chroma_client.delete_collection
    end, n = time.time() + SECONDS, 0
    with open(os.path.join(folder, "log"), "w", buffering=1) as log:
        while time.time() < end:
            n += 1
            name = f"user_1_workspace_{n}"
            c = open_(name)
            c.add(ids=["keep"], embeddings=vectors[0][:1], documents=["k"], metadatas=[{"source": "a"}])
            for r in range(ROUNDS):
                ids = [f"d{r}_{j}" for j in range(100)]
                log.write(f"{n} adding {r + 1}\n")
                c.add(ids=ids, embeddings=vectors[r], documents=["t"] * 100, metadatas=[{"source": "b"}] * 100)
                log.write(f"{n} deleting {r + 1}\n")
                c.delete(where={"source": "b"})
            assert c.count() == 1
            drop(name)
        log.write(f"{n} end\n")
    os._exit(0)


def check(minutes, processes, alone):
    env = dict(os.environ, MallocScribble="1", MallocPreScribble="1", MALLOC_PERTURB_="85")
    end, results, lock = time.time() + minutes * 60, [], threading.Lock()

    def worker():
        while time.time() < end:
            folder = tempfile.mkdtemp(prefix="add_after_deleting_")
            done = subprocess.run([sys.executable, os.path.abspath(__file__), "_child", folder, "alone" if alone else "app"],
                                  env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            try:
                last = open(os.path.join(folder, "log")).read().split("\n")[-2].split(" ", 1)
            except (OSError, IndexError):
                last = ["0", "before the first round"]
            with lock:
                results.append((done.returncode, int(last[0]), last[1]))
                if done.returncode == 1:
                    print(done.stderr.decode(errors="replace")[-600:])
            shutil.rmtree(folder, ignore_errors=True)

    threads = [threading.Thread(target=worker) for _ in range(processes)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    ended = [r for r in results if r[0] not in (0, 1)]
    print(f"{sys.platform}, {'ChromaDB alone' if alone else 'with StarkLLM'}: {len(results)} processes, "
          f"{sum(r[1] for r in results)} collections of {ROUNDS} rounds, {len(ended)} ended by themselves, "
          f"{sum(r[0] == 1 for r in results)} other errors")
    for code, n, where in ended:
        print(f"  exit code {code}, collection {n}, {where}")
    return 1 if [r for r in results if r[0]] else 0


def times(sizes):
    """One more than half of the index is deleted; then 10 passages are added. Meanwhile another thread searches."""
    import numpy as np
    for live in sizes:
        folder = tempfile.mkdtemp(prefix="add_after_deleting_")
        service = _service(folder)
        rnd = np.random.default_rng(1)
        c, total = service._open_or_create("user_1_workspace_1"), 2 * live + 1
        for i in range(0, total, 5000):
            n = min(5000, total - i)
            c.add(ids=[f"p{j}" for j in range(i, i + n)], embeddings=rnd.random((n, DIM), dtype=np.float32).tolist(),
                  documents=["A passage of a letter. " * 30] * n, metadatas=[{"source": "a", "page": j} for j in range(i, i + n)])
        for i in range(live, total, 5000):
            c.delete(ids=[f"p{j}" for j in range(i, min(i + 5000, total))])
        from app.core import chroma_store, index_adding
        with chroma_store.WRITE_LOCK:
            chroma_store._dead.clear()
            start = time.monotonic()
            dead = index_adding.deleted_places(c.inner)
            counting = time.monotonic() - start
        stop, waits = threading.Event(), []

        def search():
            reader = service._open_or_create("user_1_workspace_1")
            while not stop.is_set():
                began = time.monotonic()
                reader.query(query_embeddings=rnd.random((1, DIM)).tolist(), n_results=10)
                waits.append(time.monotonic() - began)
                time.sleep(0.05)
        t = threading.Thread(target=search)
        t.start()
        before, start = c.inner.id, time.monotonic()
        ten = dict(embeddings=rnd.random((10, DIM)).tolist(), documents=["new"] * 10, metadatas=[{"source": "n"}] * 10)
        c.add(ids=[f"n{j}" for j in range(10)], **ten)
        took, start = time.monotonic() - start, time.monotonic()
        c.add(ids=[f"m{j}" for j in range(10)], **ten)
        plain = time.monotonic() - start
        stop.set()
        t.join()
        assert c.inner.id != before and c.count() == live + 20, (c.count(), dead)
        print(f"{live} passages alive, {dead} deleted: counting {counting * 1000:.0f} ms, adding 10 with the rebuild "
              f"{took:.1f} s, the next 10 {plain * 1000:.0f} ms; {len(waits)} searches meanwhile, the longest "
              f"{max(waits) * 1000:.0f} ms", flush=True)
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args[:1] == ["_child"]:
        _round_child(args[1], args[2] == "alone")
    elif args[:1] == ["check"]:
        sys.exit(check(float((args + ["5"])[1]) if len(args) > 1 else 5, int(args[2]) if len(args) > 2 else 3,
                       "--chromadb-alone" in sys.argv))
    elif args[:1] == ["times"]:
        times([int(a) for a in args[1:]] or [1000, 10000, 50000])
    else:
        print(__doc__)
    os._exit(0)                                      # timers of the engine may still wait
