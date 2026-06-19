FROM python:3.11-slim

# Dependências de sistema para Pillow/onnxruntime do rembg
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Baixa o modelo do rembg na build (evita download na primeira requisição)
RUN python -c "from rembg import new_session; new_session('u2net')"

COPY app.py .

EXPOSE 5000

# gunicorn com 1 worker e timeout alto (processamento de imagem é pesado)
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--timeout", "120", "app:app"]
