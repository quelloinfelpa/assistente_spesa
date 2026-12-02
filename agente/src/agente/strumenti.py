"""Strumenti del turno: involucro attorno a ogni strumento MCP (specifica del grafo, punto 3).

L'involucro è il punto in cui il codice, non il modello, costruisce la traccia per l'interfaccia
(nome, argomenti, esito, codice, durata, risultato) e numera i passaggi di cerca_linee_guida.
Non solleva mai eccezioni: un server che non risponde o un risultato malformato diventano un
errore esplicito, che il modello riceve e deve dichiarare (consegna 1.1.6).

Client MCP (decisione 0014): a ogni turno `carica_strumenti` chiede l'elenco degli strumenti ai server
con il `Client` dell'SDK `mcp` 2.x e converte ogni strumento MCP in uno strumento LangChain.
"""

import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any, Literal

import anyio
from langchain_core.tools import BaseTool, StructuredTool
from mcp import Client
from mcp.types import TextContent, Tool

from agente.fonti import numera_passaggi
from agente.modelli import ChiamataStrumento
from agente.registro import Registro

log = logging.getLogger(__name__)

# Una chiamata a uno strumento legge un catalogo locale o interroga Qdrant: 30 s bastano con ampio
# margine; oltre, il server è considerato non disponibile invece di consumare il tempo del turno.
TIMEOUT_CHIAMATA_S = 30.0

STRUMENTI_PRODOTTI = frozenset({"cerca_prodotto", "verifica_allergeni", "confronta_prodotti"})

# Codici che il contratto messaggi.md classifica come risultato vuoto, non come errore.
_CODICI_VUOTO = frozenset({"nessun_prodotto", "nessun_risultato"})

_MESSAGGI = {
    "strumento_non_disponibile": "Il server dello strumento non risponde: dichiaralo all'utente senza inventare il dato.",
    "errore_interno": "Lo strumento ha restituito un risultato non valido: dichiaralo all'utente senza inventare il dato.",
}


class ServerNonDisponibile(Exception):
    """Il server MCP non risponde (connessione rifiutata, timeout, errore di trasporto)."""


# Esegue lo strumento sul server e restituisce il JSON già decodificato.
Chiamata = Callable[[dict[str, Any]], Awaitable[Any]]


def _ha_struttura_di_errore(risultato: Any) -> bool:
    return (
        isinstance(risultato, dict)
        and risultato.get("esito") == "errore"
        and isinstance(risultato.get("errore"), dict)
        and isinstance(risultato["errore"].get("codice"), str)
    )


def esito_e_codice(risultato: Any) -> tuple[Literal["ok", "vuoto", "errore"], str | None]:
    """`esito` e `codice` della traccia secondo la tabella di messaggi.md.

    `None` significa che il server non ha risposto. Un risultato che non rispetta la struttura
    comune `esito` / `dati` / `errore` dei contratti viene trattato come errore interno.
    """
    if risultato is None:
        return "errore", "strumento_non_disponibile"
    if not isinstance(risultato, dict):
        return "errore", "errore_interno"
    if risultato.get("esito") == "ok":
        return "ok", None
    if not _ha_struttura_di_errore(risultato):
        return "errore", "errore_interno"
    codice = risultato["errore"]["codice"]
    return ("vuoto" if codice in _CODICI_VUOTO else "errore"), codice


def _errore_per_il_modello(codice: str) -> dict[str, Any]:
    return {"esito": "errore", "errore": {"codice": codice, "messaggio": _MESSAGGI[codice]}}


def avvolgi(nome: str, descrizione: str, schema: dict[str, Any], chiama: Chiamata, registro: Registro) -> StructuredTool:
    """Strumento LangChain che esegue `chiama` e registra la chiamata nel registro del turno.

    `schema` è lo schema JSON dei parametri dichiarato dal server MCP: arriva al modello così com'è.
    """

    async def esegui(**argomenti: Any) -> str:
        inizio = time.perf_counter()
        try:
            risultato = await chiama(argomenti)
        except ServerNonDisponibile:
            risultato = None
        durata_ms = round((time.perf_counter() - inizio) * 1000)

        esito, codice = esito_e_codice(risultato)
        registro.traccia.append(ChiamataStrumento(
            nome=nome,
            argomenti=argomenti,
            esito=esito,
            codice=codice,
            durata_ms=durata_ms,
            risultato=risultato if isinstance(risultato, dict) else None,
        ))

        if risultato is None:
            per_il_modello = _errore_per_il_modello("strumento_non_disponibile")
        elif codice == "errore_interno" and not _ha_struttura_di_errore(risultato):
            # Risposta malformata: il modello riceve il nostro errore. Un errore_interno dichiarato
            # dallo strumento (per esempio database non raggiungibile) arriva invece intatto.
            per_il_modello = _errore_per_il_modello("errore_interno")
        elif nome == "cerca_linee_guida" and esito == "ok":
            per_il_modello = numera_passaggi(registro, risultato)
        else:
            per_il_modello = risultato
        return json.dumps(per_il_modello, ensure_ascii=False)

    return StructuredTool(name=nome, description=descrizione, args_schema=schema, coroutine=esegui)


# --- Client MCP (decisione 0014) -----------------------------------------------------------------

def _decodifica(risultato: Any) -> Any:
    """JSON dello strumento: `structured_content` se c'è, altrimenti il primo contenuto testuale.

    I nostri server restituiscono un dict, che l'SDK manda in entrambe le forme. Un testo non JSON
    (per esempio un errore di validazione dell'SDK) passa così com'è: l'involucro lo registra come
    `errore_interno`.
    """
    if isinstance(risultato.structured_content, dict):
        return risultato.structured_content
    testo = next((c.text for c in risultato.content if isinstance(c, TextContent)), None)
    if testo is None:
        return None
    try:
        return json.loads(testo)
    except json.JSONDecodeError:
        return testo


def converti(indirizzo: Any, definizione: Tool, registro: Registro) -> StructuredTool:
    """Strumento LangChain da una definizione MCP: nome, descrizione e schema JSON del server.

    Ogni esecuzione apre un client nuovo verso `indirizzo` (URL, o istanza `MCPServer` nei test):
    i server sono senza sessione, quindi non c'è nulla da tenere aperto tra una chiamata e l'altra.
    """

    async def chiama(argomenti: dict[str, Any]) -> Any:
        try:
            with anyio.fail_after(TIMEOUT_CHIAMATA_S):
                async with Client(indirizzo) as client:
                    risultato = await client.call_tool(definizione.name, argomenti)
        except Exception as eccezione:
            # Connessione rifiutata, timeout, errore di trasporto (l'SDK li avvolge in un ExceptionGroup).
            log.warning("Strumento %s: server non disponibile (%r)", definizione.name, eccezione)
            raise ServerNonDisponibile(definizione.name) from eccezione
        return _decodifica(risultato)

    return avvolgi(definizione.name, definizione.description or "", definizione.input_schema, chiama, registro)


async def carica_strumenti(server: dict[str, Any], registro: Registro, timeout_s: float = 2.0) -> list[BaseTool]:
    """Strumenti di tutti i server che rispondono all'elenco entro `timeout_s`, chiesti in parallelo.

    I server che non rispondono finiscono in `registro.server_non_disponibili`, nell'ordine di `server`:
    il prompt dell'agente riceve una nota e la risposta una frase fissa (specifica del grafo, punto 3).
    """
    definizioni: dict[str, list[Tool]] = {}

    async def elenca(nome: str, indirizzo: Any) -> None:
        try:
            with anyio.fail_after(timeout_s):
                async with Client(indirizzo) as client:
                    definizioni[nome] = (await client.list_tools()).tools
        except Exception as eccezione:
            log.warning("Server MCP %s non disponibile (%s): %r", nome, indirizzo, eccezione)

    async with anyio.create_task_group() as gruppo:
        for nome, indirizzo in server.items():
            gruppo.start_soon(elenca, nome, indirizzo)

    strumenti: list[BaseTool] = []
    for nome, indirizzo in server.items():
        if nome not in definizioni:
            registro.server_non_disponibili.append(nome)
            continue
        strumenti.extend(converti(indirizzo, d, registro) for d in definizioni[nome])
    return strumenti
