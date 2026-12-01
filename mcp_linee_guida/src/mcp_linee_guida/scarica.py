"""Scaricamento dei PDF del corpus con verifica SHA-256 (decisione 0013).

Si esegue durante il build dell'immagine (`mcp-linee-guida-scarica`): se un sito non risponde o il file
è cambiato, il build si ferma con un messaggio che dice quale documento e quale indirizzo.
Ogni file si scrive prima su un file temporaneo e si rinomina solo se l'impronta coincide, così al posto
finale non resta mai un PDF sbagliato o troncato.
"""

import hashlib
import logging
import os
import sys
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from mcp_linee_guida.configurazione import Documento, Impostazioni, carica_corpus

logger = logging.getLogger(__name__)

USER_AGENT = "assistente-spesa/0.1 (progetto didattico)"
TIMEOUT_SECONDI = 120
_BLOCCO = 1 << 20

ApriUrl = Callable[[str], BinaryIO]


class ErroreScaricamento(Exception):
    pass


def _apri_url(url: str) -> BinaryIO:
    richiesta = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(richiesta, timeout=TIMEOUT_SECONDI)


def _impronta_file(percorso: Path) -> str:
    h = hashlib.sha256()
    with percorso.open("rb") as f:
        while blocco := f.read(_BLOCCO):
            h.update(blocco)
    return h.hexdigest()


def scarica_documento(documento: Documento, cartella: Path, apri_url: ApriUrl = _apri_url) -> Path:
    """Il percorso del PDF verificato; lo scarica solo se manca o se è diverso da quello atteso."""
    finale = cartella / documento.file
    if finale.exists() and _impronta_file(finale) == documento.sha256:
        logger.info("%s: già presente e verificato (%s)", documento.nome, finale)
        return finale

    cartella.mkdir(parents=True, exist_ok=True)
    temporaneo = finale.with_name(finale.name + ".parziale")
    problemi = []
    for url in documento.indirizzi:
        logger.info("%s: scaricamento da %s", documento.nome, url)
        try:
            h = hashlib.sha256()
            with apri_url(url) as risposta, temporaneo.open("wb") as uscita:
                while blocco := risposta.read(_BLOCCO):
                    h.update(blocco)
                    uscita.write(blocco)
        except Exception as e:
            temporaneo.unlink(missing_ok=True)
            problemi.append(f"{url}: {e}")
            continue
        ottenuta = h.hexdigest()
        if ottenuta != documento.sha256:
            temporaneo.unlink(missing_ok=True)
            problemi.append(f"{url}: impronta SHA-256 attesa {documento.sha256}, ottenuta {ottenuta}")
            continue
        os.replace(temporaneo, finale)
        logger.info("%s: verificato e salvato in %s", documento.nome, finale)
        return finale

    raise ErroreScaricamento(
        f"Impossibile ottenere '{documento.nome}' con l'impronta attesa.\n"
        + "\n".join(f"  - {p}" for p in problemi)
        + "\nSe il sito ha cambiato indirizzo o file, aggiornare corpus.toml (decisione 0013, limiti noti)."
    )


def main() -> None:
    """Comando `mcp-linee-guida-scarica`: codice di uscita diverso da 0 in caso di errore (ferma il build)."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cartella = Impostazioni.da_ambiente().cartella_pdf
    try:
        for documento in carica_corpus().documenti:
            scarica_documento(documento, cartella)
    except ErroreScaricamento as e:
        logger.error("%s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
