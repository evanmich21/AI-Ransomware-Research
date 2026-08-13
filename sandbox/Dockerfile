FROM python:3.10-slim
WORKDIR /app
COPY defense/ ./defense/
COPY actions/ ./actions/
RUN pip install --no-cache-dir watchdog cryptography
CMD ["python", "defense/file_monitor.py"]
 