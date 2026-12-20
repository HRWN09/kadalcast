# Lightweight serving image: FastAPI + ONNX Runtime (no PyTorch, ~400 MB)
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 KADALCAST_ROOT=/app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[dashboard]"
COPY artifacts ./artifacts
COPY forecast_out ./forecast_out
COPY dashboard ./dashboard
COPY docs ./docs
EXPOSE 8000 8501
CMD ["uvicorn", "kadalcast.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
