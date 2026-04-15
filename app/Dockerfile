# --- ESTÁGIO 1: BUILDER ---
FROM python:3.12-slim AS builder

# Evita arquivos .pyc
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Instala ferramentas de build necessárias para compilar pacotes
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Atualiza pip
RUN pip install --no-cache-dir --upgrade pip

# Copia requirements
COPY requirements.txt .

# INSTALAÇÃO OTIMIZADA:
# 1. Primeiro instalamos o Torch versão CPU (ECONOMIZA ~5GB)
# 2. Depois instalamos os demais pacotes
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r requirements.txt

# --- ESTÁGIO 2: RUNTIME (IMAGEM FINAL) ---
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Instala apenas as bibliotecas de runtime necessárias (como libpq para o postgres)
RUN apt-get update && apt-get install -y \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copia apenas os pacotes instalados do estágio builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copia o código fonte (O .dockerignore vai filtrar o lixo)
COPY . .

# Expõe a porta
EXPOSE 8501

# Healthcheck
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
