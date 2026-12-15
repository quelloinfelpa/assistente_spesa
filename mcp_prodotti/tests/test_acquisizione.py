"""Script di acquisizione del catalogo dall'export Parquet di Open Food Facts.

Regole in docs/mcp_prodotti/decisione-catalogo.md e decisione-catalogo-parquet.md.
Nessun test usa la rete: `scarica` legge un piccolo Parquet finto scritto in locale con DuckDB
(stesse colonne e stessi tipi dell'export vero), riceve il commit al posto dell'API di Hugging
Face e un orologio finto al posto di `time.sleep`.
"""

import http.server
import json
import threading
from datetime import UTC, datetime

import duckdb
import pytest

import acquisisci_catalogo as ac
from acquisisci_catalogo import ErroreAcquisizione

ADESSO = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)
TAG = ac.CATEGORIE  # {"biscotti": "en:biscuits", ...}
ORDINE = list(TAG)  # biscotti, cereali_colazione, snack_salati, creme_spalmabili

# Colonne e tipi come in food.parquet (verificati sui metadati dell'export il 4/12).
SCHEMA = {
    "code": "VARCHAR",
    "product_name": "STRUCT(lang VARCHAR, text VARCHAR)[]",
    "brands": "VARCHAR",
    "nutriscore_grade": "VARCHAR",
    "nutriments": 'STRUCT(name VARCHAR, value FLOAT, "100g" FLOAT, unit VARCHAR)[]',
    "allergens_tags": "VARCHAR[]",
    "traces_tags": "VARCHAR[]",
    "ingredients_text": "STRUCT(lang VARCHAR, text VARCHAR)[]",
    "categories_tags": "VARCHAR[]",
    "countries_tags": "VARCHAR[]",
    "last_modified_t": "BIGINT",
    "popularity_key": "BIGINT",
    "image_url": "VARCHAR",  # una colonna che lo script non deve leggere
}


def riga(code, tag="en:biscuits", pop=0, nome="Prodotto", paesi=("en:italy",), **altri):
    """Una riga nella forma dell'export Parquet."""
    r = {
        "code": code,
        "product_name": [{"lang": "main", "text": nome}] if nome is not None else None,
        "categories_tags": [tag] if isinstance(tag, str) else list(tag),
        "countries_tags": list(paesi),
        "popularity_key": pop,
    }
    r.update(altri)
    return r


def nutriente(nome, per100, unita="g", valore=None):
    return {"name": nome, "value": valore, "100g": per100, "unit": unita}


def righe_valide(categoria, n=35):
    """`n` prodotti italiani della categoria, dal più al meno popolare."""
    base = ORDINE.index(categoria) + 1
    return [riga(f"{base}000{i:03d}", TAG[categoria], pop=1000 - i, nome=f"{categoria} {i}") for i in range(n)]


def tutte_valide():
    return [r for c in ORDINE for r in righe_valide(c)]


def scrivi_parquet(file, righe):
    con = duckdb.connect()
    con.execute(f"CREATE TABLE t ({', '.join(f'{c} {t}' for c, t in SCHEMA.items())})")
    segnaposti = ", ".join("?" for _ in SCHEMA)
    con.executemany(f"INSERT INTO t VALUES ({segnaposti})", [[r.get(c) for c in SCHEMA] for r in righe])
    # Blocchi piccoli, come nell'export (circa 1.000 righe ciascuno su 4,8 milioni).
    con.execute(f"COPY t TO '{file.as_posix()}' (FORMAT parquet, ROW_GROUP_SIZE 8)")
    con.close()


class Orologio:
    def __init__(self):
        self.attese = []

    def dormi(self, secondi):
        self.attese.append(secondi)


class Fonte:
    """Sostituisce Hugging Face: commit attuale e indirizzo del Parquet per un commit."""

    def __init__(self, file, commit="abc123"):
        self.file = file
        self.commit = commit
        self.commit_chiesti = 0
        self.indirizzi_chiesti = []

    def commit_attuale(self):
        self.commit_chiesti += 1
        return self.commit

    def indirizzo(self, commit):
        self.indirizzi_chiesti.append(commit)
        return self.file.as_posix()


class Lettore:
    """Esegue le query con DuckDB vero; conta le chiamate e può fallire nelle chiamate indicate.

    Lettura 0 = passo 1 (candidati), letture 1-4 = passo 2 per le categorie in ordine.
    `guasti`: {numero di lettura: [eccezione, ...]} consumate prima della risposta buona; i nuovi
    tentativi restano sulla stessa lettura. `chiamate` conta anche i tentativi falliti.
    """

    def __init__(self, guasti=None):
        self.guasti = {k: list(v) for k, v in (guasti or {}).items()}
        self.chiamate = 0
        self.letture = 0

    def __call__(self, sql, parametri):
        self.chiamate += 1
        if self.guasti.get(self.letture):
            raise self.guasti[self.letture].pop(0)
        self.letture += 1
        return ac.esegui_duckdb(sql, parametri)


@pytest.fixture
def orologio():
    return Orologio()


@pytest.fixture
def parquet(tmp_path):
    file = tmp_path / "food.parquet"
    scrivi_parquet(file, tutte_valide())
    return file


def esegui_scarica(grezzi, orologio, fonte, lettore=None, risolvi=lambda url: url):
    return ac.scarica(
        grezzi,
        commit_attuale=fonte.commit_attuale,
        indirizzo=fonte.indirizzo,
        risolvi=risolvi,
        esegui=lettore or Lettore(),
        dormi=orologio.dormi,
        adesso=lambda: ADESSO,
    )


def leggi(file):
    return json.loads(file.read_text(encoding="utf-8"))


def codici_candidati(grezzi, categoria):
    return [c["code"] for c in leggi(grezzi / "candidati.json")[categoria]]


# --- costanti della decisione ---------------------------------------------------------


def test_categorie_della_decisione():
    assert TAG == {
        "biscotti": "en:biscuits",
        "cereali_colazione": "en:breakfast-cereals",
        "snack_salati": "en:salty-snacks",
        "creme_spalmabili": "en:sweet-spreads",
    }


def test_indirizzo_del_parquet_fissato_al_commit():
    assert ac.indirizzo_parquet("abc123") == (
        "https://huggingface.co/datasets/openfoodfacts/product-database/resolve/abc123/food.parquet"
    )


def test_duckdb_usa_lo_user_agent_del_progetto_e_accetta_l_asterisco_della_firma_cdn():
    con = ac.connetti()
    assert con.execute("SELECT current_setting('custom_user_agent')").fetchone()[0] == (
        "AssistenteSpesa/0.1 (progetto didattico)"
    )
    assert con.execute("SELECT current_setting('allow_asterisks_in_http_paths')").fetchone()[0] is True


def test_duckdb_legge_solo_i_byte_delle_colonne_e_tiene_in_memoria_i_metadati():
    # Misurato il 5/12 su beauty.parquet: senza queste impostazioni oltre 50 MiB per 1,5 MiB di colonne.
    con = ac.connetti()
    impostazione = lambda nome: con.execute(f"SELECT current_setting('{nome}')").fetchone()[0]  # noqa: E731
    assert impostazione("disable_parquet_prefetching") is True
    assert impostazione("enable_external_file_cache") is False
    assert impostazione("parquet_metadata_cache") is True
    assert impostazione("memory_limit") == "953.6 MiB"  # 1 GB


def test_il_lettore_usa_una_sola_connessione_per_tutte_le_query():
    lettore = ac.LettoreDuckDB()
    try:
        lettore("CREATE TEMP TABLE prova AS SELECT 42 AS x", {})
        assert lettore("SELECT x FROM prova WHERE x = $v", {"v": 42}) == [{"x": 42}]
    finally:
        lettore.chiudi()


def test_scarica_senza_lettore_ne_crea_uno_e_lo_chiude(tmp_path, orologio, parquet, monkeypatch):
    creati = []

    class LettoreRegistrato(ac.LettoreDuckDB):
        def __init__(self):
            super().__init__()
            self.chiuso = False
            creati.append(self)

        def chiudi(self):
            self.chiuso = True
            super().chiudi()

    monkeypatch.setattr(ac, "LettoreDuckDB", LettoreRegistrato)
    fonte = Fonte(parquet)
    ac.scarica(
        tmp_path / "grezzi", commit_attuale=fonte.commit_attuale, indirizzo=fonte.indirizzo,
        risolvi=lambda url: url, dormi=orologio.dormi, adesso=lambda: ADESSO,
    )

    assert len(creati) == 1 and creati[0].chiuso
    assert (tmp_path / "grezzi" / "creme_spalmabili.json").exists()


# --- indirizzo del CDN ----------------------------------------------------------------


class ServerLocale:
    """Server HTTP su 127.0.0.1 che risponde a ogni richiesta con `stato` e `intestazioni`."""

    def __init__(self, stato, intestazioni=None):
        richieste = self.richieste = []

        class Gestore(http.server.BaseHTTPRequestHandler):
            def _rispondi(self):
                richieste.append((self.command, self.path, self.headers.get("User-Agent")))
                self.send_response(stato)
                for nome, valore in (intestazioni or {}).items():
                    self.send_header(nome, valore)
                self.send_header("Content-Length", "0")
                self.end_headers()

            do_HEAD = do_GET = _rispondi

            def log_message(self, *argomenti):
                pass

        self.server = http.server.HTTPServer(("127.0.0.1", 0), Gestore)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def chiudi(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def server_locale():
    server = []

    def avvia(stato, intestazioni=None):
        server.append(ServerLocale(stato, intestazioni))
        return server[-1]

    yield avvia
    for s in server:
        s.chiudi()


def test_risolvi_cdn_restituisce_il_rimando_senza_seguirlo(server_locale):
    server = server_locale(302, {"Location": "https://cdn.esempio/food.parquet?firma=xyz"})

    assert ac.risolvi_cdn(f"{server.url}/resolve/abc/food.parquet") == "https://cdn.esempio/food.parquet?firma=xyz"
    assert server.richieste == [("HEAD", "/resolve/abc/food.parquet", ac.USER_AGENT)]


def test_risolvi_cdn_con_rimando_relativo(server_locale):
    server = server_locale(307, {"Location": "/altrove/food.parquet"})

    assert ac.risolvi_cdn(f"{server.url}/resolve/abc/food.parquet") == f"{server.url}/altrove/food.parquet"


def test_risolvi_cdn_senza_rimando_restituisce_lo_stesso_indirizzo(server_locale):
    server = server_locale(200)

    assert ac.risolvi_cdn(f"{server.url}/food.parquet") == f"{server.url}/food.parquet"


@pytest.mark.parametrize("stato", [429, 503])
def test_risolvi_cdn_su_429_o_5xx_solleva_un_errore_di_rete(server_locale, stato):
    server = server_locale(stato, {"Retry-After": "174"})

    with pytest.raises(OSError):
        ac.risolvi_cdn(f"{server.url}/food.parquet")


def test_scarica_risolve_una_volta_e_legge_dal_cdn_ma_salva_l_indirizzo_resolve(tmp_path, orologio, parquet):
    risolti = []

    def risolvi(url):
        risolti.append(url)
        return parquet.as_posix()  # il "CDN" è il file locale

    fonte = Fonte(tmp_path / "non-esiste.parquet", commit="abc123")
    esegui_scarica(tmp_path / "grezzi", orologio, fonte, risolvi=risolvi)

    assert risolti == [(tmp_path / "non-esiste.parquet").as_posix()]
    assert leggi(tmp_path / "grezzi" / "acquisizione.json")["url"] == ac.indirizzo_parquet("abc123")
    assert "firma" not in (tmp_path / "grezzi" / "acquisizione.json").read_text(encoding="utf-8")


def test_scarica_riprova_se_il_cdn_non_risponde(tmp_path, orologio, parquet):
    guasti = [OSError("HTTP 429")]

    def risolvi(url):
        if guasti:
            raise guasti.pop()
        return url

    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(parquet), risolvi=risolvi)

    assert orologio.attese == [60]
    assert (tmp_path / "grezzi" / "creme_spalmabili.json").exists()


# --- scarica, passo 1: candidati ------------------------------------------------------


def test_passo1_primi_30_italiani_per_categoria_in_ordine_di_popolarita(tmp_path, orologio):
    file = tmp_path / "food.parquet"
    straniero = riga("9999", "en:biscuits", pop=5000, paesi=("en:france",))
    scrivi_parquet(file, [straniero, *reversed(tutte_valide())])
    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(file))

    for categoria in ORDINE:
        attesi = [r["code"] for r in righe_valide(categoria)[:30]]
        assert codici_candidati(tmp_path / "grezzi", categoria) == attesi


def test_passo1_a_parita_di_popolarita_ordine_per_codice_e_popolarita_mancante_in_fondo(tmp_path, orologio):
    file = tmp_path / "food.parquet"
    biscotti = [riga("300", pop=10), riga("100", pop=10), riga("200", pop=None), riga("400", pop=50)]
    scrivi_parquet(file, biscotti + [r for c in ORDINE[1:] for r in righe_valide(c)])
    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(file))

    assert codici_candidati(tmp_path / "grezzi", "biscotti") == ["400", "100", "300", "200"]


def test_passo1_un_prodotto_di_due_categorie_e_candidato_in_entrambe(tmp_path, orologio):
    file = tmp_path / "food.parquet"
    doppio = riga("555", ("en:biscuits", "en:breakfast-cereals"), pop=9999)
    scrivi_parquet(file, [doppio, *tutte_valide()])
    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(file))

    assert codici_candidati(tmp_path / "grezzi", "biscotti")[0] == "555"
    assert codici_candidati(tmp_path / "grezzi", "cereali_colazione")[0] == "555"


def test_una_categoria_senza_prodotti_italiani_ferma_nominando_il_tag(tmp_path, orologio):
    file = tmp_path / "food.parquet"
    scrivi_parquet(file, [r for c in ORDINE if c != "snack_salati" for r in righe_valide(c)])

    with pytest.raises(ErroreAcquisizione, match="en:salty-snacks"):
        esegui_scarica(tmp_path / "grezzi", orologio, Fonte(file))

    assert not (tmp_path / "grezzi" / "candidati.json").exists()


# --- scarica, passo 2: righe dei candidati --------------------------------------------


def test_passo2_salva_le_righe_dei_candidati_nell_ordine_dei_candidati(tmp_path, orologio, parquet):
    grezzi = tmp_path / "grezzi"
    esegui_scarica(grezzi, orologio, Fonte(parquet))

    for categoria in ORDINE:
        contenuto = leggi(grezzi / f"{categoria}.json")
        assert contenuto["categoria"] == categoria
        assert contenuto["tag"] == TAG[categoria]
        assert [r["code"] for r in contenuto["righe"]] == codici_candidati(grezzi, categoria)


def test_passo2_righe_nella_forma_del_parquet_con_le_sole_colonne_della_decisione(tmp_path, orologio):
    file = tmp_path / "food.parquet"
    completo = riga(
        "10000000", pop=99999, nome="Frollini",
        brands="Marca, Altra", nutriscore_grade="d", image_url="http://x",
        product_name=[
            {"lang": "main", "text": "Frollini"},
            {"lang": "it", "text": "Frollini al burro"},
            {"lang": "fr", "text": "Sablés"},
        ],
        nutriments=[nutriente("salt", 1.34, "mg", 1340), nutriente("fiber", 3.0), nutriente("sugars", 22.0)],
        allergens_tags=["en:gluten"], traces_tags=["en:nuts"],
        ingredients_text=[{"lang": "main", "text": "farina"}, {"lang": "de", "text": "Mehl"}],
        last_modified_t=1700000000,
    )
    scrivi_parquet(file, [completo, *tutte_valide()])
    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(file))

    r = leggi(tmp_path / "grezzi" / "biscotti.json")["righe"][0]
    assert set(r) == set(ac.COLONNE_PARQUET)
    assert "image_url" not in r and "popularity_key" not in r
    # Si tengono solo le lingue main e it e i sei nutrienti, nella forma del Parquet.
    assert r["product_name"] == [{"lang": "main", "text": "Frollini"}, {"lang": "it", "text": "Frollini al burro"}]
    assert r["ingredients_text"] == [{"lang": "main", "text": "farina"}]
    assert [n["name"] for n in r["nutriments"]] == ["salt", "sugars"]
    assert r["nutriments"][0]["unit"] == "mg"
    assert r["brands"] == "Marca, Altra"
    assert r["allergens_tags"] == ["en:gluten"]


def test_passo1_salva_la_posizione_di_ogni_candidato_nel_file(tmp_path, orologio):
    file = tmp_path / "food.parquet"
    righe = [riga("9999", paesi=("en:france",)), *tutte_valide()]
    scrivi_parquet(file, righe)
    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(file))

    candidati = leggi(tmp_path / "grezzi" / "candidati.json")
    posizioni = {r["code"]: i for i, r in enumerate(righe)}
    for categoria in ORDINE:
        assert [c["riga"] for c in candidati[categoria]] == [posizioni[c["code"]] for c in candidati[categoria]]


def test_passo2_legge_le_righe_per_posizione_non_per_codice(tmp_path, orologio):
    # Un doppione del codice altrove nel file (non italiano, quindi non candidato) non entra nelle righe:
    # il passo 2 legge la riga scelta nel passo 1, così DuckDB salta i blocchi del file che non la contengono.
    file = tmp_path / "food.parquet"
    doppione = riga("1000000", "en:biscuits", pop=0, nome="Doppione", paesi=("en:france",))
    scrivi_parquet(file, [*tutte_valide(), doppione])
    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(file))

    righe = leggi(tmp_path / "grezzi" / "biscotti.json")["righe"]
    assert [r["product_name"][0]["text"] for r in righe if r["code"] == "1000000"] == ["biscotti 0"]
    assert "file_row_number" not in righe[0]


def test_ripresa_con_candidati_senza_posizione_le_cerca_una_volta_per_tutte_le_categorie(tmp_path, orologio, parquet):
    grezzi = tmp_path / "grezzi"
    esegui_scarica(grezzi, orologio, Fonte(parquet))
    candidati = leggi(grezzi / "candidati.json")
    attesi = {c: [x["riga"] for x in v] for c, v in candidati.items()}
    vecchi = {c: [{"code": x["code"], "popularity_key": x["popularity_key"]} for x in v] for c, v in candidati.items()}
    ac._scrivi_json(grezzi / "candidati.json", vecchi)  # come li scriveva la versione precedente
    for categoria in ORDINE:
        (grezzi / f"{categoria}.json").unlink()

    lettore = Lettore()
    assert esegui_scarica(grezzi, orologio, Fonte(parquet), lettore) == 5  # posizioni + 4 categorie
    assert lettore.chiamate == 5
    assert {c: [x["riga"] for x in v] for c, v in leggi(grezzi / "candidati.json").items()} == attesi
    assert [r["code"] for r in leggi(grezzi / "biscotti.json")["righe"]] == codici_candidati(grezzi, "biscotti")


def test_ripresa_con_un_candidato_non_trovato_nel_file_si_ferma(tmp_path, orologio, parquet):
    grezzi = tmp_path / "grezzi"
    esegui_scarica(grezzi, orologio, Fonte(parquet))
    vecchi = {c: [{"code": x["code"]} for x in v] for c, v in leggi(grezzi / "candidati.json").items()}
    vecchi["biscotti"][0]["code"] = "0000000000000"
    ac._scrivi_json(grezzi / "candidati.json", vecchi)
    for categoria in ORDINE:
        (grezzi / f"{categoria}.json").unlink()

    with pytest.raises(ErroreAcquisizione, match="0000000000000"):
        esegui_scarica(grezzi, orologio, Fonte(parquet))


def test_scrive_acquisizione_con_commit_e_parametri(tmp_path, orologio, parquet):
    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(parquet, commit="abc123"))

    acquisizione = leggi(tmp_path / "grezzi" / "acquisizione.json")
    assert acquisizione["data"] == ADESSO.isoformat()
    assert acquisizione["user_agent"] == ac.USER_AGENT
    assert acquisizione["dataset"] == "openfoodfacts/product-database"
    assert acquisizione["commit"] == "abc123"
    assert acquisizione["file"] == "food.parquet"
    assert acquisizione["url"] == ac.indirizzo_parquet("abc123")
    assert acquisizione["categorie"] == TAG
    assert acquisizione["parametri"] == {
        "paese": "en:italy",
        "ordine": "popularity_key decrescente, poi code crescente",
        "candidati_per_categoria": 30,
        "prodotti_per_categoria": 20,
    }


def test_restituisce_il_numero_di_letture(tmp_path, orologio, parquet):
    assert esegui_scarica(tmp_path / "grezzi", orologio, Fonte(parquet)) == 5  # passo 1 + 4 categorie


# --- scarica, ripresa -----------------------------------------------------------------


def test_ripresa_usa_il_commit_salvato(tmp_path, orologio, parquet):
    grezzi = tmp_path / "grezzi"
    esegui_scarica(grezzi, orologio, Fonte(parquet, commit="vecchio"))
    (grezzi / "creme_spalmabili.json").unlink()

    fonte = Fonte(parquet, commit="nuovo")
    esegui_scarica(grezzi, orologio, fonte)

    assert fonte.commit_chiesti == 0
    assert fonte.indirizzi_chiesti == ["vecchio"]
    assert leggi(grezzi / "acquisizione.json")["commit"] == "vecchio"


def test_ripresa_non_rilegge_i_file_gia_salvati(tmp_path, orologio, parquet):
    grezzi = tmp_path / "grezzi"
    esegui_scarica(grezzi, orologio, Fonte(parquet))
    prima = {f.name: f.read_bytes() for f in grezzi.iterdir()}
    (grezzi / "snack_salati.json").unlink()
    (grezzi / "creme_spalmabili.json").unlink()

    lettore = Lettore()
    esegui_scarica(grezzi, orologio, Fonte(parquet), lettore)

    assert lettore.chiamate == 2  # solo il passo 2 delle due categorie mancanti
    assert {f.name: f.read_bytes() for f in grezzi.iterdir()} == prima


def test_se_tutto_e_gia_scaricato_nessuna_lettura(tmp_path, orologio, parquet):
    grezzi = tmp_path / "grezzi"
    esegui_scarica(grezzi, orologio, Fonte(parquet))

    fonte = Fonte(parquet)
    lettore = Lettore()
    assert esegui_scarica(grezzi, orologio, fonte, lettore) == 0
    assert lettore.chiamate == 0
    assert fonte.commit_chiesti == 0


# --- scarica, errori ------------------------------------------------------------------


@pytest.mark.parametrize("guasto", [duckdb.IOException("rete"), duckdb.HTTPException("HTTP 503"), OSError("rifiutata")])
def test_errore_di_rete_attende_60_secondi_e_riprova(tmp_path, orologio, parquet, guasto):
    lettore = Lettore(guasti={0: [guasto, guasto]})
    esegui_scarica(tmp_path / "grezzi", orologio, Fonte(parquet), lettore)

    assert orologio.attese == [60, 60]
    assert lettore.chiamate == 7  # 3 tentativi del passo 1 + 4 categorie
    assert (tmp_path / "grezzi" / "creme_spalmabili.json").exists()


def test_dopo_due_nuovi_tentativi_si_ferma_e_tiene_i_file_salvati(tmp_path, orologio, parquet):
    errore = duckdb.IOException("rete")
    lettore = Lettore(guasti={3: [errore, errore, errore]})  # passo 2 di snack_salati

    with pytest.raises(ErroreAcquisizione, match="rilanciare"):
        esegui_scarica(tmp_path / "grezzi", orologio, Fonte(parquet), lettore)

    grezzi = tmp_path / "grezzi"
    assert lettore.chiamate == 6  # passo 1, biscotti, cereali, 3 tentativi per gli snack
    assert (grezzi / "candidati.json").exists()
    assert (grezzi / "biscotti.json").exists()
    assert (grezzi / "cereali_colazione.json").exists()
    assert not (grezzi / "snack_salati.json").exists()
    assert not (grezzi / "creme_spalmabili.json").exists()


def test_errore_di_rete_nel_leggere_il_commit_riprova(tmp_path, orologio, parquet):
    fonte = Fonte(parquet)
    guasti = [OSError("rete")]

    def commit_attuale():
        if guasti:
            raise guasti.pop()
        return fonte.commit_attuale()

    ac.scarica(
        tmp_path / "grezzi", commit_attuale=commit_attuale, indirizzo=fonte.indirizzo,
        risolvi=lambda url: url, esegui=Lettore(), dormi=orologio.dormi, adesso=lambda: ADESSO,
    )

    assert orologio.attese == [60]
    assert leggi(tmp_path / "grezzi" / "acquisizione.json")["commit"] == "abc123"


def test_un_errore_che_non_e_di_rete_ferma_subito(tmp_path, orologio, parquet):
    lettore = Lettore(guasti={0: [duckdb.BinderException("colonna mancante")]})

    with pytest.raises(ErroreAcquisizione, match="colonna mancante"):
        esegui_scarica(tmp_path / "grezzi", orologio, Fonte(parquet), lettore)

    assert lettore.chiamate == 1
    assert orologio.attese == []


# --- costruisci -----------------------------------------------------------------------


def riga_grezza(code, nome="Prodotto", **altri):
    """Riga di grezzi/<categoria>.json: come la salva il passo 2 (senza popularity_key)."""
    r = {c: None for c in ac.COLONNE_PARQUET}
    r["code"] = code
    r["product_name"] = [{"lang": "main", "text": nome}] if nome is not None else None
    r.update(altri)
    return r


def grezze_valide(categoria, n=20):
    base = ORDINE.index(categoria) + 1
    return [riga_grezza(f"{base}000{i:03d}", f"{categoria} {i}") for i in range(n)]


def scrivi_grezzi(cartella, righe):
    """`righe`: {categoria: righe}; le categorie non indicate hanno 20 righe valide."""
    tutte = {c: grezze_valide(c) for c in ORDINE}
    tutte.update(righe)
    for categoria, elenco in tutte.items():
        contenuto = {"categoria": categoria, "tag": TAG[categoria], "righe": elenco}
        (cartella / f"{categoria}.json").write_text(json.dumps(contenuto), encoding="utf-8")
    acquisizione = {
        "data": ADESSO.isoformat(), "user_agent": ac.USER_AGENT,
        "dataset": "openfoodfacts/product-database", "commit": "abc123", "file": "food.parquet",
        "url": ac.indirizzo_parquet("abc123"), "parametri": {"paese": "en:italy"}, "categorie": TAG,
    }
    (cartella / "acquisizione.json").write_text(json.dumps(acquisizione), encoding="utf-8")


def esegui_costruisci(tmp_path, righe=None):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, righe or {})
    catalogo = tmp_path / "catalogo.json"
    ac.costruisci(grezzi, catalogo)
    return leggi(catalogo)


def codici(catalogo, categoria=None):
    return [p["code"] for p in catalogo["prodotti"] if categoria is None or p["categoria"] == categoria]


def primo(catalogo):
    return catalogo["prodotti"][0]


def test_nome_main_in_product_name_e_italiano_in_product_name_it(tmp_path):
    nomi = [{"lang": "main", "text": "Frollini"}, {"lang": "it", "text": "Frollini al burro"}]
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [riga_grezza("1", product_name=nomi)]}))

    assert p["product_name"] == "Frollini"
    assert p["product_name_it"] == "Frollini al burro"


def test_senza_nome_italiano_product_name_it_resta_assente(tmp_path):
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [riga_grezza("1", "Frollini")]}))

    assert p["product_name"] == "Frollini"
    assert "product_name_it" not in p


def test_ingredienti_main_in_ingredients_text(tmp_path):
    ingredienti = [{"lang": "main", "text": "farina, zucchero"}, {"lang": "it", "text": "farina"}]
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [riga_grezza("1", ingredients_text=ingredienti)]}))

    assert p["ingredients_text"] == "farina, zucchero"


@pytest.mark.parametrize("ingredienti", [None, [], [{"lang": "it", "text": "farina"}]])
def test_senza_ingredienti_main_ingredients_text_resta_assente(tmp_path, ingredienti):
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [riga_grezza("1", ingredients_text=ingredienti)]}))

    assert "ingredients_text" not in p


def test_nutrienti_da_100g_qualunque_sia_l_unita_senza_usare_value(tmp_path):
    nutrienti = [
        nutriente("salt", 1.340000033378601, "mg", 1340.0),  # come nell'export: 1340 mg -> 1,34 g
        nutriente("energy-kcal", 960.0, "kcal", 240.0),  # value per porzione, 100g per 100 g
        nutriente("energy-kj", 4020.0, "kJ"),
        nutriente("fat", 15.0), nutriente("sugars", 0.30000001192092896), nutriente("proteins", 7.0, ""),
    ]
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [riga_grezza("1", nutriments=nutrienti)]}))

    assert p["nutriments"] == {
        "salt_100g": 1.34, "energy-kcal_100g": 960.0, "energy-kj_100g": 4020.0,
        "fat_100g": 15.0, "sugars_100g": 0.3, "proteins_100g": 7.0,
    }


@pytest.mark.parametrize("valore, atteso", [
    (1.340000033378601, 1.34),
    (0.009999999776482582, 0.01),
    (12.699999809265137, 12.7),
    (4590.0, 4590.0),
    (0.0, 0.0),
])
def test_valori_a_32_bit_scritti_con_7_cifre_significative(valore, atteso):
    assert ac.cifre_32_bit(valore) == atteso


def test_nutriente_con_100g_nullo_o_mancante_resta_assente(tmp_path):
    nutrienti = [nutriente("salt", None, "mg", 750.0), nutriente("fat", 3.0), nutriente("fiber", 2.0)]
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [riga_grezza("1", nutriments=nutrienti)]}))

    assert p["nutriments"] == {"fat_100g": 3.0}


def test_senza_nutrienti_nutriments_resta_assente(tmp_path):
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [riga_grezza("1", nutriments=None)]}))

    assert "nutriments" not in p


def test_gli_altri_campi_restano_come_sono_anche_se_nulli(tmp_path):
    grezza = riga_grezza(
        "1", brands=None, nutriscore_grade=None, allergens_tags=[], traces_tags=None,
        categories_tags=["en:biscuits"], countries_tags=["en:italy"], last_modified_t=1700000000,
    )
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [grezza]}))

    assert p["brands"] is None
    assert p["nutriscore_grade"] is None
    assert p["allergens_tags"] == []
    assert p["traces_tags"] is None
    assert p["categories_tags"] == ["en:biscuits"]
    assert p["last_modified_t"] == 1700000000


def test_tiene_solo_i_campi_della_decisione(tmp_path):
    grezza = riga_grezza(
        "1", product_name=[{"lang": "main", "text": "A"}, {"lang": "it", "text": "B"}],
        brands="Marca", nutriscore_grade="c", nutriments=[nutriente("fat", 1.0)],
        allergens_tags=["en:gluten"], traces_tags=["en:nuts"],
        ingredients_text=[{"lang": "main", "text": "farina"}], categories_tags=["en:biscuits"],
        countries_tags=["en:italy"], last_modified_t=1, image_url="http://x",
    )
    p = primo(esegui_costruisci(tmp_path, {"biscotti": [grezza]}))

    assert set(p) == {"categoria", *ac.CAMPI}
    assert p["categoria"] == "biscotti"


def test_scarta_i_prodotti_senza_codice_o_senza_nome(tmp_path):
    biscotti = [
        riga_grezza("", "Senza codice"),
        riga_grezza(None, "Codice nullo"),
        riga_grezza("111", None),
        riga_grezza("112", product_name=[]),
        riga_grezza("113", "   "),
        riga_grezza("114", product_name=[{"lang": "fr", "text": "Seulement français"}]),
        riga_grezza("115", "Solo nome"),
        riga_grezza("116", product_name=[{"lang": "main", "text": ""}, {"lang": "it", "text": "Solo italiano"}]),
    ]
    catalogo = esegui_costruisci(tmp_path, {"biscotti": biscotti})

    assert codici(catalogo, "biscotti") == ["115", "116"]


def test_un_doppione_resta_nella_prima_categoria(tmp_path):
    catalogo = esegui_costruisci(tmp_path, {
        "biscotti": [riga_grezza("500"), riga_grezza("501")],
        "cereali_colazione": [riga_grezza("501"), riga_grezza("502")],
    })

    assert codici(catalogo, "biscotti") == ["500", "501"]
    assert codici(catalogo, "cereali_colazione") == ["502"]


def test_un_doppione_nella_stessa_categoria_compare_una_volta(tmp_path):
    catalogo = esegui_costruisci(tmp_path, {"biscotti": [riga_grezza("500", "Primo"), riga_grezza("500", "Secondo")]})

    assert [p["product_name"] for p in catalogo["prodotti"] if p["code"] == "500"] == ["Primo"]


def test_tiene_i_primi_20_validi_nell_ordine_dei_candidati(tmp_path):
    righe = [riga_grezza(f"1{i:02d}") for i in range(18)] + [riga_grezza(f"9{i:02d}", None) for i in range(5)]
    righe += [riga_grezza(f"2{i:02d}") for i in range(7)]
    catalogo = esegui_costruisci(tmp_path, {"biscotti": righe})

    assert codici(catalogo, "biscotti") == [f"1{i:02d}" for i in range(18)] + ["200", "201"]


def test_categorie_nell_ordine_della_decisione(tmp_path):
    catalogo = esegui_costruisci(tmp_path)

    assert [p["categoria"] for p in catalogo["prodotti"]] == [c for c in ORDINE for _ in range(20)]


def test_meta_con_licenza_fonte_e_conteggi(tmp_path):
    catalogo = esegui_costruisci(tmp_path, {"snack_salati": grezze_valide("snack_salati", 12)})

    meta = catalogo["meta"]
    assert "ODbL" in meta["licenza"]
    assert "Open Food Facts" in meta["fonte"]
    assert meta["data_acquisizione"] == ADESSO.isoformat()
    assert meta["user_agent"] == ac.USER_AGENT
    assert meta["sorgente"] == {
        "dataset": "openfoodfacts/product-database", "commit": "abc123", "file": "food.parquet",
        "url": ac.indirizzo_parquet("abc123"),
    }
    assert meta["parametri_selezione"] == {"paese": "en:italy"}
    assert meta["prodotti_per_categoria"] == {
        "biscotti": 20, "cereali_colazione": 20, "snack_salati": 12, "creme_spalmabili": 20,
    }
    assert meta["totale"] == 72


def test_costruisci_e_deterministico_con_fine_riga_lf(tmp_path):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {"biscotti": [riga_grezza("900", "Biscotto è più buono")]})

    ac.costruisci(grezzi, tmp_path / "a.json")
    ac.costruisci(grezzi, tmp_path / "b.json")

    a = (tmp_path / "a.json").read_bytes()
    assert a == (tmp_path / "b.json").read_bytes()
    assert b"\r\n" not in a
    assert "è più".encode() in a


def test_errore_se_manca_acquisizione_json(tmp_path):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {})
    (grezzi / "acquisizione.json").unlink()

    with pytest.raises(ErroreAcquisizione, match="acquisizione.json"):
        ac.costruisci(grezzi, tmp_path / "catalogo.json")


def test_errore_se_manca_il_file_di_una_categoria(tmp_path):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {})
    (grezzi / "creme_spalmabili.json").unlink()

    with pytest.raises(ErroreAcquisizione, match="creme_spalmabili"):
        ac.costruisci(grezzi, tmp_path / "catalogo.json")
    assert not (tmp_path / "catalogo.json").exists()


@pytest.mark.parametrize("testo", ["{non json", '{"categoria": "biscotti"}'])
def test_errore_se_un_file_grezzo_non_e_valido(tmp_path, testo):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {})
    (grezzi / "biscotti.json").write_text(testo, encoding="utf-8")

    with pytest.raises(ErroreAcquisizione, match="biscotti.json"):
        ac.costruisci(grezzi, tmp_path / "catalogo.json")


def test_main_costruisci_scrive_il_catalogo_nella_cartella_dati(tmp_path):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {})

    assert ac.main(["costruisci", "--dati", str(tmp_path)]) == 0
    assert (tmp_path / "catalogo.json").exists()


def test_main_restituisce_1_e_non_scrive_se_costruisci_fallisce(tmp_path):
    (tmp_path / "grezzi").mkdir()

    assert ac.main(["costruisci", "--dati", str(tmp_path)]) == 1
    assert not (tmp_path / "catalogo.json").exists()


# --- da capo a fondo ------------------------------------------------------------------


def test_scarica_poi_costruisci_dal_parquet_al_catalogo(tmp_path, orologio):
    file = tmp_path / "food.parquet"
    frollini = riga(
        "10000000", pop=99999, nome="Frollini",
        product_name=[{"lang": "main", "text": "Frollini"}, {"lang": "it", "text": "Frollini al burro"}],
        nutriments=[nutriente("salt", 1.34, "mg", 1340.0), nutriente("sugars", 22.5)],
        allergens_tags=["en:gluten", "en:milk"], traces_tags=[], brands="Marca",
        ingredients_text=[{"lang": "main", "text": "farina, burro"}],
    )
    scrivi_parquet(file, [frollini, *tutte_valide()])
    grezzi = tmp_path / "grezzi"
    esegui_scarica(grezzi, orologio, Fonte(file))
    catalogo = ac.costruisci(grezzi, tmp_path / "catalogo.json")

    p = primo(catalogo)
    assert p["code"] == "10000000"
    assert p["product_name_it"] == "Frollini al burro"
    assert p["nutriments"] == {"salt_100g": 1.34, "sugars_100g": 22.5}
    assert p["allergens_tags"] == ["en:gluten", "en:milk"]
    assert p["ingredients_text"] == "farina, burro"
    assert catalogo["meta"]["prodotti_per_categoria"] == {c: 20 for c in ORDINE}
    assert catalogo["meta"]["sorgente"]["commit"] == "abc123"
