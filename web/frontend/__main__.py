"""Avvio del front-end: python -m frontend (porta 8002). Uscita 2 = configurazione non valida.

Il back-end può essere spento: sarà la pagina a mostrare l'errore.
"""

import sys
from pathlib import Path

import httpx
import uvicorn

from frontend.app import attesa_proxy, crea_app
from frontend.configurazione import (
    ErroreConfigurazioneFrontend,
    carica_configurazione,
    configura_log,
    leggi_ambiente,
)


def main() -> int:
    try:
        config = carica_configurazione(leggi_ambiente(Path.cwd()))
    except ErroreConfigurazioneFrontend as e:
        print(f"Configurazione non valida: {e}", file=sys.stderr)
        return 2
    configura_log(config.log_level)
    # trust_env=False: un proxy configurato sul PC non deve intercettare la rete interna.
    client = httpx.Client(base_url=config.backend_url, timeout=attesa_proxy(config.agente_timeout), trust_env=False)
    uvicorn.run(crea_app(client), host=config.host, port=config.porta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
