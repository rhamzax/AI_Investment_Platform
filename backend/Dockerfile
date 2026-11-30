# Production image for the FastAPI backend (listens on 8000).
# API keys are NOT baked in: pass them at run time, e.g.
#   docker run -p 8000:8000 --env-file backend.env ai-investment-platform-backend
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
