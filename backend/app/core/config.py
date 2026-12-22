import os
from app.core import onnx_quiet  # noqa: F401  (first: see there)
from app.core import secret_key
from pydantic_settings import BaseSettings

# The libraries the engine uses can report usage to their makers; StarkLLM never allows that, wherever it runs
# (docker-compose.yml sets the same variables). setdefault: a developer may still choose otherwise on purpose.
for _name, _value in (("ANONYMIZED_TELEMETRY", "False"), ("HF_HUB_DISABLE_TELEMETRY", "1"), ("DO_NOT_TRACK", "1"),
                      ("RAGAS_DO_NOT_TRACK", "true"),
                      # speech models come through Python's own connections, which the privacy switch can end; hf-xet
                      # (Rust) opens its own, past the network layer
                      ("HF_HUB_DISABLE_XET", "1")):
    os.environ.setdefault(_name, _value)

class Settings(BaseSettings):
    PROJECT_NAME: str = "StarkLLM"
    VERSION: str = "2.9.0-beta.1"  # shown by /health; keep equal to the released app version
    
    # API settings
    API_V1_STR: str = "/api/v1"
    
    # CORS
    BACKEND_CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost",
    ]

    # Knowledge Base — mounted Docker volume path
    KB_DATA_DIR: str = "/kb_data"
    KB_AUTO_SYNC_INTERVAL_SECONDS: int = int(os.getenv("KB_AUTO_SYNC_INTERVAL_SECONDS", "30"))
    KB_SYNC_DEBOUNCE_SECONDS: int = int(os.getenv("KB_SYNC_DEBOUNCE_SECONDS", "3"))

    # Watched folders for letters (services/watch_service.py): how often they are looked at, and how long a new file
    # must keep its size before it is imported (a scanner may still be writing it)
    WATCH_INTERVAL_SECONDS: int = int(os.getenv("STARKLLM_WATCH_INTERVAL_SECONDS", "5"))
    WATCH_STABLE_SECONDS: int = int(os.getenv("STARKLLM_WATCH_STABLE_SECONDS", "4"))
    
    # Auth. The default is a published example: outside development the engine uses a key of its own instead,
    # made on its first start and kept in data/engine-secret.key (core/secret_key.py, #576)
    SECRET_KEY: str = "starkllm_research_beta_secure_fallback_key_2026_change_in_production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7 # 7 days
    
    # Database
    SQLITE_URL: str = "sqlite:///./data/starkllm.db"
    
    # Vector DB
    CHROMA_PERSIST_DIRECTORY: str = "data/chroma"
    
    # LLM Settings (Ollama on Host)
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434")
    DEFAULT_TEXT_MODEL: str = os.getenv("DEFAULT_TEXT_MODEL", "qwen2.5:7b")
    DEFAULT_VISION_MODEL: str = os.getenv("DEFAULT_VISION_MODEL", "llava")
    # Tesseract languages for photos and scans, joined with "+"; missing ones are skipped with a warning. The user's
    # choice in Settings (data/ocr_settings.json) wins; English and German are bundled, others are downloaded on request.
    OCR_LANGUAGES: str = os.getenv("OCR_LANGUAGES", "eng+deu")
    DEFAULT_EMBEDDING_MODEL: str = os.getenv("DEFAULT_EMBEDDING_MODEL", "nomic-embed-text")
    # Thinking models (qwen3, deepseek-r1, ...) write a hidden draft first; with a token limit that draft can use the
    # whole budget and leave no answer. Off by default; OLLAMA_THINK=true turns it on (only for models that support it).
    OLLAMA_THINK: bool = os.getenv("OLLAMA_THINK", "false").lower() in ("1", "true", "yes")
    # The wait for the model's first word (2.8.1, MSI 10 Dec 2026: an Ollama reload hung with "timed out waiting for
    # llama-server to start" and the chat showed nothing for 23 minutes, then an empty answer). After
    # MODEL_LOADING_NOTICE_SECONDS without a word the page shows "The model is loading…"; after
    # FIRST_TOKEN_TIMEOUT_SECONDS the request is given up and asked once more, then the answer fails with a message
    # (llm_service._stream_response).
    MODEL_LOADING_NOTICE_SECONDS: float = float(os.getenv("MODEL_LOADING_NOTICE_SECONDS", "20"))
    FIRST_TOKEN_TIMEOUT_SECONDS: float = float(os.getenv("FIRST_TOKEN_TIMEOUT_SECONDS", "180"))
    
    # Paths for uploads
    UPLOAD_DIR: str = "data/uploads"

    # Protection at rest (B6) and encrypted backups (B7): state of the protection, scratch space for decrypted copies
    PROTECTION_DIR: str = "data/protection"
    SECURE_INDEX_DIR: str = "data/secure_index"   # the encrypted search index (vector_mode "secure")
    TEMP_DIR: str = "data/tmp"
    
    # RAG Chunking configuration
    RAG_CHUNKING_STRATEGY: str = "semantic"  # "semantic", "recursive", "fixed"
    RAG_SEMANTIC_THRESHOLD: float = 0.45
    RAG_CHUNK_SIZE: int = 700
    RAG_CHUNK_OVERLAP: int = 100
    
    # RAG Improvements
    RAG_QUERY_REWRITING: bool = False
    RAG_MAX_CONTEXT_CHARS: int = 8000

    # Context window (services/context_budget.py): the largest window a model gets, in tokens. The real size per model
    # is min(this, the model's own limit, what fits in the video memory); PCs without a graphics card stay at 16384.
    CONTEXT_MAX_TOKENS: int = int(os.getenv("STARKLLM_CONTEXT_MAX", "32768") or 32768)
    # an upper bound for the chat history by count, only against loading huge chats from the database; the token budget
    # (context_budget) decides how much of it the model sees. 60 cut facts from turn 2-4 by turn 36 although the window
    # still had room (MSI long-chat test, 9 Dec 2026), so the count no longer limits ordinary chats.
    CHAT_HISTORY_MAX_MESSAGES: int = 400
    # a local trace of every chat answer for testers (services/chat_trace.py, #563): sizes, names and times, never text;
    # written only to this folder of the engine and read only by the account itself. Off unless set or turned on in
    # Settings > Chat.
    CHAT_TRACE: bool = os.getenv("STARKLLM_CHAT_TRACE", "") == "1"
    CHAT_TRACE_DIR: str = "data/traces"
    # answers per trace file; a full file moves to user-<id>.1.jsonl (the one before it goes), so the newest
    # CHAT_TRACE_LINES to 2 x CHAT_TRACE_LINES answers are kept. A long test session sets it higher (#639).
    CHAT_TRACE_LINES: int = max(10, int(os.getenv("STARKLLM_CHAT_TRACE_LINES", "") or 200))
    
    # Advanced RAG
    RAG_HYBRID_SEARCH: bool = True
    RAG_KEYWORD_SCAN_LIMIT: int = 20000  # max chunks scored by the lexical (BM25-style) branch per query
    RAG_CONTEXT_COMPRESSION: bool = True
    
    class Config:
        case_sensitive = True

settings = Settings()
if not settings.SECRET_KEY.strip():
    # sessions would be signed with nothing: anyone could make one
    raise RuntimeError("SECRET_KEY is empty. Set a random key of your own in .env (docs/docker.md), or remove the line.")
# no published example key outside development: "set", "example" (STARKLLM_ENV=development) or "stored"
settings.SECRET_KEY, SECRET_KEY_SOURCE = secret_key.settle(settings.SECRET_KEY, os.path.dirname(settings.UPLOAD_DIR) or "data")
