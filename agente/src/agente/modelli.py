"""Formato di richieste e risposte dell'API, come in docs/contratti/messaggi.md (decisione 0011).

FastAPI usa questi modelli Pydantic per validare il JSON in ingresso: se la richiesta non è
conforme, il nostro codice non viene nemmeno chiamato e app.py la trasforma in 422
`richiesta_non_valida`. I campi in più vengono ignorati, così un campo nuovo mandato
dall'interfaccia non rompe l'agente.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class VoceCronologia(BaseModel):
    ruolo: Literal["utente", "assistente"]
    testo: str


class Richiesta(BaseModel):
    messaggio: str
    cronologia: list[VoceCronologia]

    @field_validator("messaggio")
    @classmethod
    def non_vuoto(cls, valore: str) -> str:
        if not valore.strip():
            raise ValueError("il messaggio è vuoto")
        return valore


class Fonte(BaseModel):
    # Campi ricavati dai passaggi di cerca_linee_guida (corrispondenza in docs/contratti/ricerca.md).
    numero: int
    documento: str
    # Titolo della direttiva (titolo_direttiva del passaggio); None per le parti introduttive.
    direttiva: str | None
    sezione: str
    pagina: int | None = None
    url: str | None = None
    estratto: str | None = None


class ChiamataStrumento(BaseModel):
    nome: str
    argomenti: dict[str, Any]
    esito: Literal["ok", "vuoto", "errore"]
    codice: str | None = None
    durata_ms: int
    risultato: dict[str, Any] | None = None


class Risposta(BaseModel):
    risposta: str
    fonti: list[Fonte] = Field(default_factory=list)
    strumenti: list[ChiamataStrumento] = Field(default_factory=list)
    citazioni_scartate: list[int] = Field(default_factory=list)
    limite_raggiunto: bool = False


class StatoModello(BaseModel):
    nome: str
    raggiungibile: bool


class Salute(BaseModel):
    stato: Literal["ok"] = "ok"
    modello: StatoModello
    server_mcp: dict[str, bool]


class DettaglioErrore(BaseModel):
    codice: str
    messaggio: str


class CorpoErrore(BaseModel):
    errore: DettaglioErrore
