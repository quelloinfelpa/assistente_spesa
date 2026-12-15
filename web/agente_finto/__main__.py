"""Avvio dell'agente finto: python -m agente_finto (porta 8000)."""

import os

import uvicorn

from agente_finto.app import crea_app

if __name__ == "__main__":
    # 127.0.0.1 sul PC; nel container AGENTE_HOST=0.0.0.0, altrimenti il back-end non lo raggiunge.
    uvicorn.run(crea_app(), host=os.environ.get("AGENTE_HOST", "").strip() or "127.0.0.1", port=8000)
