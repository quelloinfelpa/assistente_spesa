"""Configurazione dell'agente, letta solo da variabili d'ambiente (decisione 0010).

I valori predefiniti sono quelli validi dentro Docker Compose: LM Studio gira sull'host
(raggiunto con host.docker.internal), i server MCP sono altri servizi di Compose.
I parametri del grafo e il motivo dei loro predefiniti sono in docs/agente/specifica-grafo.md (punto 7).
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
    max_iterazioni: int
    max_rimandi: int
    soglia_riassunto: int
    messaggi_recenti: int
    tempo_massimo: float
    agente_finto: bool


def _intero(nome: str, predefinito: int, minimo: int) -> int:
    testo = os.environ.get(nome, str(predefinito))
    try:
        valore = int(testo)
    except ValueError:
        raise ValueError(f"{nome} deve essere un numero intero, non {testo!r}") from None
    if valore < minimo:
        raise ValueError(f"{nome} deve essere almeno {minimo}, non {valore}")
    return valore


def _secondi(nome: str, predefinito: float) -> float:
    testo = os.environ.get(nome, str(predefinito))
    try:
        valore = float(testo)
    except ValueError:
        raise ValueError(f"{nome} deve essere un numero di secondi, non {testo!r}") from None
    if valore <= 0:
        raise ValueError(f"{nome} deve essere maggiore di zero, non {valore}")
    return valore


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
        # Una domanda combinata tipica fa 4 chiamate all'agente (prodotto, allergeni, linee guida,
        # risposta); un rimando del revisore ne aggiunge 1; 1 di margine.
        max_iterazioni=_intero("MAX_ITERAZIONI", 6, minimo=1),
        # Ogni rimando costa una risposta e una revisione in più su CPU: da 20 a 130 s nella stima iniziale
        # con i server a dati fissi, circa 350 s con i passaggi veri nel contesto (prove del 5/12).
        max_rimandi=_intero("MAX_RIMANDI", 1, minimo=0),
        # I casi di prova stanno sotto la soglia: nessuna chiamata di riassunto in più.
        soglia_riassunto=_intero("SOGLIA_RIASSUNTO", 8, minimo=1),
        # Gli ultimi due scambi (utente + assistente) restano parola per parola.
        messaggi_recenti=_intero("MESSAGGI_RECENTI", 4, minimo=1),
        # Misure del 5/12 (Compose, LM Studio con google/gemma-4-e4b su CPU, catalogo e indice veri):
        # con i passaggi veri nel contesto una chiamata al modello costa circa 30-95 s e il caso
        # combinato ha impiegato 466 s con 5 chiamate (il 2/12, con i server a dati fissi, 339 s).
        # Con 480 s un solo rimando del revisore lo farebbe scadere; 600 s coprono il combinato
        # misurato più una chiamata (circa 95 s) con un piccolo margine. Il timeout dell'interfaccia
        # deve restare più lungo (almeno 660 s).
        tempo_massimo=_secondi("TEMPO_MASSIMO", 600.0),
        # Con 1, POST /messaggio usa le risposte fisse dello scheletro (prove dell'interfaccia senza LM Studio).
        agente_finto=os.environ.get("AGENTE_FINTO", "0") == "1",
    )
