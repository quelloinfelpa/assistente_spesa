# Immagine del back-end. Si costruisce dalla cartella web/: docker build -f backend/Dockerfile .
FROM python:3.13-slim

# Log subito visibili, niente file .pyc nell'immagine.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Prima le librerie: se cambia solo il codice, Docker riusa questo passo.
COPY backend/requirements.txt ./backend/
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend ./backend

CMD ["python", "-m", "backend"]
