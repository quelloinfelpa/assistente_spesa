FROM python:3.14-slim

# uv con versione fissata, copiato dall'immagine ufficiale (decisione 0010).
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    HF_HOME=/opt/huggingface \
    PATH="/app/.venv/bin:$PATH"

# Strati dal più stabile al più variabile, così una modifica al codice non riscarica 1,5 GB.
# 1. Dipendenze (PyTorch solo CPU, specifica §7). La cache di uv è montata solo durante il build:
#    copiata nell'immagine aggiungerebbe 1,4 GB.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project

# 2. Modello di embedding con revisione fissata; poi si lavora offline.
COPY src/mcp_linee_guida/__init__.py src/mcp_linee_guida/embedding.py src/mcp_linee_guida/
RUN PYTHONPATH=src python -c "from mcp_linee_guida.embedding import scarica; scarica()"

# 3. PDF del corpus (decisione 0013): se l'impronta SHA-256 non coincide il build si ferma
#    con il nome del file e dell'indirizzo.
COPY corpus.toml ./
COPY src/mcp_linee_guida/configurazione.py src/mcp_linee_guida/scarica.py src/mcp_linee_guida/
RUN PYTHONPATH=src python -m mcp_linee_guida.scarica

# 4. Codice.
COPY README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

# Nel container il server ascolta su tutte le interfacce, così gli altri container lo raggiungono.
# Soglie dalla taratura dell'11/12 (docs/mcp_linee_guida/taratura.md, specifica §3.5).
ENV HF_HUB_OFFLINE=1 \
    MCP_LINEE_GUIDA_HOST=0.0.0.0 \
    MCP_LINEE_GUIDA_PORT=8002 \
    SOGLIA_ASSOLUTA=0.69 \
    MARGINE_RELATIVO=0.05
EXPOSE 8002

CMD ["mcp-linee-guida"]
