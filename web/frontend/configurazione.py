"""Configurazione del front-end: lettura e controllo delle variabili d'ambiente.

La struttura è quella del back-end, copiata e non importata: i due container sono indipendenti.
"""

import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

LIVELLI_LOG = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
FORMATO_LOG = "%(levelname)s %(name)s: %(message)s"


class ErroreConfigurazioneFrontend(Exception):
    """Configurazione non valida: il front-end non può partire."""


@dataclass(frozen=True)
class ConfigurazioneFrontend:
    backend_url: str  # senza "/" finale
    host: str
    porta: int
    agente_timeout: int  # secondi che il back-end concede all'agente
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
        raise ErroreConfigurazioneFrontend(f"{nome} deve essere un intero tra {minimo} e {massimo}, non {testo!r}")
    return numero


def carica_configurazione(ambiente: Mapping[str, str]) -> ConfigurazioneFrontend:
    # 127.0.0.1 e non "localhost": su Windows "localhost" prova prima IPv6, dove il back-end non
    # ascolta, e ogni richiesta perde circa 2 secondi.
    backend_url = ambiente.get("BACKEND_URL", "").strip() or "http://127.0.0.1:8081"
    if not backend_url.startswith(("http://", "https://")):
        raise ErroreConfigurazioneFrontend(f"BACKEND_URL deve cominciare con http:// o https://, non {backend_url!r}")

    log_level = (ambiente.get("LOG_LEVEL", "").strip() or "INFO").upper()
    if log_level not in LIVELLI_LOG:
        raise ErroreConfigurazioneFrontend(f"LOG_LEVEL deve essere uno tra {', '.join(LIVELLI_LOG)}")

    return ConfigurazioneFrontend(
        backend_url=backend_url.rstrip("/"),
        host=ambiente.get("FRONTEND_HOST", "").strip() or "127.0.0.1",
        porta=_intero(ambiente, "FRONTEND_PORTA", "8080", 1, 65535),
        agente_timeout=_intero(ambiente, "AGENTE_TIMEOUT", "660", 1, 3600),
        log_level=log_level,
    )


def configura_log(livello: str) -> None:
    """Log su stderr: le librerie solo avvisi ed errori, il front-end al livello scelto."""
    logging.basicConfig(level=logging.WARNING, format=FORMATO_LOG, force=True)
    logging.getLogger("frontend").setLevel(livello)
