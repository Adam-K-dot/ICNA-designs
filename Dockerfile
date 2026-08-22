# Backup host: Hugging Face Spaces (free, 16GB RAM, no credit card).
# Only needed if you use Spaces instead of Render. Spaces expects port 7860.
FROM python:3.12-slim

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY . /app

EXPOSE 7860
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "7860"]
