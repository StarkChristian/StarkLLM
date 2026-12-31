# The base is pinned by digest (python:3.11-slim on Debian 13, of 24 Nov 2026): a new base system is a change of its own,
# measured with eval/poor-scans. apt still installs Debian 13's current packages; the check after them stops the build
# when Tesseract leaves 5.5 or a reading file is not the pinned one.
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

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
    tesseract-ocr-hin \
    tesseract-ocr-ind \
    tesseract-ocr-tur \
    tesseract-ocr-ara \
    tesseract-ocr-fas \
    tesseract-ocr-chi-sim \
    tesseract-ocr-jpn \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Tesseract 5.5 as in the macOS engine, and its reading files: the same tessdata_fast files, byte for byte, as
# packaging/macos/build-tesseract.sh (which names Russian, Hindi and Indonesian by their git id) (tessdata.sha256).
# The build stops on any other.
COPY tessdata.sha256 /tmp/tessdata.sha256
RUN cd /usr/share/tesseract-ocr/5/tessdata && tr -d "\r" < /tmp/tessdata.sha256 | sha256sum --strict -c - \
    && tesseract --version 2>&1 | head -n 1 | grep -E '^tesseract 5\.5\.' \
    && rm /tmp/tessdata.sha256

# onnxruntime reports nothing to its maker (app/core/onnx_quiet.py), also while the image is built
ENV ORT_DISABLE_TELEMETRY=1

# Install Python dependencies
COPY requirements.txt .
# current pip and setuptools first (the base image brings older ones)
RUN pip install --no-cache-dir --upgrade "pip>=26.2" "setuptools>=84.1" \
    && pip install --no-cache-dir -r requirements.txt

# The licence text of the GPL programs inside piper-tts stays in the image (source offer: NOTICE, docs/source-offer.md)
RUN python -c "import importlib.metadata as md; t = [f for f in md.distribution('piper-tts').files if f.name == 'COPYING' and 'licenses' in f.parts]; assert t and 'GNU GENERAL PUBLIC LICENSE' in t[0].read_text(encoding='utf-8'), 'the GPL text of piper-tts is missing'"

# The search reranker's model ships inside the image: it is not fetched from the internet on the user's PC at first
# start (no network connection the user did not ask for, and search works offline from the first minute)
ENV STARKLLM_RERANKER_DIR=/opt/starkllm-models
RUN python -c "from flashrank import Ranker; Ranker(model_name='ms-marco-TinyBERT-L-2-v2', cache_dir='/opt/starkllm-models')" \
    && test -d /opt/starkllm-models/ms-marco-TinyBERT-L-2-v2 \
    && rm -rf /root/.cache/Microsoft /tmp/.ses

# Nothing that a library writes for itself is shipped (an identifier, waiting events): every copy of the image would start
# with the same one
RUN ! find / -xdev \( -path /proc -o -path /sys \) -prune -o \( -iname deviceid -o -ipath '*/Microsoft/DeveloperTools/*' \) -print | grep .

# The source offer for the GPL and LGPL parts (the same text as the section of NOTICE; backend/tests/test_source_offer.py)
COPY SOURCE-OFFER.txt /usr/share/doc/starkllm/SOURCE-OFFER.txt
RUN test -s /usr/share/doc/starkllm/SOURCE-OFFER.txt

# The German and the English voice: not in git, fetched here (before the code, so that a code change does not fetch
# them again), pinned and checked by their SHA-256 (tools/setup_voices.py); checked once more after the code is in
COPY tools/setup_voices.py /tmp/setup_voices.py
RUN mkdir -p /app/app && python /tmp/setup_voices.py /app/app

# Copy application code
COPY ./app /app/app
RUN python /tmp/setup_voices.py /app/app && rm /tmp/setup_voices.py

# Copy Alembic migration files
COPY alembic.ini .
COPY alembic/ ./alembic/

# Run Alembic migrations then start the server.
# `mkdir -p data` ensures the DB directory exists even on a fresh volume.
CMD ["sh", "-c", "mkdir -p data && python -c 'from app.db.session import engine, Base; import app.db.models; Base.metadata.create_all(bind=engine)' && alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
