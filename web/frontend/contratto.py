"""Contratto con il back-end: la copia del suo documento OpenAPI (contratto/openapi-backend.json).

Il proxy lascia passare solo le operazioni scritte lì. Se il back-end cambia, un test lo segnala e la
copia si rigenera dal back-end acceso con: python -m frontend.contratto
Uscite: 1 = documento non scaricato (copia non toccata), 2 = configurazione non valida.
"""

import json
import re
import sys
from pathlib import Path

import httpx

from frontend.configurazione import ErroreConfigurazioneFrontend, carica_configurazione, leggi_ambiente

FILE_CONTRATTO = Path(__file__).resolve().parent / "contratto" / "openapi-backend.json"
METODI = ("get", "post", "put", "patch", "delete")
# Un parametro del percorso: solo caratteri che nell'indirizzo restano come sono. "/", "?", "%" o un
# "a capo" cambierebbero la richiesta che arriva al back-end.
PARAMETRO = r"[A-Za-z0-9_.~-]+"

Operazioni = list[tuple[str, re.Pattern[str]]]


class ErroreContratto(Exception):
    """Il documento OpenAPI non si è potuto scaricare dal back-end."""


def carica_contratto() -> dict:
    return json.loads(FILE_CONTRATTO.read_text(encoding="utf-8"))


def operazioni(documento: dict) -> Operazioni:
    """Coppie (metodo, percorso ammesso): "/chat/{chat_id}" diventa "/chat/" seguito da PARAMETRO."""
    elenco = []
    for percorso, voci in documento["paths"].items():
        regex = re.sub(r"\\\{[^}]*\\\}", lambda _: PARAMETRO, re.escape(percorso))
        elenco += [(metodo.upper(), re.compile(regex)) for metodo in voci if metodo in METODI]
    return elenco


def ammessa(ammesse: Operazioni, metodo: str, percorso: str) -> bool:
    # "." e ".." verrebbero risolti dal client HTTP: /chat/.. diventerebbe /.
    if any(pezzo in (".", "..") for pezzo in percorso.split("/")):
        return False
    return any(m == metodo.upper() and regex.fullmatch(percorso) for m, regex in ammesse)


def scarica_contratto(client: httpx.Client, destinazione: Path) -> None:
    try:
        risposta = client.get("/openapi.json")
    except httpx.HTTPError as e:
        raise ErroreContratto(f"Back-end non raggiungibile: {e}") from None
    if risposta.status_code != 200:
        raise ErroreContratto(f"il back-end ha risposto con il codice {risposta.status_code}")
    try:
        documento = risposta.json()
    except ValueError:
        raise ErroreContratto("la risposta del back-end non è un documento JSON") from None
    if not isinstance(documento, dict) or not isinstance(documento.get("paths"), dict):
        raise ErroreContratto("la risposta del back-end non è un documento OpenAPI")
    testo = json.dumps(documento, ensure_ascii=False, indent=2) + "\n"
    destinazione.write_text(testo, encoding="utf-8", newline="\n")


def main() -> int:
    try:
        config = carica_configurazione(leggi_ambiente(Path.cwd()))
    except ErroreConfigurazioneFrontend as e:
        print(f"Configurazione non valida: {e}", file=sys.stderr)
        return 2
    with httpx.Client(base_url=config.backend_url, timeout=10, trust_env=False) as client:
        try:
            scarica_contratto(client, FILE_CONTRATTO)
        except ErroreContratto as e:
            print(f"Contratto non aggiornato: {e}", file=sys.stderr)
            return 1
    print(f"Contratto aggiornato: {FILE_CONTRATTO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
