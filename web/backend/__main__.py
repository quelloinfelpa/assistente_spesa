"""Avvio del back-end: python -m backend (porta 8001).

Uscite: 2 = configurazione non valida, 3 = database non disponibile.
"""

import logging
import sys
from pathlib import Path

import uvicorn

from backend.agente_remoto import AgenteRemoto
from backend.app import crea_app
from backend.archivio import ArchivioPostgres, ErroreDatabase
from backend.configurazione import (
    ErroreConfigurazioneBackend,
    carica_configurazione,
    configura_log,
    leggi_ambiente,
)

# Secondi oltre il tempo massimo dell'agente, dopo i quali un turno rimasto aperto libera la chat.
MARGINE_TURNO = 60


def main() -> int:
    try:
        config = carica_configurazione(leggi_ambiente(Path.cwd()))
    except ErroreConfigurazioneBackend as e:
        print(f"Configurazione non valida: {e}", file=sys.stderr)
        return 2
    configura_log(config.log_level)
    archivio = ArchivioPostgres(config.database, config.agente_timeout + MARGINE_TURNO)
    try:
        archivio.prepara()
        interrotte = archivio.recupera_interrotte()
    except ErroreDatabase as e:
        print(f"Database non disponibile: {e}", file=sys.stderr)
        return 3
    if interrotte:
        logging.getLogger("backend").warning("risposte interrotte dal riavvio: %d", interrotte)
    agente = AgenteRemoto(config.agente_url, config.agente_timeout)
    uvicorn.run(crea_app(archivio, agente), host=config.host, port=config.porta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
