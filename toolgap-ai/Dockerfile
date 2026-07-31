FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

COPY tests ./tests

RUN mkdir -p /app/.toolgap

EXPOSE 8000

CMD ["uvicorn", "toolgap_ai.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
