FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 AUDIT_DB_PATH=/tmp/pii_audit.db
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY rules.yaml pii_graph.py audit_store.py api.py ./
COPY static ./static
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
