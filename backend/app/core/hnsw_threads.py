"""ChromaDB's index writes on one thread on ARM (Apple Silicon, also Docker on a Mac).

ChromaDB (1.5.9, rust/segment/src/local_hnsw.rs apply_log_chunk) applies the new records of a write to its HNSW index in
parallel: one rayon task per passage, all calling hnswlib's addPoint/markDelete on the same graph at the same time.
On Apple Silicon this crashed the process now and then (SIGSEGV, EXC_BAD_ACCESS in chromadb_rust_bindings): the macOS
backend tests on 12 Dec 2026, and 2 of about 15 runs of tests/test_index_space.py in a loop on a GitHub macOS 15
runner, always with several rayon workers inside the same hnswlib insert. The Linux, Windows and Docker runs (x86) have
not shown it; hnswlib's graph updates lean on the stronger memory ordering of x86. Our own calls into ChromaDB are one
at a time (the thread that called waits); the parallelism is ChromaDB's own, and none of its settings turns it off
(hnsw:num_threads is not used there). Crashes of the same library on Apple Silicon are reported upstream
(chroma-core/chroma#7238 and the reports linked there); no version with a fix exists.

The rayon pool is the only one ChromaDB's local engine uses, and it reads RAYON_NUM_THREADS once, when it is first
used. With one thread the records are added one after another, which hnswlib does safely. Adding to the index is then
slower, but it is a small part of indexing next to the embedding of the passages."""
import os
import platform

ARM = ("arm64", "aarch64")


def one_writer_thread(machine: str = None, environ=None) -> bool:
    """Before ChromaDB first writes in this process: its index writes on one thread on ARM. A value the user set stays.
    Returns whether it was set now."""
    environ = os.environ if environ is None else environ
    machine = (machine or platform.machine() or "").lower()
    if machine not in ARM or environ.get("RAYON_NUM_THREADS"):
        return False
    environ["RAYON_NUM_THREADS"] = "1"
    return True
