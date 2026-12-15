"""API del back-end: le conversazioni per l'interfaccia web.

Le rotte sono funzioni normali (def): FastAPI le esegue in un filo a parte, così l'attesa dell'agente
non ferma le altre richieste. Gli errori hanno sempre la forma {"errore": "testo in italiano"}.
"""

import logging
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import FastAPI, Path, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from starlette.exceptions import HTTPException

from backend.agente_remoto import ErroreAgente
from backend.archivio import Chat, ChatOccupata, ErroreDatabase, MessaggioSalvato
from backend.passi import UltimiPassi

log = logging.getLogger("backend")

TITOLO_PREDEFINITO = "Nuova conversazione"
TITOLO_AUTOMATICO = 50

CHAT_NON_TROVATA = "Conversazione non trovata."
CHAT_OCCUPATA = "L'assistente sta già rispondendo in questa conversazione. Attendere la risposta."
DATABASE_GIU = "Database non disponibile. Riprovare tra poco."
ERRORE_INTERNO = "Si è verificato un errore interno. Riprovare."
TURNO_SCADUTO = "La risposta è arrivata troppo tardi e non è stata salvata. Ripetere la domanda."

ERRORI_HTTP = {
    400: "Richiesta non leggibile.",
    404: "Percorso inesistente.",
    405: "Operazione non prevista su questo percorso.",
}


class RispostaJSON(JSONResponse):
    # Senza charset, Invoke-RestMethod di PowerShell 5.1 mostra "Ã¨" al posto di "è".
    media_type = "application/json; charset=utf-8"


def titolo_da_domanda(testo: str) -> str:
    """I primi 50 caratteri della domanda su una riga sola, con "…" se il resto è tagliato."""
    titolo = " ".join(testo.split())
    return titolo if len(titolo) <= TITOLO_AUTOMATICO else titolo[:TITOLO_AUTOMATICO].rstrip() + "…"


# ---------------- Forma di richieste e risposte (diventa lo schema OpenAPI) ----------------


def _salvabile(valore: str) -> str:
    # Pydantic rifiuta già le mezze emoji; il carattere NUL no, ma PostgreSQL non lo accetta.
    if "\x00" in valore:
        raise ValueError("contiene caratteri non validi")
    if not valore.strip():
        raise ValueError("non può essere vuoto")
    return valore


def _testo(massimo: int):
    """Testo senza spazi ai bordi, da 1 a `massimo` caratteri."""
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=massimo),
                     AfterValidator(_salvabile)]


class RichiestaTitolo(BaseModel):
    titolo: _testo(100)


class RichiestaMessaggio(BaseModel):
    messaggio: _testo(4000)


class RispostaErrore(BaseModel):
    errore: str = Field(description="messaggio in italiano")


class Fonte(BaseModel):
    numero: int = Field(description="citata nel testo come [numero]")
    documento: str
    direttiva: str | None
    sezione: str
    pagina: int | None
    url: str | None
    estratto: str | None


class StrumentoUsato(BaseModel):
    nome: str
    argomenti: dict[str, Any]
    esito: Literal["ok", "vuoto", "errore"]
    codice: str | None
    durata_ms: int
    risultato: Any


class Messaggio(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # si ricava da MessaggioSalvato

    ruolo: Literal["utente", "assistente", "errore"]
    testo: str
    fonti: list[Fonte]
    strumenti: list[StrumentoUsato]
    limite_raggiunto: bool
    data: datetime


class DatiChat(BaseModel):
    id: int
    titolo: str
    creata: datetime


class VoceChat(DatiChat):
    ultimo_messaggio: datetime | None = Field(description="null se la conversazione è vuota")


class ChatCompleta(DatiChat):
    in_corso: bool = Field(description="vero se l'assistente sta rispondendo")
    messaggi: list[Messaggio] = Field(description="in ordine cronologico")


class Scambio(BaseModel):
    domanda: Messaggio
    risposta: Messaggio


class Salute(BaseModel):
    stato: Literal["ok"]


class Avanzamento(BaseModel):
    passo: str | None = Field(description="ultimo passo dell'agente, null se non c'è un turno in corso")


def _errori(*codici: int) -> dict:
    return {codice: {"model": RispostaErrore} for codice in codici}


def _titolo(titolo: str | None) -> str:
    return TITOLO_PREDEFINITO if titolo is None else titolo


def _dati(chat: Chat) -> DatiChat:
    return DatiChat(id=chat.id, titolo=_titolo(chat.titolo), creata=chat.creata)


def _messaggio(salvato: MessaggioSalvato) -> Messaggio:
    return Messaggio.model_validate(salvato)


# ---------------- Il 422 in italiano ----------------


def _motivo(errore: dict) -> str:
    tipo, dove = errore["type"], errore["loc"]
    if dove[0] == "path":
        return "l'identificativo della conversazione deve essere un numero intero"
    campo = f"il campo «{dove[-1]}»"
    if tipo == "json_invalid":
        return "il JSON non è valido"
    if tipo == "missing":
        return f"manca {campo}" if len(dove) > 1 else "manca il corpo"
    if tipo in ("model_attributes_type", "model_type"):
        return "il corpo deve essere un oggetto JSON"
    if tipo == "string_type":
        return f"{campo} deve essere un testo"
    if tipo == "string_too_short":
        return f"{campo} non può essere vuoto"
    if tipo == "string_too_long":
        return f"{campo} può avere al massimo {errore['ctx']['max_length']} caratteri"
    if tipo == "string_unicode":
        return f"{campo} contiene caratteri non validi"
    if tipo == "value_error":
        return f"{campo} {errore['ctx']['error']}"
    return "i dati inviati non sono nella forma prevista"


# ---------------- L'applicazione ----------------

IdChat = Annotated[int, Path(description="identificativo della conversazione")]


class _ChatInesistente(Exception):
    pass


class _TurnoScaduto(Exception):
    pass


def crea_app(archivio, agente) -> FastAPI:
    """`archivio` come ArchivioPostgres, `agente` come AgenteRemoto: i test passano quelli finti."""
    app = FastAPI(
        title="Back-end dell'assistente per la spesa",
        description="Conversazioni e messaggi. Le domande vanno all'agente; gli errori restano nella conversazione.",
        version="1.0.0",
        default_response_class=RispostaJSON,
    )
    passi = UltimiPassi()

    def errore(richiesta: Request, stato: int, testo: str, headers=None) -> JSONResponse:
        log.warning("errore %s %s stato=%d: %s", richiesta.method, richiesta.url.path, stato, testo)
        return RispostaJSON({"errore": testo}, status_code=stato, headers=headers)

    @app.exception_handler(RequestValidationError)
    def dati_non_validi(richiesta: Request, e: RequestValidationError):
        return errore(richiesta, 422, f"Richiesta non valida: {_motivo(e.errors()[0])}.")

    @app.exception_handler(HTTPException)
    def errore_http(richiesta: Request, e: HTTPException):
        return errore(richiesta, e.status_code, ERRORI_HTTP.get(e.status_code, "Richiesta non valida."), e.headers)

    @app.exception_handler(ErroreDatabase)
    def database_giu(richiesta: Request, e: ErroreDatabase):
        log.warning("database: %s", e)
        return errore(richiesta, 503, DATABASE_GIU)

    @app.exception_handler(_ChatInesistente)
    def chat_inesistente(richiesta: Request, e: _ChatInesistente):
        return errore(richiesta, 404, CHAT_NON_TROVATA)

    @app.exception_handler(ChatOccupata)
    def chat_occupata(richiesta: Request, e: ChatOccupata):
        return errore(richiesta, 409, CHAT_OCCUPATA)

    @app.exception_handler(_TurnoScaduto)
    def turno_scaduto(richiesta: Request, e: _TurnoScaduto):
        return errore(richiesta, 409, TURNO_SCADUTO)

    @app.exception_handler(ErroreAgente)
    def errore_agente(richiesta: Request, e: ErroreAgente):
        return errore(richiesta, e.stato, str(e))

    @app.exception_handler(Exception)
    def errore_imprevisto(richiesta: Request, e: Exception):
        # Il dettaglio non va al browser: lo scrive uvicorn nei log.
        return errore(richiesta, 500, ERRORE_INTERNO)

    def esistente(valore):
        if valore is None or valore is False:
            raise _ChatInesistente
        return valore

    def fallisci(chat_id: int, turno_id: str, testo: str) -> None:
        if archivio.fallisci(chat_id, turno_id, testo) is None:
            raise _TurnoScaduto

    @app.get("/salute", response_model=Salute, summary="Il servizio è acceso")
    def salute():
        return Salute(stato="ok")

    @app.post("/chat", status_code=201, response_model=DatiChat, responses=_errori(503),
              summary="Crea una conversazione")
    def crea():
        log.info("richiesta crea")
        return _dati(archivio.crea())

    @app.get("/chat", response_model=list[VoceChat], responses=_errori(503),
             summary="Elenca le conversazioni, la più recente prima")
    def elenca():
        log.info("richiesta elenca")
        return [VoceChat(id=v.id, titolo=_titolo(v.titolo), creata=v.creata, ultimo_messaggio=v.ultimo_messaggio)
                for v in archivio.elenca()]

    @app.get("/chat/{chat_id}", response_model=ChatCompleta, responses=_errori(404, 422, 503),
             summary="Legge una conversazione")
    def leggi(chat_id: IdChat):
        log.info("richiesta leggi")
        chat, messaggi = esistente(archivio.leggi(chat_id))
        return ChatCompleta(**_dati(chat).model_dump(), in_corso=chat.in_corso,
                            messaggi=[_messaggio(m) for m in messaggi])

    @app.patch("/chat/{chat_id}", response_model=DatiChat, responses=_errori(400, 404, 422, 503),
               summary="Rinomina una conversazione")
    def rinomina(chat_id: IdChat, richiesta: RichiestaTitolo):
        log.info("richiesta rinomina")
        return _dati(esistente(archivio.rinomina(chat_id, richiesta.titolo)))

    @app.delete("/chat/{chat_id}", status_code=204, response_class=Response,
                responses=_errori(404, 409, 422, 503), summary="Elimina una conversazione e i suoi messaggi")
    def elimina(chat_id: IdChat):
        log.info("richiesta elimina")
        esistente(archivio.elimina(chat_id))
        return Response(status_code=204)

    @app.post("/chat/{chat_id}/messaggi", response_model=Scambio,
              responses=_errori(400, 404, 409, 422, 500, 502, 503, 504), summary="Invia un messaggio",
              description="Salva la domanda, chiama l'agente, salva e restituisce la risposta. Se l'agente non "
                          "risponde (503, 504) o risponde male (502), l'errore resta nella conversazione.")
    def invia(chat_id: IdChat, richiesta: RichiestaMessaggio):
        log.info("richiesta messaggio")
        turno = esistente(archivio.inizia_turno(chat_id, richiesta.messaggio, titolo_da_domanda(richiesta.messaggio)))
        # Da qui la chat è occupata: ogni uscita deve liberarla, o la pagina resterebbe in attesa.
        # Con qualunque esito anche l'ultimo passo sparisce (finally esterno: copre concludi e fallisci).
        try:
            try:
                esito = agente.invia(richiesta.messaggio, turno.cronologia,
                                     al_passo=lambda testo: passi.scrivi(chat_id, testo))
                risposta = archivio.concludi(chat_id, turno.turno_id, esito)
            except ErroreAgente as e:
                fallisci(chat_id, turno.turno_id, str(e))
                raise
            except ErroreDatabase:
                raise  # l'occupazione scade da sola
            except Exception as e:
                log.error("errore imprevisto durante il turno", exc_info=e)
                fallisci(chat_id, turno.turno_id, ERRORE_INTERNO)
                raise
        finally:
            passi.cancella(chat_id)
        if risposta is None:
            raise _TurnoScaduto
        log.info("risposta strumenti=%s", [s["nome"] for s in esito.strumenti])
        if esito.citazioni_scartate:
            log.info("citazioni scartate dall'agente: %s", list(esito.citazioni_scartate))
        return Scambio(domanda=_messaggio(turno.domanda), risposta=_messaggio(risposta))

    @app.get("/chat/{chat_id}/avanzamento", response_model=Avanzamento, responses=_errori(422),
             summary="Ultimo passo dell'agente nella conversazione",
             description="Mentre l'agente lavora, il testo dell'ultimo passo ricevuto (decisione 0015); null se "
                         "non c'è un turno in corso o la conversazione non esiste. Non legge il database.")
    def avanzamento(chat_id: IdChat):
        # Nessuna riga di log: la pagina la chiama ogni secondo e il passo può contenere la domanda.
        return Avanzamento(passo=passi.leggi(chat_id))

    return app
