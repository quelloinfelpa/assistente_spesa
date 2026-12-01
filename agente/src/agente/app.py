"""API HTTP dell'agente per l'interfaccia web (contratto docs/contratti/messaggi.md, decisione 0011)."""

import logging

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from agente import risposte_fisse, salute
from agente.config import leggi_impostazioni
from agente.errori import MESSAGGIO_ERRORE_INTERNO, ErroreAgente
from agente.modelli import CorpoErrore, DettaglioErrore, Richiesta, Risposta, Salute, StatoModello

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


@app.post("/messaggio", response_model=Risposta)
async def messaggio(richiesta: Richiesta) -> Risposta:
    # PROVVISORIO: al posto del ciclo LangGraph, risposte fisse per provare l'interfaccia.
    return risposte_fisse.rispondi(richiesta)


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
