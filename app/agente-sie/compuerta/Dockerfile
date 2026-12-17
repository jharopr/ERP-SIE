FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=America/Lima
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN useradd --create-home compuerta && mkdir -p /data && chown compuerta /data
USER compuerta
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=5 CMD python -I -S -c "import socket; s=socket.create_connection(('127.0.0.1',8000),4); s.sendall(b'GET /vivo HTTP/1.0\\r\\n\\r\\n'); assert b' 200 ' in s.recv(64)"
CMD ["uvicorn", "app.main:app_desde_entorno", "--factory", "--host", "0.0.0.0", "--port", "8000"]
