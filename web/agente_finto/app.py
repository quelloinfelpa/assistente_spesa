"""Servizio HTTP dell'agente finto, secondo docs/contratti/messaggi.md.

Lo scenario si sceglie scrivendo una parola chiave nel messaggio (specifica, §9). Testi e prodotti
sono segnaposto: nessun valore nutrizionale né esito di allergene che possa sembrare vero.
"""

import time
from typing import Literal

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

ETICHETTA = "**[AGENTE FINTO]**"
PRODOTTO_A = {"codice_a_barre": "0000000000001", "nome": "Prodotto A", "marca": "Marca di esempio"}


class Voce(BaseModel):
    ruolo: Literal["utente", "assistente"]
    testo: str


class Richiesta(BaseModel):
    messaggio: str
    cronologia: list[Voce]

    @field_validator("messaggio")
    @classmethod
    def _non_vuoto(cls, valore: str) -> str:
        if not valore.strip():
            raise ValueError("il messaggio non può essere vuoto")
        return valore


def _strumento(nome: str, argomenti: dict, risultato: dict | None, esito: str = "ok", codice: str | None = None) -> dict:
    return {"nome": nome, "argomenti": argomenti, "esito": esito, "codice": codice, "durata_ms": 120,
            "risultato": risultato}


def _risposta(testo: str, turni: int, fonti=(), strumenti=(), limite: bool = False) -> dict:
    return {
        "risposta": f"{ETICHETTA} {testo}\n\n_(turni ricevuti: {turni})_",
        "fonti": list(fonti),
        "strumenti": list(strumenti),
        "citazioni_scartate": [],
        "limite_raggiunto": limite,
    }


def _errore(stato: int, codice: str, messaggio: str) -> JSONResponse:
    return JSONResponse(status_code=stato, content={"errore": {"codice": codice, "messaggio": messaggio}})


def _allergie(turni: int) -> dict:
    tabella = ("Tabella di esempio:\n\n| Prodotto | Esito |\n|---|---|\n"
               "| Prodotto A | non verificabile |\n| Prodotto B | non verificabile |")
    return _risposta(tabella, turni, strumenti=[
        _strumento("cerca_prodotto", {"nome": "prodotto"}, {"esito": "ok", "dati": {"prodotti": [PRODOTTO_A]}}),
        _strumento("verifica_allergeni", {"codice_a_barre": "0000000000001", "allergeni": ["allergene di esempio"]},
                   {"esito": "ok", "dati": {"prodotto": PRODOTTO_A, "risultati": [
                       {"allergene": "allergene di esempio", "categoria": None, "esito": "non verificabile",
                        "campo": None, "motivo": "allergene non riconosciuto"}]}}),
    ])


def _linee_guida(turni: int) -> dict:
    fonte = {"numero": 1, "documento": "Documento di esempio", "direttiva": "Direttiva di esempio",
             "sezione": "Sezione di esempio", "pagina": 1, "url": None, "estratto": "Testo segnaposto del passaggio."}
    return _risposta("Testo segnaposto con una citazione [1].", turni, fonti=[fonte], strumenti=[
        _strumento("cerca_linee_guida", {"query": "esempio"}, {"esito": "ok", "dati": {}})])


def _vuoto(turni: int) -> dict:
    errore = {"codice": "nessun_prodotto", "messaggio": "Nessun prodotto trovato per 'esempio'"}
    return _risposta("La ricerca di esempio non ha trovato prodotti.", turni, strumenti=[
        _strumento("cerca_prodotto", {"nome": "esempio"}, {"esito": "errore", "errore": errore},
                   "vuoto", "nessun_prodotto")])


def _non_disponibile(turni: int) -> dict:
    return _risposta("Uno strumento di esempio non è disponibile.", turni, strumenti=[
        _strumento("cerca_prodotto", {"nome": "esempio"}, None, "errore", "strumento_non_disponibile")])


SCENARI = (("allerg", _allergie), ("linee guida", _linee_guida), ("vuoto", _vuoto),
           ("non disponibile", _non_disponibile))


def crea_app(attesa_lenta: float = 20) -> FastAPI:
    """L'app; attesa_lenta = secondi di attesa dello scenario «lento»."""
    app = FastAPI(title="Agente finto", version="1.0.0")

    @app.exception_handler(RequestValidationError)
    def richiesta_non_valida(_richiesta, _dettagli):
        return _errore(422, "richiesta_non_valida", "Richiesta non conforme al contratto dei messaggi.")

    @app.get("/salute")
    def salute():
        return {"stato": "ok", "modello": {"nome": "nessuno (agente finto)", "raggiungibile": False},
                "server_mcp": {}}

    @app.post("/messaggio")
    def messaggio(richiesta: Richiesta):
        testo = richiesta.messaggio.lower()
        turni = sum(v.ruolo == "utente" for v in richiesta.cronologia)
        if "errore modello" in testo:
            return _errore(503, "modello_non_raggiungibile",
                           "Il modello linguistico non risponde: verificare che LM Studio sia avviato. [agente finto]")
        if "rotto" in testo:
            return {"fonti": [], "strumenti": []}
        if "lento" in testo:
            time.sleep(attesa_lenta)
            return _risposta("Risposta arrivata dopo una lunga attesa.", turni)
        for parola, scenario in SCENARI:
            if parola in testo:
                return scenario(turni)
        if "limite" in testo:
            return _risposta("Mi sono fermato al numero massimo di passaggi.", turni, limite=True)
        return _risposta("Risposta di esempio, con un **elenco**:\n\n- prima voce\n- seconda voce", turni)

    return app
