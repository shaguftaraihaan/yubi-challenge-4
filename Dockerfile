# Reproducible image: pinned base tag + fully pinned requirements (no network at run time).
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=0 \
    PYTHONPATH=/app/src \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY tests ./tests
COPY Makefile README.md SUBMISSION.md ./
RUN mkdir -p out

# default: train -> evaluate -> benchmark -> write out/report.html (~35 s)
CMD ["python", "-m", "voiceaudit", "run", "--out", "out"]
