FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH="/app/src:/app"
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /var/lib/crevatec
ENV CREVATEC_INVENTORY_DB=/var/lib/crevatec/inventory.db \
    CREVATEC_AUTH_REQUIRED=true \
    CREVATEC_ALLOWED_HOSTS="*"
EXPOSE 8000
CMD ["uvicorn", "webapp.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
