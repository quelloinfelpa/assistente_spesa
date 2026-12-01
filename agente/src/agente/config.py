"""Configurazione dell'agente, letta solo da variabili d'ambiente (decisione 0010).

I valori predefiniti sono quelli validi dentro Docker Compose: LM Studio gira sull'host
(raggiunto con host.docker.internal), i server MCP sono altri servizi di Compose.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Impostazioni:
    lmstudio_url: str
    modello: str
    mcp_prodotti_url: str
    mcp_linee_guida_url: str
    host: str
    port: int


def leggi_impostazioni() -> Impostazioni:
    return Impostazioni(
        # Endpoint compatibile OpenAI di LM Studio: termina con /v1, come si aspetta ChatOpenAI.
        lmstudio_url=os.environ.get("LMSTUDIO_URL", "http://host.docker.internal:1234/v1").rstrip("/"),
        modello=os.environ.get("MODELLO", "google/gemma-4-e4b"),
        mcp_prodotti_url=os.environ.get("MCP_PRODOTTI_URL", "http://mcp_prodotti:8001/mcp"),
        # Porta 8002 come in docs/contratti/ricerca.md.
        mcp_linee_guida_url=os.environ.get("MCP_LINEE_GUIDA_URL", "http://mcp_linee_guida:8002/mcp"),
        host=os.environ.get("AGENTE_HOST", "127.0.0.1"),
        port=int(os.environ.get("AGENTE_PORT", "8000")),
    )
