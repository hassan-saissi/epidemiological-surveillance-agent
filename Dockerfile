FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY pyproject.toml README.md ./
COPY configs ./configs
COPY src ./src
COPY frontend ./frontend
COPY data/sample ./data/sample
RUN pip install -e . && mkdir -p data/raw data/processed

EXPOSE 8000 8501
CMD ["uvicorn", "surveillance.api.routes:app", "--host", "0.0.0.0", "--port", "8000"]
