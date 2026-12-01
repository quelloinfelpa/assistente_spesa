"""Controlli per GET /salute: LM Studio e server MCP raggiungibili?

Servono solo per la diagnosi: /salute risponde 200 anche se tutto è spento (contratto 0011),
così l'avvio di Docker Compose non dipende da LM Studio. Ogni controllo ha un timeout breve
e i controlli girano in parallelo, quindi /salute risponde in pochi secondi anche nel caso peggiore.
"""

import logging
from typing import Any

import anyio
import httpx
from mcp import Client

logger = logging.getLogger(__name__)

TIMEOUT_CONTROLLO_S = 2.0


async def modello_raggiungibile(
    lmstudio_url: str, modello: str, transport: httpx.AsyncBaseTransport | None = None
) -> bool:
    """Vero se LM Studio risponde su /models e tra i modelli c'è quello configurato.

    /models è l'endpoint compatibile OpenAI che elenca i modelli disponibili; se il modello
    configurato non c'è, POST /messaggio fallirebbe comunque con `modello_non_raggiungibile`.
    `transport` serve solo ai test, per simulare LM Studio senza rete.
    """
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_CONTROLLO_S, transport=transport) as client:
            risposta = await client.get(f"{lmstudio_url}/models")
            risposta.raise_for_status()
            return any(voce.get("id") == modello for voce in risposta.json().get("data", []))
    except Exception as eccezione:
        logger.info("LM Studio non raggiungibile su %s: %r", lmstudio_url, eccezione)
        return False


async def server_mcp_raggiungibile(server: Any) -> bool:
    """Vero se il server MCP risponde alla richiesta di elenco degli strumenti.

    `server` è l'URL streamable HTTP (es. http://mcp_prodotti:8001/mcp); i test passano
    direttamente un'istanza del server, che il client MCP collega in memoria.
    """
    try:
        with anyio.fail_after(TIMEOUT_CONTROLLO_S):
            async with Client(server) as client:
                await client.list_tools()
        return True
    except Exception as eccezione:
        logger.info("Server MCP non raggiungibile (%s): %r", server, eccezione)
        return False


async def controlla_tutto(
    lmstudio_url: str, modello: str, server_mcp: dict[str, Any]
) -> tuple[bool, dict[str, bool]]:
    """Esegue tutti i controlli in parallelo; restituisce (modello raggiungibile, stato di ogni server MCP)."""
    esiti: dict[str, bool] = {}

    async def _modello() -> None:
        esiti["__modello__"] = await modello_raggiungibile(lmstudio_url, modello)

    async def _server(nome: str, indirizzo: Any) -> None:
        esiti[nome] = await server_mcp_raggiungibile(indirizzo)

    async with anyio.create_task_group() as gruppo:
        gruppo.start_soon(_modello)
        for nome, indirizzo in server_mcp.items():
            gruppo.start_soon(_server, nome, indirizzo)

    modello_ok = esiti.pop("__modello__")
    return modello_ok, {nome: esiti[nome] for nome in server_mcp}
