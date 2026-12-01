"""Acquisizione una tantum del catalogo prodotti da Open Food Facts.

Regole in docs/mcp_prodotti/decisione-catalogo.md. Due comandi, dalla cartella mcp_prodotti/:

    uv run python scripts/acquisisci_catalogo.py scarica      # RETE: al massimo 8 ricerche
    uv run python scripts/acquisisci_catalogo.py costruisci   # senza rete

`scarica` va eseguito UNA SOLA VOLTA e solo con il consenso del responsabile del componente:
l'aula condivide lo stesso indirizzo IP e Open Food Facts blocca chi supera i limiti
(10 ricerche al minuto). Si ferma al primo errore non recuperabile e, rilanciato, riprende
saltando le pagine già salvate in data/grezzi/.

`costruisci` legge solo data/grezzi/ e scrive data/catalogo.json: è deterministico e si può
rieseguire quando si vuole.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

USER_AGENT = "AssistenteSpesa/0.1 (progetto didattico)"
URL_RICERCA = "https://world.openfoodfacts.org/api/v2/search"

# Identificatore usato da cerca_prodotto -> tag della categoria in Open Food Facts.
# L'ordine conta: un prodotto presente in più categorie resta nella prima.
CATEGORIE = {
    "biscotti": "en:biscuits",
    "cereali_colazione": "en:breakfast-cereals",
    "snack_salati": "en:salty-snacks",
    "creme_spalmabili": "en:sweet-spreads",
}

# Campi OFF chiesti con `fields` e conservati nel catalogo (punto 3 della decisione).
CAMPI = [
    "code",
    "product_name",
    "product_name_it",
    "brands",
    "nutriscore_grade",
    "nutriments",
    "allergens_tags",
    "traces_tags",
    "ingredients_text",
    "categories_tags",
    "countries_tags",
    "last_modified_t",
]
# Dei `nutriments` si tengono solo i valori per 100 g che il contratto espone.
NUTRIENTI = [
    "energy-kcal_100g",
    "energy-kj_100g",
    "fat_100g",
    "sugars_100g",
    "salt_100g",
    "proteins_100g",
]

PRODOTTI_PER_CATEGORIA = 20  # 4 x 20 = 80 al massimo: margine sopra i 50 richiesti
PAGE_SIZE = 30  # una pagina basta quasi sempre a trovare 20 prodotti validi
MAX_PAGINE = 2  # quindi al massimo 8 ricerche in tutto
ATTESA_TRA_RICHIESTE = 7  # secondi: circa 8,5 ricerche al minuto, sotto il limite di 10
ATTESA_DOPO_ERRORE = 60  # secondi di attesa dopo un 429, un 5xx o un errore di rete
MAX_NUOVI_TENTATIVI = 2
TIMEOUT = 30  # secondi per singola richiesta

FILE_ACQUISIZIONE = "acquisizione.json"
CARTELLA_DATI = Path(__file__).resolve().parent.parent / "data"


class ErroreAcquisizione(Exception):
    """Errore che ferma lo script con un messaggio da mostrare all'utente."""


@dataclass(frozen=True)
class Risposta:
    stato: int
    corpo: bytes


def richiedi_http(url: str, user_agent: str) -> Risposta:
    """Richiesta GET vera. Gli errori HTTP diventano una Risposta; quelli di rete (OSError) salgono."""
    richiesta = urllib.request.Request(
        url, headers={"User-Agent": user_agent, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(richiesta, timeout=TIMEOUT) as risposta:
            return Risposta(risposta.status, risposta.read())
    except urllib.error.HTTPError as errore:
        return Risposta(errore.code, errore.read())


def parametri_ricerca() -> dict:
    return {
        "countries_tags_en": "italy",
        "sort_by": "popularity_key",
        "page_size": PAGE_SIZE,
        "fields": ",".join(CAMPI),
    }


def url_ricerca(tag: str, pagina: int) -> str:
    return f"{URL_RICERCA}?{urlencode({'categories_tags': tag, **parametri_ricerca(), 'page': pagina})}"


# --- regole comuni a scarica e costruisci ---------------------------------------------


def _codice(prodotto: dict) -> str | None:
    codice = prodotto.get("code")
    if isinstance(codice, str) and codice.strip():
        return codice.strip()
    return None


def _ha_nome(prodotto: dict) -> bool:
    return any(
        isinstance(prodotto.get(campo), str) and prodotto[campo].strip()
        for campo in ("product_name_it", "product_name")
    )


def _seleziona(prodotti: Iterable[dict], visti: set[str], quanti: int) -> list[dict]:
    """I primi `quanti` prodotti con codice e nome, il cui codice non è già in `visti`.

    Aggiorna `visti` solo con i prodotti scelti: un prodotto oltre il limite di una categoria
    non entra nel catalogo, quindi può ancora comparire in una categoria successiva.
    """
    scelti = []
    for prodotto in prodotti:
        if len(scelti) >= quanti:
            break
        codice = _codice(prodotto)
        if codice is None or not _ha_nome(prodotto) or codice in visti:
            continue
        visti.add(codice)
        scelti.append(prodotto)
    return scelti


def _leggi_json(file: Path):
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as errore:
        raise ErroreAcquisizione(f"{file.name} non è un file JSON leggibile: {errore}") from errore


def _prodotti(dati, origine: str) -> list[dict]:
    if not isinstance(dati, dict) or not isinstance(dati.get("products"), list):
        raise ErroreAcquisizione(f"{origine}: manca l'elenco 'products' della ricerca Open Food Facts")
    return [p for p in dati["products"] if isinstance(p, dict)]


# --- scarica ---------------------------------------------------------------------------


def _richiedi_con_tentativi(
    url: str, richiedi: Callable[[str, str], Risposta], dormi: Callable[[float], None]
) -> bytes:
    motivo = ""
    for tentativo in range(1 + MAX_NUOVI_TENTATIVI):
        # Si attende anche prima della prima richiesta: dopo una ripresa non si sa
        # quanto tempo prima è partita l'ultima.
        dormi(ATTESA_TRA_RICHIESTE if tentativo == 0 else ATTESA_DOPO_ERRORE)
        try:
            risposta = richiedi(url, USER_AGENT)
        except OSError as errore:  # comprende timeout e connessione rifiutata
            motivo = f"errore di rete ({errore})"
        else:
            if risposta.stato == 200:
                return risposta.corpo
            if risposta.stato != 429 and not 500 <= risposta.stato < 600:
                raise ErroreAcquisizione(
                    f"HTTP {risposta.stato} per {url}: errore non temporaneo, nessun nuovo tentativo"
                )
            motivo = f"HTTP {risposta.stato}"
        if tentativo < MAX_NUOVI_TENTATIVI:
            print(f"  {motivo}, nuovo tentativo tra {ATTESA_DOPO_ERRORE} s", file=sys.stderr)
        else:
            print(f"  {motivo}, tentativi esauriti", file=sys.stderr)
    raise ErroreAcquisizione(
        f"{motivo} per {url} anche dopo {MAX_NUOVI_TENTATIVI} nuovi tentativi. "
        "Le pagine già salvate restano: rilanciare più tardi per riprendere."
    )


def scarica(
    grezzi: Path,
    *,
    richiedi: Callable[[str, str], Risposta] = richiedi_http,
    dormi: Callable[[float], None] = time.sleep,
    adesso: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """Salva in `grezzi` le risposte della ricerca OFF; restituisce il numero di richieste fatte."""
    grezzi.mkdir(parents=True, exist_ok=True)
    visti: set[str] = set()
    richieste = 0

    for categoria, tag in CATEGORIE.items():
        scelti: list[dict] = []
        for pagina in range(1, MAX_PAGINE + 1):
            file = grezzi / f"{categoria}-p{pagina}.json"
            if file.exists():
                print(f"{file.name}: già presente, nessuna richiesta")
                prodotti = _prodotti(_leggi_json(file), file.name)
            else:
                url = url_ricerca(tag, pagina)
                print(f"{file.name}: richiesta a Open Food Facts")
                corpo = _richiedi_con_tentativi(url, richiedi, dormi)
                richieste += 1
                try:
                    dati = json.loads(corpo)
                except ValueError as errore:
                    raise ErroreAcquisizione(f"la risposta per {url} non è JSON") from errore
                prodotti = _prodotti(dati, url)
                if pagina == 1 and not prodotti:
                    raise ErroreAcquisizione(
                        f"la categoria {categoria} (tag {tag}) non ha prodotti in Italia: "
                        "correggere il tag nella decisione sul catalogo e in CATEGORIE prima di riprovare"
                    )
                file.write_bytes(corpo)  # così com'è, senza rielaborarla

            scelti += _seleziona(prodotti, visti, PRODOTTI_PER_CATEGORIA - len(scelti))
            # Pagina successiva solo se mancano prodotti e questa era piena
            # (altrimenti la successiva sarebbe vuota).
            if len(scelti) >= PRODOTTI_PER_CATEGORIA or len(prodotti) < PAGE_SIZE:
                break
        print(f"  {categoria}: {len(scelti)} prodotti validi")

    file_acquisizione = grezzi / FILE_ACQUISIZIONE
    if richieste or not file_acquisizione.exists():
        acquisizione = {
            "data": adesso().isoformat(),
            "user_agent": USER_AGENT,
            "url": URL_RICERCA,
            "parametri": {**parametri_ricerca(), "max_pagine": MAX_PAGINE},
            "categorie": CATEGORIE,
        }
        _scrivi_json(file_acquisizione, acquisizione)
    return richieste


# --- costruisci ------------------------------------------------------------------------


def _ripulisci(prodotto: dict, categoria: str) -> dict:
    """Solo i campi della decisione, nello stesso ordine; i mancanti restano mancanti."""
    risultato = {"categoria": categoria}
    for campo in CAMPI:
        if campo not in prodotto:
            continue
        valore = prodotto[campo]
        if campo == "nutriments" and isinstance(valore, dict):
            valore = {n: valore[n] for n in NUTRIENTI if n in valore}
        risultato[campo] = valore
    return risultato


def costruisci(grezzi: Path, catalogo: Path) -> dict:
    """Scrive `catalogo` a partire dai file in `grezzi`, senza rete. Restituisce il catalogo."""
    file_acquisizione = grezzi / FILE_ACQUISIZIONE
    if not file_acquisizione.exists():
        raise ErroreAcquisizione(f"manca {FILE_ACQUISIZIONE} in {grezzi}: eseguire prima 'scarica'")
    acquisizione = _leggi_json(file_acquisizione)

    visti: set[str] = set()
    prodotti: list[dict] = []
    conteggi: dict[str, int] = {}
    for categoria in CATEGORIE:
        scelti: list[dict] = []
        for pagina in range(1, MAX_PAGINE + 1):
            file = grezzi / f"{categoria}-p{pagina}.json"
            if not file.exists():
                if pagina == 1:
                    raise ErroreAcquisizione(
                        f"manca {file.name} (categoria {categoria}): eseguire prima 'scarica'"
                    )
                break
            pagina_prodotti = _prodotti(_leggi_json(file), file.name)
            scelti += _seleziona(pagina_prodotti, visti, PRODOTTI_PER_CATEGORIA - len(scelti))
        prodotti += [_ripulisci(p, categoria) for p in scelti]
        conteggi[categoria] = len(scelti)

    risultato = {
        "meta": {
            "fonte": "Open Food Facts (https://world.openfoodfacts.org)",
            "licenza": (
                "Open Database License (ODbL) 1.0; contenuti dei singoli prodotti sotto "
                "Database Contents License (DbCL) 1.0"
            ),
            "attribuzione": "Dati dei contributori di Open Food Facts, inseriti da volontari",
            "data_acquisizione": acquisizione.get("data"),
            "user_agent": acquisizione.get("user_agent"),
            "parametri_ricerca": acquisizione.get("parametri"),
            "prodotti_per_categoria": conteggi,
            "totale": len(prodotti),
        },
        "prodotti": prodotti,
    }
    _scrivi_json(catalogo, risultato)
    return risultato


def _scrivi_json(file: Path, dati) -> None:
    # Indentato, UTF-8 leggibile e fine riga LF anche su Windows: diff puliti nelle PR.
    testo = json.dumps(dati, ensure_ascii=False, indent=2) + "\n"
    file.write_text(testo, encoding="utf-8", newline="\n")


# --- riga di comando -------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("comando", choices=["scarica", "costruisci"])
    parser.add_argument(
        "--dati", type=Path, default=CARTELLA_DATI,
        help="cartella con grezzi/ e catalogo.json (predefinita: mcp_prodotti/data)",
    )
    argomenti = parser.parse_args(argv)
    grezzi = argomenti.dati / "grezzi"

    try:
        if argomenti.comando == "scarica":
            richieste = scarica(grezzi)
            print(f"Fatto: {richieste} richieste a Open Food Facts. Ora: costruisci.")
        else:
            catalogo = costruisci(grezzi, argomenti.dati / "catalogo.json")
            meta = catalogo["meta"]
            print(f"Catalogo scritto: {meta['totale']} prodotti {meta['prodotti_per_categoria']}")
            if meta["totale"] < 50:
                print("Attenzione: meno di 50 prodotti, la consegna ne chiede almeno 50.", file=sys.stderr)
    except ErroreAcquisizione as errore:
        print(f"Errore: {errore}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # Su Windows, se l'output passa da una pipe (Git Bash, IDE), Python usa la codifica di
    # sistema e le lettere accentate escono storpiate; e l'output normale, bufferizzato,
    # comparirebbe dopo i messaggi di errore. UTF-8 e una riga alla volta per entrambi.
    for flusso in (sys.stdout, sys.stderr):
        flusso.reconfigure(encoding="utf-8", line_buffering=True)
    sys.exit(main())
