# Immagine del front-end. Si costruisce dalla cartella web/: docker build -f frontend/Dockerfile .
FROM python:3.13-slim

# Log subito visibili, niente file .pyc nell'immagine.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Prima le librerie: se cambia solo il codice, Docker riusa questo passo.
COPY frontend/requirements.txt ./frontend/
RUN pip install --no-cache-dir -r frontend/requirements.txt

COPY frontend ./frontend

CMD ["python", "-m", "frontend"]
