FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/backend

RUN apt-get update \
    && apt-get install --no-install-recommends -y libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt

COPY backend/app /app/backend/app
COPY ai_engine /app/ai_engine
COPY cv_engine /app/cv_engine

RUN useradd --system --uid 10001 --create-home frost \
    && mkdir -p /app/backend/.frostsight/uploads /app/backend/.frostsight/events \
    && chown -R frost:frost /app/backend/.frostsight

USER frost

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8000"]
