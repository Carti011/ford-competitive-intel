# Imagem base oficial do Playwright — já tem Chromium e todas as dependências de sistema
FROM mcr.microsoft.com/playwright/python:v1.50.0-jammy

WORKDIR /app

# Instala dependências Python do scraper e do backend
COPY scraper/requirements.txt /tmp/scraper-req.txt
COPY backend/requirements.txt /tmp/backend-req.txt
RUN pip install --no-cache-dir \
    -r /tmp/scraper-req.txt \
    -r /tmp/backend-req.txt \
    && playwright install chromium --with-deps

# Copia o código fonte
COPY scraper/ scraper/
COPY backend/ backend/

WORKDIR /app/backend

EXPOSE 8080

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
