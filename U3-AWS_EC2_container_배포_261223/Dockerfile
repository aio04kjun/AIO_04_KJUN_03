FROM python:3.12-slim

WORKDIR /app

COPY requirement.txt .
RUN awk '/^(fastapi|pydantic|uvicorn)==/' requirement.txt > /tmp/app-requirements.txt \
    && python -m pip install --no-cache-dir -r /tmp/app-requirements.txt \
    && rm /tmp/app-requirements.txt

COPY main.py .

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
