
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

LABEL description="Illiquid Asset Valuation and Uncertainty Calibration Engine"

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV VALUATION_DATA_MODE=demo

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1=14.2.0-19 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY src/ ./src/
COPY tests/ ./tests/
COPY scripts/run_demo.py ./scripts/run_demo.py

COPY models/residual_model.json ./models/
COPY models/residual_metadata.json ./models/
COPY models/residual_calibration.json ./models/

RUN mkdir -p data/demo data/processed data/temp

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
