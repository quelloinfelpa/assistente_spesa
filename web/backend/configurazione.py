"""Configurazione del back-end: lettura e controllo delle variabili d'ambiente."""

import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

OBBLIGATORIE = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")
LIVELLI_LOG = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
FORMATO_LOG = "%(levelname)s %(name)s: %(message)s"


class ErroreConfigurazioneBackend(Exception):
    """Configurazione mancante o non valida: il back-end non può partire."""


@dataclass(frozen=True)
class ParametriDatabase:
    utente: str
    password: str = field(repr=False)  # mai nei log
    database: str
    host: str
    porta: int


@dataclass(frozen=True)
class ConfigurazioneBackend:
    database: ParametriDatabase
    host: str
    porta: int
    agente_url: str
    agente_timeout: int  # secondi
    log_level: str


def leggi_ambiente(cartella: Path) -> dict[str, str]:
    """Valori di `cartella/.env`, sovrascritti da quelli già presenti nell'ambiente."""
    da_file = {k: v for k, v in dotenv_values(cartella / ".env").items() if v is not None}
    return {**da_file, **os.environ}


def _intero(ambiente: Mapping[str, str], nome: str, predefinito: str, minimo: int, massimo: int) -> int:
    testo = ambiente.get(nome, "").strip() or predefinito
    try:
        numero = int(testo)
    except ValueError:
        numero = minimo - 1
    if not minimo <= numero <= massimo:
        raise ErroreConfigurazioneBackend(f"{nome} deve essere un intero tra {minimo} e {massimo}, non {testo!r}")
    return numero


def carica_configurazione(ambiente: Mapping[str, str]) -> ConfigurazioneBackend:
    valori = {nome: ambiente.get(nome, "").strip() for nome in OBBLIGATORIE}
    mancanti = [nome for nome, valore in valori.items() if not valore]
    if mancanti:
        raise ErroreConfigurazioneBackend(f"variabili mancanti: {', '.join(mancanti)}")

    database = ParametriDatabase(
        utente=valori["POSTGRES_USER"],
        password=valori["POSTGRES_PASSWORD"],
        database=valori["POSTGRES_DB"],
        # 127.0.0.1 e non "localhost": su Windows "localhost" prova prima IPv6, dove il container
        # non ascolta, e ogni connessione perde circa 2 secondi.
        host=ambiente.get("POSTGRES_HOST", "").strip() or "127.0.0.1",
        porta=_intero(ambiente, "POSTGRES_PORTA", "5432", 1, 65535),
    )

    agente_url = ambiente.get("AGENTE_URL", "").strip() or "http://127.0.0.1:8000"
    if not agente_url.startswith(("http://", "https://")):
        raise ErroreConfigurazioneBackend(f"AGENTE_URL deve cominciare con http:// o https://, non {agente_url!r}")

    log_level = (ambiente.get("LOG_LEVEL", "").strip() or "INFO").upper()
    if log_level not in LIVELLI_LOG:
        raise ErroreConfigurazioneBackend(f"LOG_LEVEL deve essere uno tra {', '.join(LIVELLI_LOG)}")

    return ConfigurazioneBackend(
        database=database,
        host=ambiente.get("BACKEND_HOST", "").strip() or "127.0.0.1",
        porta=_intero(ambiente, "BACKEND_PORTA", "8001", 1, 65535),
        agente_url=agente_url,
        agente_timeout=_intero(ambiente, "AGENTE_TIMEOUT", "120", 1, 3600),
        log_level=log_level,
    )


def configura_log(livello: str) -> None:
    """Log su stderr: le librerie solo avvisi ed errori, il back-end al livello scelto."""
    logging.basicConfig(level=logging.WARNING, format=FORMATO_LOG, force=True)
    logging.getLogger("backend").setLevel(livello)
