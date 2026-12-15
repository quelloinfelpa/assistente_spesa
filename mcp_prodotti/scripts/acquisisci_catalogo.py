"""Acquisizione una tantum del catalogo prodotti dall'export Parquet di Open Food Facts.

Regole in docs/mcp_prodotti/decisione-catalogo.md e decisione-catalogo-parquet.md (che sostituisce
la ricerca con l'API, bloccata per gli utenti anonimi). Due comandi, dalla cartella mcp_prodotti/:

    uv run python scripts/acquisisci_catalogo.py scarica      # RETE: circa 230 MB da Hugging Face
    uv run python scripts/acquisisci_catalogo.py costruisci   # senza rete

`scarica` legge con DuckDB, via HTTP, solo le colonne necessarie di `food.parquet` (export ufficiale
di Open Food Facts su Hugging Face), fissato al commit del dataset letto alla prima esecuzione: nessuna
richiesta all'API di Open Food Facts. Va eseguito UNA SOLA VOLTA e solo con il consenso del
responsabile del componente. Si ferma al primo errore non recuperabile e, rilanciato, riprende con lo
stesso commit saltando i file già salvati in data/grezzi/.

`costruisci` legge solo data/grezzi/, riporta le righe del Parquet nella forma dell'API e scrive
data/catalogo.json: è deterministico e si può rieseguire quando si vuole.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

import duckdb

USER_AGENT = "AssistenteSpesa/0.1 (progetto didattico)"
DATASET = "openfoodfacts/product-database"
FILE_PARQUET = "food.parquet"
URL_API_DATASET = f"https://huggingface.co/api/datasets/{DATASET}"

# Identificatore usato da cerca_prodotto -> tag della categoria in Open Food Facts.
# L'ordine conta: un prodotto presente in più categorie resta nella prima.
CATEGORIE = {
    "biscotti": "en:biscuits",
    "cereali_colazione": "en:breakfast-cereals",
    "snack_salati": "en:salty-snacks",
    "creme_spalmabili": "en:sweet-spreads",
}
PAESE = "en:italy"

# Campi conservati nel catalogo, nella forma dell'API (punto 3 della decisione sul catalogo).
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
# Colonne lette dal Parquet nel passo 2: nomi, ingredienti e nutrienti hanno un'altra forma
# (elenchi di {lang, text} e di {name, 100g, unit, ...}) e li converte `costruisci`.
COLONNE_PARQUET = [
    "code",
    "product_name",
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
LINGUE = ["main", "it"]  # `main` = lingua principale del prodotto -> product_name, ingredients_text
# Nutrienti esposti dal contratto; nel catalogo diventano `<nome>_100g`.
NUTRIENTI = ["energy-kcal", "energy-kj", "fat", "sugars", "salt", "proteins"]

CANDIDATI_PER_CATEGORIA = 30  # margine sui prodotti senza nome, come la vecchia pagina da 30
PRODOTTI_PER_CATEGORIA = 20  # 4 x 20 = 80 al massimo: margine sopra i 50 richiesti
PARAMETRI = {
    "paese": PAESE,
    "ordine": "popularity_key decrescente, poi code crescente",
    "candidati_per_categoria": CANDIDATI_PER_CATEGORIA,
    "prodotti_per_categoria": PRODOTTI_PER_CATEGORIA,
}
# Nessuna attesa fissa tra le letture: il limite di richieste è di Open Food Facts, non di
# Hugging Face. Dopo un errore di rete si aspetta comunque prima di riprovare.
ATTESA_DOPO_ERRORE = 60  # secondi
MAX_NUOVI_TENTATIVI = 2
TIMEOUT = 30  # secondi per la lettura del commit

FILE_ACQUISIZIONE = "acquisizione.json"
FILE_CANDIDATI = "candidati.json"
CARTELLA_DATI = Path(__file__).resolve().parent.parent / "data"

# Errori dopo cui ha senso riprovare. HTTPException di DuckDB è una sottoclasse di IOException.
ERRORI_DI_RETE = (OSError, duckdb.IOException)


class ErroreAcquisizione(Exception):
    """Errore che ferma lo script con un messaggio da mostrare all'utente."""


# --- sorgente: Hugging Face e DuckDB ---------------------------------------------------


def indirizzo_parquet(commit: str) -> str:
    """Il file a una versione fissata del dataset: gli stessi dati anche quando l'export cambia."""
    return f"https://huggingface.co/datasets/{DATASET}/resolve/{commit}/{FILE_PARQUET}"


def leggi_commit() -> str:
    """Commit attuale del dataset, dall'API di Hugging Face (una richiesta, poche centinaia di byte)."""
    richiesta = urllib.request.Request(URL_API_DATASET, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(richiesta, timeout=TIMEOUT) as risposta:
        try:
            commit = json.loads(risposta.read()).get("sha")
        except (ValueError, AttributeError) as errore:
            raise ErroreAcquisizione(f"risposta non valida da {URL_API_DATASET}") from errore
    if not isinstance(commit, str) or not commit:
        raise ErroreAcquisizione(f"{URL_API_DATASET} non indica il commit del dataset ('sha')")
    return commit


class _SenzaRimandi(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # il rimando arriva come HTTPError, con l'indirizzo in Location


def risolvi_cdn(url: str) -> str:
    """L'indirizzo del CDN a cui rimanda `url`, chiesto una sola volta.

    Hugging Face conta ogni richiesta a `/resolve/` (per gli anonimi al massimo 3.000 ogni
    5 minuti) e DuckDB ne farebbe migliaia, una per pezzo di colonna di ogni blocco: con
    l'indirizzo del CDN, firmato e valido per un tempo limitato, le letture non passano più
    da `/resolve/`. L'indirizzo firmato non si salva né si stampa. Un errore HTTP (429, 5xx)
    sale come OSError, quindi chi chiama può riprovare.
    """
    richiesta = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.build_opener(_SenzaRimandi).open(richiesta, timeout=TIMEOUT):
            return url  # nessun rimando: si legge direttamente da qui
    except urllib.error.HTTPError as errore:
        destinazione = errore.headers.get("Location")
        if errore.code in (301, 302, 303, 307, 308) and destinazione:
            return urllib.parse.urljoin(url, destinazione)
        raise


# Impostazioni per leggere solo i byte delle colonne chieste. Misurate il 5/12 su beauty.parquet
# (stesso dataset e stesso CDN, 80 blocchi): con i valori predefiniti DuckDB ha superato 50 MiB
# ricevuti in 4 secondi per leggere quattro colonne da 1,5 MiB (unisce letture vicine e le allarga
# ai blocchi della sua cache dei file remoti, tenuta in memoria); con queste ha ricevuto 0,64 MiB
# di colonne più 1,1 MiB di metadati, con meno di 100 MiB di memoria.
IMPOSTAZIONI_DUCKDB = {
    "disable_parquet_prefetching": "true",  # niente letture anticipate e unite tra colonne vicine
    "enable_external_file_cache": "false",  # niente copia in memoria dei pezzi di file letti
    # I metadati di food.parquet (il "footer") sono 103 MiB: letti una volta per connessione e
    # tenuti in memoria, così le cinque query di `scarica` non li riscaricano.
    "parquet_metadata_cache": "true",
    "memory_limit": "'1GB'",
}


def connetti() -> duckdb.DuckDBPyConnection:
    # L'estensione httpfs per leggere via HTTP si carica da sola alla prima lettura di un URL.
    con = duckdb.connect(config={"custom_user_agent": USER_AGENT})
    # L'indirizzo firmato del CDN contiene "*": è parte della firma, non un modello di nomi di file.
    con.execute("SET allow_asterisks_in_http_paths = true")
    for nome, valore in IMPOSTAZIONI_DUCKDB.items():
        con.execute(f"SET {nome} = {valore}")
    return con


class LettoreDuckDB:
    """Esegue le query di `scarica` su una sola connessione, aperta alla prima query.

    Una connessione per tutta l'esecuzione: i 103 MiB di metadati del file si scaricano una volta
    sola invece che a ogni query. Le righe tornano come dizionari (elenchi e struct diventano
    list e dict).
    """

    def __init__(self) -> None:
        self._con: duckdb.DuckDBPyConnection | None = None

    def __call__(self, sql: str, parametri: dict) -> list[dict]:
        if self._con is None:
            self._con = connetti()
        cursore = self._con.execute(sql, parametri)
        if cursore.description is None:  # istruzioni senza risultato
            return []
        nomi = [colonna[0] for colonna in cursore.description]
        return [dict(zip(nomi, riga)) for riga in cursore.fetchall()]

    def chiudi(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None


def esegui_duckdb(sql: str, parametri: dict) -> list[dict]:
    """Una query su una connessione nuova, chiusa subito dopo."""
    lettore = LettoreDuckDB()
    try:
        return lettore(sql, parametri)
    finally:
        lettore.chiudi()


# Passo 1: i primi candidati per categoria tra i prodotti venduti in Italia. Una sola lettura
# del file, delle sole quattro colonne necessarie (circa 110 MB su 7 GB). Di ogni candidato si
# salva anche la posizione nel file (`file_row_number`, colonna virtuale: nessun byte in più),
# che il passo 2 usa per leggere solo i blocchi giusti.
SQL_CANDIDATI = """
SELECT categoria, code, popularity_key, riga
FROM (
    SELECT c.categoria, p.code, p.popularity_key, p.file_row_number AS riga,
           row_number() OVER (
               PARTITION BY c.categoria
               ORDER BY p.popularity_key DESC NULLS LAST, p.code
           ) AS posizione
    FROM read_parquet($parquet, file_row_number = true) AS p
    JOIN (SELECT unnest($categorie) AS categoria, unnest($tag) AS tag) AS c
      ON list_contains(p.categories_tags, c.tag)
    WHERE list_contains(p.countries_tags, $paese)
)
WHERE posizione <= $quanti
ORDER BY categoria, posizione
"""


def sql_posizioni(codici: list[str]) -> str:
    """Posizione nel file dei codici dati, per i candidati salvati senza (versione precedente).

    Legge la sola colonna `code` di tutto il file, una volta per tutte le categorie.
    """
    segnaposti = ", ".join(f"$c{i}" for i in range(len(codici)))
    return f"""
SELECT code, min(file_row_number) AS riga
FROM read_parquet($parquet, file_row_number = true)
WHERE code IN ({segnaposti})
GROUP BY code
"""


def sql_righe(righe: list[int]) -> str:
    """Passo 2: le colonne della decisione per le sole righe date, con le sole lingue e i soli
    nutrienti che servono.

    Si filtra per posizione e non per codice: su food.parquet le statistiche dei blocchi non
    escludono nessun codice (il file non risulta ordinato per codice), e DuckDB, via HTTP, legge
    tutte le colonne chieste di tutti i blocchi (prova del 5/12: lettura interrotta dopo
    oltre 90 MiB per la prima categoria). Con `file_row_number` salta i blocchi senza
    candidati (prova locale su 200 blocchi: 5 righe lette con 20 richieste).
    """
    elenco = ", ".join(str(int(r)) for r in righe)
    return f"""
SELECT code,
       list_filter(product_name, lambda x: list_contains($lingue, x.lang)) AS product_name,
       brands,
       nutriscore_grade,
       list_filter(nutriments, lambda x: list_contains($nutrienti, x.name)) AS nutriments,
       allergens_tags,
       traces_tags,
       list_filter(ingredients_text, lambda x: list_contains($lingue, x.lang)) AS ingredients_text,
       categories_tags,
       countries_tags,
       last_modified_t
FROM read_parquet($parquet, file_row_number = true)
WHERE file_row_number IN ({elenco})
"""


# --- regole comuni ---------------------------------------------------------------------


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


def _scrivi_json(file: Path, dati) -> None:
    # Indentato, UTF-8 leggibile e fine riga LF anche su Windows: diff puliti nelle PR.
    testo = json.dumps(dati, ensure_ascii=False, indent=2) + "\n"
    file.write_text(testo, encoding="utf-8", newline="\n")


# --- scarica ---------------------------------------------------------------------------


def _con_tentativi(funzione: Callable, descrizione: str, dormi: Callable[[float], None]):
    """Esegue `funzione`; su un errore di rete aspetta e riprova al massimo MAX_NUOVI_TENTATIVI volte."""
    motivo = ""
    for tentativo in range(1 + MAX_NUOVI_TENTATIVI):
        if tentativo:
            dormi(ATTESA_DOPO_ERRORE)
        try:
            return funzione()
        except ERRORI_DI_RETE as errore:
            motivo = f"errore di rete ({errore})"
            print(f"  {descrizione}: {motivo}, nuovo tentativo tra {ATTESA_DOPO_ERRORE} s", file=sys.stderr)
        except duckdb.Error as errore:  # colonna mancante, file non valido...: inutile riprovare
            raise ErroreAcquisizione(f"{descrizione}: {errore}") from errore
    raise ErroreAcquisizione(
        f"{descrizione}: {motivo} anche dopo {MAX_NUOVI_TENTATIVI} nuovi tentativi. "
        "I file già salvati restano: rilanciare più tardi per riprendere."
    )


def _commit_salvato(file_acquisizione: Path) -> str:
    commit = _leggi_json(file_acquisizione)
    commit = commit.get("commit") if isinstance(commit, dict) else None
    if not isinstance(commit, str) or not commit:
        raise ErroreAcquisizione(
            f"{file_acquisizione.name} non indica il commit del dataset: svuotare data/grezzi/ e rilanciare"
        )
    return commit


def _e_riga(valore) -> bool:
    return isinstance(valore, int) and not isinstance(valore, bool) and valore >= 0


def _leggi_candidati(file: Path) -> dict[str, list[dict]]:
    candidati = _leggi_json(file)
    if not isinstance(candidati, dict) or not all(isinstance(candidati.get(c), list) for c in CATEGORIE):
        raise ErroreAcquisizione(f"{file.name}: manca l'elenco dei candidati di qualche categoria")
    return candidati


def scarica(
    grezzi: Path,
    *,
    commit_attuale: Callable[[], str] = leggi_commit,
    indirizzo: Callable[[str], str] = indirizzo_parquet,
    risolvi: Callable[[str], str] = risolvi_cdn,
    esegui: Callable[[str, dict], list[dict]] | None = None,
    dormi: Callable[[float], None] = time.sleep,
    adesso: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """Salva in `grezzi` candidati e righe del Parquet; restituisce il numero di letture fatte.

    Senza `esegui` tutte le query passano da un solo LettoreDuckDB, chiuso alla fine.
    """
    lettore = LettoreDuckDB() if esegui is None else None
    try:
        return _scarica(grezzi, commit_attuale, indirizzo, risolvi, esegui or lettore, dormi, adesso)
    finally:
        if lettore is not None:
            lettore.chiudi()


def _scarica(grezzi, commit_attuale, indirizzo, risolvi, esegui, dormi, adesso) -> int:
    grezzi.mkdir(parents=True, exist_ok=True)
    file_acquisizione = grezzi / FILE_ACQUISIZIONE
    file_candidati = grezzi / FILE_CANDIDATI
    mancanti = [c for c in CATEGORIE if not (grezzi / f"{c}.json").exists()]
    if file_candidati.exists() and not mancanti:
        print("data/grezzi/ è completa: nessuna lettura")
        return 0

    # Il commit si legge una volta sola: una ripresa usa lo stesso, quindi gli stessi dati.
    if file_acquisizione.exists():
        commit = _commit_salvato(file_acquisizione)
        print(f"Ripresa con il commit salvato {commit}")
    else:
        commit = _con_tentativi(commit_attuale, "lettura del commit del dataset", dormi)
        _scrivi_json(file_acquisizione, {
            "data": adesso().isoformat(),
            "user_agent": USER_AGENT,
            "dataset": DATASET,
            "commit": commit,
            "file": FILE_PARQUET,
            "url": indirizzo_parquet(commit),
            "parametri": PARAMETRI,
            "categorie": CATEGORIE,
        })
        print(f"Commit del dataset: {commit}")
    # Una sola richiesta a /resolve/ per esecuzione; DuckDB legge poi dal CDN.
    sorgente = _con_tentativi(lambda: risolvi(indirizzo(commit)), "indirizzo del file sul CDN", dormi)
    letture = 0

    if file_candidati.exists():
        print(f"{FILE_CANDIDATI}: già presente, nessuna lettura")
        candidati = _leggi_candidati(file_candidati)
    else:
        print(f"{FILE_CANDIDATI}: lettura delle colonne di selezione (qualche minuto)")
        righe = _con_tentativi(
            lambda: esegui(SQL_CANDIDATI, {
                "parquet": sorgente,
                "categorie": list(CATEGORIE),
                "tag": list(CATEGORIE.values()),
                "paese": PAESE,
                "quanti": CANDIDATI_PER_CATEGORIA,
            }),
            "passo 1 (candidati)",
            dormi,
        )
        letture += 1
        candidati = {c: [] for c in CATEGORIE}
        for riga in righe:
            candidati[riga["categoria"]].append(
                {"code": riga["code"], "popularity_key": riga["popularity_key"], "riga": riga["riga"]}
            )
        for categoria, tag in CATEGORIE.items():
            if not candidati[categoria]:
                raise ErroreAcquisizione(
                    f"la categoria {categoria} (tag {tag}) non ha prodotti in Italia nell'export: "
                    "correggere il tag nella decisione sul catalogo e in CATEGORIE prima di riprovare"
                )
        _scrivi_json(file_candidati, candidati)

    # Candidati salvati da una versione precedente, senza la posizione nel file: una lettura
    # della sola colonna `code` per tutte le categorie ancora da scaricare, poi si salvano.
    senza_riga = sorted({
        c["code"] for categoria in mancanti for c in candidati[categoria]
        if isinstance(c.get("code"), str) and not _e_riga(c.get("riga"))
    })
    if senza_riga:
        print(f"{FILE_CANDIDATI}: posizione nel file di {len(senza_riga)} candidati")
        parametri = {"parquet": sorgente} | {f"c{i}": codice for i, codice in enumerate(senza_riga)}
        trovate = _con_tentativi(lambda: esegui(sql_posizioni(senza_riga), parametri), "posizioni dei candidati", dormi)
        letture += 1
        posizioni = {r["code"]: r["riga"] for r in trovate}
        assenti = [codice for codice in senza_riga if codice not in posizioni]
        if assenti:
            raise ErroreAcquisizione(
                f"candidati non trovati nel file del commit salvato: {', '.join(assenti)}. "
                "Svuotare data/grezzi/ e rilanciare"
            )
        for categoria in mancanti:
            for c in candidati[categoria]:
                if c.get("code") in posizioni and not _e_riga(c.get("riga")):
                    c["riga"] = posizioni[c["code"]]
        _scrivi_json(file_candidati, candidati)

    for categoria, tag in CATEGORIE.items():
        file = grezzi / f"{categoria}.json"
        if file.exists():
            print(f"{file.name}: già presente, nessuna lettura")
            continue
        scelti = [c for c in candidati[categoria] if isinstance(c.get("code"), str) and _e_riga(c.get("riga"))]
        codici = [c["code"] for c in scelti]
        righe = []
        if scelti:
            print(f"{file.name}: lettura delle righe di {len(scelti)} candidati")
            parametri = {"parquet": sorgente, "lingue": LINGUE, "nutrienti": NUTRIENTI}
            sql = sql_righe([c["riga"] for c in scelti])
            righe = _con_tentativi(lambda: esegui(sql, parametri), f"passo 2 ({categoria})", dormi)
            letture += 1
        # Nell'ordine dei candidati (popolarità); a parità di codice resta l'ordine del file.
        posizione = {codice: i for i, codice in reversed(list(enumerate(codici)))}
        righe.sort(key=lambda r: posizione.get(r.get("code"), len(codici)))
        _scrivi_json(file, {"categoria": categoria, "tag": tag, "righe": righe})
        print(f"  {categoria}: {len(righe)} righe")
    return letture


# --- costruisci ------------------------------------------------------------------------


def cifre_32_bit(valore: float) -> float:
    """Un valore FLOAT del Parquet con le sue 7 cifre significative: 1.340000033 -> 1.34.

    I valori a 32 bit letti come numeri a 64 bit mostrano cifre che nel dato non ci sono:
    è solo rappresentazione, il valore non viene arrotondato oltre la sua precisione.
    """
    return float(f"{valore:.7g}")


def _testo(elenco, lingua: str) -> str | None:
    """Il testo di un elenco di {lang, text} per la lingua data, se c'è."""
    if isinstance(elenco, list):
        for voce in elenco:
            if isinstance(voce, dict) and voce.get("lang") == lingua and isinstance(voce.get("text"), str):
                return voce["text"]
    return None


def _da_parquet(riga: dict) -> dict:
    """Una riga del Parquet nella forma dell'API (punto 4 della decisione Parquet).

    `100g` è il campo `<nome>_100g` dell'API, già normalizzato da Open Food Facts (g; kcal e kJ)
    qualunque sia `unit`; `unit` e `value` sono quelli inseriti dal volontario e non si usano.
    Nessun valore convertito, stimato o completato: ciò che manca resta assente.
    """
    prodotto = {k: v for k, v in riga.items() if k not in ("product_name", "ingredients_text", "nutriments")}
    for campo, elenco, lingua in [
        ("product_name", "product_name", "main"),
        ("product_name_it", "product_name", "it"),
        ("ingredients_text", "ingredients_text", "main"),
    ]:
        testo = _testo(riga.get(elenco), lingua)
        if testo is not None:
            prodotto[campo] = testo
    nutrienti = riga.get("nutriments")
    if isinstance(nutrienti, list):
        prodotto["nutriments"] = {
            f"{n['name']}_100g": cifre_32_bit(n["100g"])
            for n in nutrienti
            if isinstance(n, dict) and n.get("name") in NUTRIENTI
            and isinstance(n.get("100g"), (int, float)) and not isinstance(n.get("100g"), bool)
        }
    return prodotto


def _ripulisci(prodotto: dict, categoria: str) -> dict:
    """Solo i campi della decisione, nello stesso ordine; i mancanti restano mancanti."""
    return {"categoria": categoria} | {campo: prodotto[campo] for campo in CAMPI if campo in prodotto}


def _righe(dati, origine: str) -> list[dict]:
    if not isinstance(dati, dict) or not isinstance(dati.get("righe"), list):
        raise ErroreAcquisizione(f"{origine}: manca l'elenco 'righe' scritto da 'scarica'")
    return [r for r in dati["righe"] if isinstance(r, dict)]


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
        file = grezzi / f"{categoria}.json"
        if not file.exists():
            raise ErroreAcquisizione(f"manca {file.name} (categoria {categoria}): eseguire prima 'scarica'")
        righe = _righe(_leggi_json(file), file.name)
        scelti = _seleziona((_da_parquet(r) for r in righe), visti, PRODOTTI_PER_CATEGORIA)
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
            "sorgente": {campo: acquisizione.get(campo) for campo in ("dataset", "commit", "file", "url")},
            "parametri_selezione": acquisizione.get("parametri"),
            "prodotti_per_categoria": conteggi,
            "totale": len(prodotti),
        },
        "prodotti": prodotti,
    }
    _scrivi_json(catalogo, risultato)
    return risultato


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
            letture = scarica(grezzi)
            print(f"Fatto: {letture} letture dall'export Parquet, nessuna richiesta all'API di "
                  "Open Food Facts. Ora: costruisci.")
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
    sys.exit(main())
