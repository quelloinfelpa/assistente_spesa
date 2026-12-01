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

# Nel container il server ascolta su tutte le interfacce, così gli altri container lo raggiungono.
# PROVVISORIO: soglie per il motore con passaggi fissi; i valori veri arrivano dalla taratura (fase 4).
ENV PATH="/app/.venv/bin:$PATH" \
    MCP_LINEE_GUIDA_HOST=0.0.0.0 \
    MCP_LINEE_GUIDA_PORT=8002 \
    SOGLIA_ASSOLUTA=0.3 \
    MARGINE_RELATIVO=0.10
EXPOSE 8002

CMD ["mcp-linee-guida"]
