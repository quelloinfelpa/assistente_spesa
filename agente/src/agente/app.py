"""API HTTP dell'agente per l'interfaccia web (contratto docs/contratti/messaggi.md, decisione 0011).

`POST /messaggio` esegue il grafo dell'agente (servizio.py); con `AGENTE_FINTO=1` usa invece le
risposte fisse, per provare l'interfaccia senza LM Studio.
"""

import logging

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI

from agente import risposte_fisse, salute, servizio
from agente.config import Impostazioni, leggi_impostazioni
from agente.errori import MESSAGGIO_ERRORE_INTERNO, ErroreAgente
from agente.modelli import CorpoErrore, DettaglioErrore, Richiesta, Risposta, Salute, StatoModello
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
