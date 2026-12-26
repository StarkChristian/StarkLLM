FROM python:3.11-slim

WORKDIR /app

# Install system dependencies required for OCR and audio. OCR reads the ten languages of the app's interface, as the
# Windows and macOS engine packages do (backend/app/services/ocr_languages.py BUNDLED)
RUN apt-get update && apt-get install -y \
    build-essential \
    libpoppler-cpp-dev \
    pkg-config \
    poppler-utils \
    ffmpeg \
    tesseract-ocr \
    tesseract-ocr-deu \
    tesseract-ocr-fra \
    tesseract-ocr-spa \
    tesseract-ocr-ita \
    tesseract-ocr-por \
    tesseract-ocr-rus \
    tesseract-ocr-tur \
    tesseract-ocr-ara \
    tesseract-ocr-fas \
    tesseract-ocr-chi-sim \
    tesseract-ocr-jpn \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# onnxruntime reports nothing to its maker (app/core/onnx_quiet.py), also while the image is built
ENV ORT_DISABLE_TELEMETRY=1

# Install Python dependencies: every package and every package it needs, each checked against its hashes
# (requirements.lock is made from requirements.txt; see the head of requirements.txt)
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

# The search reranker's model ships inside the image: it is not fetched from the internet on the user's PC at first
# start (no network connection the user did not ask for, and search works offline from the first minute)
ENV STARKLLM_RERANKER_DIR=/opt/starkllm-models
RUN python -c "from flashrank import Ranker; Ranker(model_name='ms-marco-TinyBERT-L-2-v2', cache_dir='/opt/starkllm-models')" \
    && test -d /opt/starkllm-models/ms-marco-TinyBERT-L-2-v2 \
    && rm -rf /root/.cache/Microsoft /tmp/.ses

# Nothing that a library writes for itself is shipped (an identifier, waiting events): every copy of the image would start
# with the same one
RUN ! find / -xdev \( -path /proc -o -path /sys \) -prune -o \( -iname deviceid -o -ipath '*/Microsoft/DeveloperTools/*' \) -print | grep .

# Copy application code
COPY ./app /app/app

# Copy Alembic migration files
COPY alembic.ini .
COPY alembic/ ./alembic/

# Run Alembic migrations then start the server.
# `mkdir -p data` ensures the DB directory exists even on a fresh volume.
CMD ["sh", "-c", "mkdir -p data && python -c 'from app.db.session import engine, Base; import app.db.models; Base.metadata.create_all(bind=engine)' && alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
