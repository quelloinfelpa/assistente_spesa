FROM python:3.14-slim

# uv con versione fissata, copiato dall'immagine ufficiale (decisione 0010).
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# Prima le sole dipendenze (strato riusato finché uv.lock non cambia), poi il codice.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev

# Nel container l'API ascolta su tutte le interfacce, così l'interfaccia web la raggiunge.
# Indirizzi di LM Studio e dei server MCP: valori predefiniti in config.py, sovrascrivibili da .env.
ENV PATH="/app/.venv/bin:$PATH" \
    AGENTE_HOST=0.0.0.0 \
    AGENTE_PORT=8000
EXPOSE 8000

CMD ["agente"]
