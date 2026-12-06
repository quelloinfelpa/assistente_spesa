"""Server del front-end: la pagina (statico/) e il proxy /api/... verso il back-end.

Il browser parla solo con questo server: pagina e chiamate hanno la stessa origine (niente CORS) e
l'indirizzo del back-end resta nella configurazione, non nel codice della pagina.
"""

import logging
import mimetypes
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from frontend.contratto import ammessa, carica_contratto, operazioni

log = logging.getLogger("frontend")

CARTELLA_STATICA = Path(__file__).resolve().parent / "statico"

# Secondi in più rispetto a quelli concessi all'agente: l'errore "fuori tempo" del back-end, salvato
# nella conversazione, deve arrivare al browser prima che il proxy smetta di aspettare.
MARGINE_PROXY = 30

NON_DISPONIBILE = "Operazione non disponibile."
BACKEND_GIU = "Back-end non raggiungibile: controllare che sia avviato."
BACKEND_FUORI_TEMPO = "Il back-end non ha risposto in tempo."
BACKEND_ILLEGGIBILE = "Risposta del back-end non leggibile."
ERRORE_INTERNO = "Errore interno del front-end."

# La risposta del modello non è fidata: anche se qualcosa sfuggisse alla pulizia dell'HTML, il browser
# non esegue script scritti nella pagina e non carica nulla da altri siti.
INTESTAZIONI = {
    "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
                               "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-cache",
}

# Su Windows il tipo si legge anche dal registro, che a volte dice text/plain per .js: il browser
# rifiuterebbe i moduli e la pagina resterebbe vuota.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")


def attesa_proxy(agente_timeout: int) -> httpx.Timeout:
    return httpx.Timeout(agente_timeout + MARGINE_PROXY, connect=5)


def _errore(stato: int, testo: str) -> JSONResponse:
    return JSONResponse({"errore": testo}, status_code=stato, media_type="application/json; charset=utf-8")


def crea_app(client_backend: httpx.Client, contratto: dict | None = None) -> FastAPI:
    """`client_backend` ha già l'indirizzo del back-end; senza `contratto` si usa la copia salvata."""
    ammesse = operazioni(carica_contratto() if contratto is None else contratto)
    app = FastAPI(title="Front-end dell'assistente", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def aggiungi_intestazioni(richiesta: Request, prosegui):
        risposta = await prosegui(richiesta)
        risposta.headers.update(INTESTAZIONI)
        return risposta

    @app.exception_handler(HTTPException)
    def errore_http(richiesta: Request, e: HTTPException):
        return _errore(e.status_code, NON_DISPONIBILE)

    @app.exception_handler(Exception)
    def errore_imprevisto(richiesta: Request, e: Exception):
        # Il dettaglio non va al browser: lo scrive uvicorn nei log.
        return _errore(500, ERRORE_INTERNO)

    # async perché il corpo si legge solo così; la chiamata al back-end è sincrona, in un thread a parte.
    @app.api_route("/api/{percorso:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def proxy(richiesta: Request):
        metodo = richiesta.method
        # Dal percorso completo, perché il parametro di Starlette perde un "a capo" finale.
        destinazione = richiesta.scope["path"].removeprefix("/api")
        if not ammessa(ammesse, metodo, destinazione):
            log.warning("fuori contratto metodo=%s percorso=%r", metodo, destinazione)
            return _errore(404, NON_DISPONIBILE)

        corpo = await richiesta.body()
        intestazioni = {"content-type": richiesta.headers["content-type"]} if "content-type" in richiesta.headers else {}
        try:
            r = await run_in_threadpool(client_backend.request, metodo, destinazione, content=corpo or None,
                                        headers=intestazioni)
        except httpx.RequestError as e:
            if isinstance(e, httpx.TimeoutException) and not isinstance(e, httpx.ConnectTimeout):
                stato, testo = 504, BACKEND_FUORI_TEMPO
            elif isinstance(e, httpx.TransportError):
                stato, testo = 503, BACKEND_GIU
            else:
                stato, testo = 502, BACKEND_ILLEGGIBILE
            log.warning("inoltro non riuscito metodo=%s percorso=%s codice=%d: %s", metodo, destinazione, stato,
                        type(e).__name__)
            return _errore(stato, testo)

        log.info("inoltro metodo=%s percorso=%s codice=%d", metodo, destinazione, r.status_code)
        return Response(r.content, status_code=r.status_code, media_type=r.headers.get("content-type"))

    # Per ultima, così /api/... ha la precedenza. html=True: "/" è index.html.
    app.mount("/", StaticFiles(directory=CARTELLA_STATICA, html=True), name="pagina")
    return app
