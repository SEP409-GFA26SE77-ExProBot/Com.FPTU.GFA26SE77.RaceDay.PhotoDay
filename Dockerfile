# RaceDay Photo OCR service (FastAPI + YOLOv8n + PaddleOCR)
# Build from SEP_Service_Photo root:
#   docker build -t raceday-photo-ocr .
# Or with CUDA torch (only if host has GPU + nvidia-container-toolkit and >1GB VRAM):
#   docker build --build-arg TORCH_INDEX_URL=https://download.pytorch.org/whl/cu124 -t raceday-photo-ocr .

FROM python:3.11-slim

ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    FLAGS_use_mkldnn=0 \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True \
    HOST=0.0.0.0 \
    PORT=8089

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY src/requirements.txt ./requirements.txt

# Install torch/torchvision first from TORCH_INDEX_URL (CPU by default)
# so ultralytics does not pull multi-GB CUDA wheels on small-disk/small-VRAM VPS.
RUN pip install --no-cache-dir --upgrade pip \
    && if [ -n "$TORCH_INDEX_URL" ]; then \
         pip install --no-cache-dir --index-url "$TORCH_INDEX_URL" torch torchvision; \
       fi \
    && pip install --no-cache-dir -r requirements.txt

COPY src/ .

EXPOSE 8089

HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=12 \
    CMD curl -fsS http://127.0.0.1:8089/healthz >/dev/null || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8089"]
