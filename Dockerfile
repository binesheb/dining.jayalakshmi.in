FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend /app/backend
COPY website /app/website
RUN chmod 0755 /app && chmod -R a+rX /app/backend /app/website && find /app/backend /app/website -type d -exec chmod 0755 {} + && find /app/backend /app/website -type f -exec chmod 0644 {} +
USER 65534:65534
RUN python -c "from backend.main import app; from pathlib import Path; assert Path('/app/website/index.html').read_text(); assert Path('/app/website/kiosk.html').read_text()"
CMD ["uvicorn","backend.main:app","--host","0.0.0.0","--port","8000"]
