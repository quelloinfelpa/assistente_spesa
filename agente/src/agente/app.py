"""API HTTP dell'agente per l'interfaccia web (contratto docs/contratti/messaggi.md, decisione 0011).

`POST /messaggio` esegue il grafo dell'agente (servizio.py); con `AGENTE_FINTO=1` usa invece le
risposte fisse, per provare l'interfaccia senza LM Studio. `POST /messaggio/flusso` fa lo stesso turno
ma invia in NDJSON i passi mentre avvengono e per ultima la stessa risposta (decisione 0015).
"""

import json
import logging
from collections.abc import AsyncIterator

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse

from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI

from agente import risposte_fisse, salute, servizio
from agente.config import Impostazioni, leggi_impostazioni
from agente.errori import MESSAGGIO_ERRORE_INTERNO, ErroreAgente
from agente.modelli import CorpoErrore, DettaglioErrore, Richiesta, Risposta, Salute, StatoModello
from agente.passi import Passo
from agente.registro import Registro
from agente.strumenti import carica_strumenti

logger = logging.getLogger(__name__)

app = FastAPI(title="agente", description="Assistente per la scelta consapevole di prodotti alimentari")


def _corpo_errore(stato_http: int, codice: str, messaggio: str) -> JSONResponse:
    corpo = CorpoErrore(errore=DettaglioErrore(codice=codice, messaggio=messaggio))
    return JSONResponse(status_code=stato_http, content=corpo.model_dump())


@app.exception_handler(RequestValidationError)
async def _richiesta_non_valida(_: Request, eccezione: RequestValidationError) -> JSONResponse:
    """Il 422 standard di FastAPI ha il formato {"detail": [...]}: lo riportiamo al formato del contratto."""
    primo = eccezione.errors()[0] if eccezione.errors() else {}
    campo = ".".join(str(parte) for parte in primo.get("loc", ()) if parte != "body")
    dove = f" (campo '{campo}')" if campo else ""
    return _corpo_errore(422, "richiesta_non_valida", f"Richiesta non valida{dove}: controllare il formato del messaggio.")


@app.exception_handler(ErroreAgente)
async def _errore_agente(_: Request, eccezione: ErroreAgente) -> JSONResponse:
    return _corpo_errore(eccezione.stato_http, eccezione.codice, eccezione.messaggio)


@app.exception_handler(Exception)
async def _errore_imprevisto(_: Request, eccezione: Exception) -> JSONResponse:
    logger.error("Errore imprevisto", exc_info=eccezione)
    return _corpo_errore(500, "errore_interno", MESSAGGIO_ERRORE_INTERNO)


def crea_modello(impostazioni: Impostazioni) -> BaseChatModel:
    """Client verso l'endpoint compatibile OpenAI di LM Studio.

    LM Studio non controlla la chiave, ma il client OpenAI ne vuole una. Temperatura 0 per casi di
    prova ripetibili; nessun nuovo tentativo automatico, così un LM Studio spento diventa subito 503.
    """
    return ChatOpenAI(
        base_url=impostazioni.lmstudio_url,
        api_key="lm-studio",
        model=impostazioni.modello,
        temperature=0,
        timeout=impostazioni.tempo_massimo,
        max_retries=0,
    )


def crea_caricatore(impostazioni: Impostazioni) -> servizio.Caricatore:
    """Strumenti del turno chiesti ai due server MCP (decisione 0014); chi non risponde va nel registro."""
    server = {"mcp_prodotti": impostazioni.mcp_prodotti_url, "mcp_linee_guida": impostazioni.mcp_linee_guida_url}

    async def carica(registro: Registro) -> list[BaseTool]:
        return await carica_strumenti(server, registro)

    return carica


@app.post("/messaggio", response_model=Risposta)
async def messaggio(richiesta: Richiesta) -> Risposta:
    impostazioni = leggi_impostazioni()
    if impostazioni.agente_finto:
        return risposte_fisse.rispondi(richiesta)
    return await servizio.rispondi(
        richiesta,
        modello=crea_modello(impostazioni),
        caricatore=crea_caricatore(impostazioni),
        impostazioni=impostazioni,
    )


def riga(evento: Passo | Risposta) -> bytes:
    """Una riga NDJSON: un oggetto JSON in UTF-8 (lettere accentate così come sono) terminato da a capo."""
    if isinstance(evento, Passo):
        oggetto = {"tipo": "passo", "fase": evento.fase, "testo": evento.testo}
    else:
        oggetto = {"tipo": "risposta", "risposta": evento.model_dump()}
    return (json.dumps(oggetto, ensure_ascii=False) + "\n").encode("utf-8")


def _riga_errore(stato_http: int, codice: str, messaggio: str) -> bytes:
    oggetto = {"tipo": "errore", "stato": stato_http, "errore": {"codice": codice, "messaggio": messaggio}}
    return (json.dumps(oggetto, ensure_ascii=False) + "\n").encode("utf-8")


async def _righe(eventi: AsyncIterator[Passo | Risposta]) -> AsyncIterator[bytes]:
    """Passi e risposta in righe NDJSON; un errore diventa l'ultima riga.

    Lo stato HTTP (200) e gli header partono con la prima riga: un errore che arriva dopo non può più
    cambiare lo stato, quindi viaggia nella riga finale con il suo stato e lo stesso corpo di POST /messaggio.
    """
    try:
        async for evento in eventi:
            yield riga(evento)
    except ErroreAgente as errore:
        yield _riga_errore(errore.stato_http, errore.codice, errore.messaggio)
    except Exception as errore:
        logger.error("Errore imprevisto durante il flusso", exc_info=errore)
        yield _riga_errore(500, "errore_interno", MESSAGGIO_ERRORE_INTERNO)
    finally:
        # Se il client chiude la connessione a metà, il turno (e il grafo) si ferma qui.
        await eventi.aclose()


@app.post("/messaggio/flusso", response_class=StreamingResponse)
async def messaggio_flusso(richiesta: Richiesta) -> StreamingResponse:
    impostazioni = leggi_impostazioni()
    if impostazioni.agente_finto:
        eventi = risposte_fisse.esegui_turno(richiesta)
    else:
        eventi = servizio.esegui_turno(
            richiesta,
            modello=crea_modello(impostazioni),
            caricatore=crea_caricatore(impostazioni),
            impostazioni=impostazioni,
        )
    return StreamingResponse(_righe(eventi), media_type="application/x-ndjson")


@app.get("/salute", response_model=Salute)
async def stato_salute() -> Salute:
    impostazioni = leggi_impostazioni()
    modello_ok, server_mcp = await salute.controlla_tutto(
        impostazioni.lmstudio_url,
        impostazioni.modello,
        {"mcp_prodotti": impostazioni.mcp_prodotti_url, "mcp_linee_guida": impostazioni.mcp_linee_guida_url},
    )
    return Salute(modello=StatoModello(nome=impostazioni.modello, raggiungibile=modello_ok), server_mcp=server_mcp)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    impostazioni = leggi_impostazioni()
    uvicorn.run(app, host=impostazioni.host, port=impostazioni.port)


if __name__ == "__main__":
    main()
