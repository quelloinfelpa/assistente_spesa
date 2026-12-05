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
# Il catalogo generato da `costruisci` (decisione sul catalogo, punto 5): il codice lo cerca in
# /app/data/catalogo.json. I dati grezzi da cui deriva restano nel repository, non nell'immagine.
COPY data/catalogo.json ./data/catalogo.json

# Nel container il server ascolta su tutte le interfacce, così gli altri container lo raggiungono.
ENV PATH="/app/.venv/bin:$PATH" \
    MCP_PRODOTTI_HOST=0.0.0.0 \
    MCP_PRODOTTI_PORT=8001
EXPOSE 8001

CMD ["mcp-prodotti"]
