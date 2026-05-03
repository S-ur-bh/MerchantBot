FROM python:3.11-slim

WORKDIR /app

COPY vera_bot/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY vera_bot/ ./vera_bot/
COPY dataset/ ./dataset/

WORKDIR /app/vera_bot

EXPOSE 8080
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
