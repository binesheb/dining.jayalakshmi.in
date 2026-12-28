FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend /app/backend
COPY website /app/website
USER 65534
CMD ["uvicorn","backend.main:app","--host","0.0.0.0","--port","8000"]
