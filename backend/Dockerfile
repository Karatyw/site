FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8080
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 libgl1 libegl1 libgles2 libopengl0 libsm6 libxext6 libxrender1 libportaudio2 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --upgrade "pip==26.3.1" "setuptools==84.2.1" \
    && pip install --no-cache-dir -r requirements.txt && pip check \
    && python -c "import cv2, mediapipe, numpy; assert hasattr(mediapipe.tasks.vision, 'HandLandmarker')"
RUN useradd --create-home --uid 10001 appuser
COPY --chown=appuser:appuser . .
RUN python scripts/download_model.py && chown -R appuser:appuser /app/models
USER appuser
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/api/health',timeout=3)"
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT} --limit-concurrency 32 --timeout-keep-alive 5"]
