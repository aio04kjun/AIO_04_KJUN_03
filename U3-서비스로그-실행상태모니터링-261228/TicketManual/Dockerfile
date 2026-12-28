FROM python:3.13-slim
LABEL ticket40.lesson="manual-v2"
WORKDIR /app
COPY booking.py .
RUN mkdir -p /tickets && chown 10001:10001 /tickets
USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "booking.py"]