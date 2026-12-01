"""Script di acquisizione del catalogo (docs/mcp_prodotti/decisione-catalogo.md).

Nessun test usa la rete: `scarica` riceve una finta Open Food Facts (`FintoOFF`) al posto
della richiesta HTTP e un orologio finto al posto di `time.sleep`, così si controllano
richieste, attese e nuovi tentativi senza aspettare davvero.
"""

import json
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest

import acquisisci_catalogo as ac
from acquisisci_catalogo import ErroreAcquisizione, Risposta

ADESSO = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
TAG = ac.CATEGORIE  # {"biscotti": "en:biscuits", ...}
ORDINE = list(TAG)  # biscotti, cereali_colazione, snack_salati, creme_spalmabili


def prodotto(code, nome="Prodotto", **altri):
    p = {"code": code, "product_name": nome}
    p.update(altri)
    return p


def pagina_valida(categoria, n=30):
    """`n` prodotti validi con codici diversi per ogni categoria."""
    base = ORDINE.index(categoria) + 1
    return [prodotto(f"{base}000{i:03d}", f"{categoria} {i}") for i in range(n)]


def senza_nome(code):
    return {"code": code, "product_name": "", "product_name_it": "  "}


class Orologio:
    def __init__(self):
        self.t = 0.0
        self.attese = []

    def dormi(self, secondi):
        self.attese.append(secondi)
        self.t += secondi


class FintoOFF:
    """Risponde come /api/v2/search. `pagine`: {(categoria, n): prodotti};
    `guasti`: {(categoria, n): [429 | 503 | eccezione, ...]} consumati prima della risposta buona."""

    def __init__(self, orologio, pagine=None, guasti=None):
        self.orologio = orologio
        self.pagine = {(c, 1): pagina_valida(c) for c in ORDINE}
        self.pagine.update(pagine or {})
        self.guasti = {k: list(v) for k, v in (guasti or {}).items()}
        self.chiamate = []  # (istante, url, user_agent, (categoria, pagina))
        self.corpi = {}

    def __call__(self, url, user_agent):
        query = parse_qs(urlsplit(url).query)
        categoria = next(c for c, t in TAG.items() if t == query["categories_tags"][0])
        chiave = (categoria, int(query["page"][0]))
        self.chiamate.append((self.orologio.t, url, user_agent, chiave))
        guasti = self.guasti.get(chiave)
        if guasti:
            guasto = guasti.pop(0)
            if isinstance(guasto, Exception):
                raise guasto
            return Risposta(guasto, b"errore")
        prodotti = self.pagine.get(chiave, [])
        corpo = json.dumps(
            {"count": len(prodotti), "page": chiave[1], "page_size": 30, "products": prodotti}
        ).encode()
        self.corpi[chiave] = corpo
        return Risposta(200, corpo)

    def richieste(self, categoria=None):
        return [c[3] for c in self.chiamate if categoria is None or c[3][0] == categoria]


@pytest.fixture
def orologio():
    return Orologio()


def esegui_scarica(grezzi, orologio, off):
    return ac.scarica(grezzi, richiedi=off, dormi=orologio.dormi, adesso=lambda: ADESSO)


# --- scarica -------------------------------------------------------------------------


def test_una_ricerca_per_categoria_con_i_parametri_della_decisione(tmp_path, orologio):
    off = FintoOFF(orologio)
    esegui_scarica(tmp_path, orologio, off)

    assert off.richieste() == [(c, 1) for c in ORDINE]
    for (_, url, user_agent, (categoria, _)) in off.chiamate:
        parti = urlsplit(url)
        assert f"{parti.scheme}://{parti.netloc}{parti.path}" == ac.URL_RICERCA
        assert ac.URL_RICERCA == "https://world.openfoodfacts.org/api/v2/search"
        query = parse_qs(parti.query)
        assert query["categories_tags"] == [TAG[categoria]]
        assert query["countries_tags_en"] == ["italy"]
        assert query["sort_by"] == ["popularity_key"]
        assert query["page_size"] == ["30"]
        assert query["page"] == ["1"]
        assert set(query["fields"][0].split(",")) == set(ac.CAMPI)
        assert user_agent == "AssistenteSpesa/0.1 (progetto didattico)"


def test_categorie_della_decisione():
    assert TAG == {
        "biscotti": "en:biscuits",
        "cereali_colazione": "en:breakfast-cereals",
        "snack_salati": "en:salty-snacks",
        "creme_spalmabili": "en:sweet-spreads",
    }


def test_salva_le_risposte_cosi_come_sono(tmp_path, orologio):
    off = FintoOFF(orologio)
    esegui_scarica(tmp_path, orologio, off)

    for categoria in ORDINE:
        file = tmp_path / f"{categoria}-p1.json"
        assert file.read_bytes() == off.corpi[(categoria, 1)]


def test_pagina_2_se_restano_meno_di_20_validi_e_la_pagina_era_piena(tmp_path, orologio):
    p1 = pagina_valida("biscotti", 15) + [senza_nome(f"9{i:03d}") for i in range(15)]
    off = FintoOFF(orologio, pagine={("biscotti", 1): p1, ("biscotti", 2): pagina_valida("biscotti", 5)})
    esegui_scarica(tmp_path, orologio, off)

    assert off.richieste("biscotti") == [("biscotti", 1), ("biscotti", 2)]
    assert (tmp_path / "biscotti-p2.json").exists()
    assert off.richieste("cereali_colazione") == [("cereali_colazione", 1)]


def test_niente_pagina_2_se_la_pagina_1_non_era_piena(tmp_path, orologio):
    off = FintoOFF(orologio, pagine={("biscotti", 1): pagina_valida("biscotti", 10)})
    esegui_scarica(tmp_path, orologio, off)

    assert off.richieste("biscotti") == [("biscotti", 1)]


def test_mai_piu_di_due_pagine_per_categoria(tmp_path, orologio):
    invalidi = [senza_nome(f"9{i:03d}") for i in range(30)]
    off = FintoOFF(orologio, pagine={("biscotti", 1): invalidi, ("biscotti", 2): invalidi})
    esegui_scarica(tmp_path, orologio, off)

    assert off.richieste("biscotti") == [("biscotti", 1), ("biscotti", 2)]


def test_i_doppioni_di_categorie_precedenti_non_contano_come_validi(tmp_path, orologio):
    # 15 dei 30 cereali hanno lo stesso codice di un biscotto: ne restano 15 nuovi, serve la pagina 2.
    cereali = pagina_valida("biscotti", 15) + pagina_valida("cereali_colazione", 15)
    off = FintoOFF(orologio, pagine={("cereali_colazione", 1): cereali})
    esegui_scarica(tmp_path, orologio, off)

    assert off.richieste("cereali_colazione") == [("cereali_colazione", 1), ("cereali_colazione", 2)]


def test_ripresa_non_richiede_le_pagine_gia_salvate(tmp_path, orologio):
    for categoria in ORDINE[:2]:
        corpo = {"products": pagina_valida(categoria)}
        (tmp_path / f"{categoria}-p1.json").write_text(json.dumps(corpo), encoding="utf-8")
    off = FintoOFF(orologio)
    esegui_scarica(tmp_path, orologio, off)

    assert off.richieste() == [("snack_salati", 1), ("creme_spalmabili", 1)]


def test_se_tutto_e_gia_scaricato_nessuna_richiesta_e_acquisizione_invariata(tmp_path, orologio):
    esegui_scarica(tmp_path, orologio, FintoOFF(orologio))
    prima = (tmp_path / "acquisizione.json").read_bytes()

    off = FintoOFF(orologio)
    ac.scarica(
        tmp_path, richiedi=off, dormi=orologio.dormi,
        adesso=lambda: datetime(2026, 12, 2, tzinfo=UTC),
    )

    assert off.chiamate == []
    assert (tmp_path / "acquisizione.json").read_bytes() == prima


def test_almeno_7_secondi_tra_due_richieste(tmp_path, orologio):
    p1 = pagina_valida("biscotti", 10) + [senza_nome(f"9{i:03d}") for i in range(20)]
    off = FintoOFF(
        orologio,
        pagine={("biscotti", 1): p1},
        guasti={("snack_salati", 1): [503]},
    )
    esegui_scarica(tmp_path, orologio, off)

    istanti = [c[0] for c in off.chiamate]
    assert len(istanti) == 6  # 4 pagine 1, la pagina 2 dei biscotti, un nuovo tentativo
    assert all(b - a >= 7 for a, b in zip(istanti, istanti[1:]))


@pytest.mark.parametrize("guasto", [429, 500, 503, TimeoutError("scaduto"), OSError("rifiutata")])
def test_429_5xx_ed_errori_di_rete_attendono_60_secondi_e_riprovano(tmp_path, orologio, guasto):
    off = FintoOFF(orologio, guasti={("biscotti", 1): [guasto, guasto]})
    esegui_scarica(tmp_path, orologio, off)

    tentativi = [c[0] for c in off.chiamate if c[3] == ("biscotti", 1)]
    assert len(tentativi) == 3
    assert all(b - a >= 60 for a, b in zip(tentativi, tentativi[1:]))
    assert (tmp_path / "biscotti-p1.json").exists()


def test_dopo_due_nuovi_tentativi_si_ferma_e_tiene_le_pagine_salvate(tmp_path, orologio):
    off = FintoOFF(orologio, guasti={("snack_salati", 1): [429, 429, 429]})

    with pytest.raises(ErroreAcquisizione):
        esegui_scarica(tmp_path, orologio, off)

    assert off.richieste("snack_salati") == [("snack_salati", 1)] * 3
    assert off.richieste("creme_spalmabili") == []
    assert (tmp_path / "biscotti-p1.json").exists()
    assert (tmp_path / "cereali_colazione-p1.json").exists()
    assert not (tmp_path / "snack_salati-p1.json").exists()


def test_annuncia_un_nuovo_tentativo_solo_se_ce_ne_sara_uno(tmp_path, orologio, capsys):
    off = FintoOFF(orologio, guasti={("biscotti", 1): [503, 503, 503]})

    with pytest.raises(ErroreAcquisizione):
        esegui_scarica(tmp_path, orologio, off)

    assert capsys.readouterr().err.count("nuovo tentativo") == ac.MAX_NUOVI_TENTATIVI


def test_un_errore_4xx_diverso_da_429_ferma_subito(tmp_path, orologio):
    off = FintoOFF(orologio, guasti={("biscotti", 1): [404]})

    with pytest.raises(ErroreAcquisizione, match="404"):
        esegui_scarica(tmp_path, orologio, off)

    assert len(off.chiamate) == 1


def test_una_categoria_senza_prodotti_ferma_lo_script_nominando_il_tag(tmp_path, orologio):
    off = FintoOFF(orologio, pagine={("biscotti", 1): []})

    with pytest.raises(ErroreAcquisizione, match="en:biscuits"):
        esegui_scarica(tmp_path, orologio, off)

    assert len(off.chiamate) == 1
    assert not (tmp_path / "biscotti-p1.json").exists()


def test_una_risposta_non_json_ferma_lo_script(tmp_path, orologio):
    def richiedi(url, user_agent):
        return Risposta(200, b"<html>manutenzione</html>")

    with pytest.raises(ErroreAcquisizione):
        ac.scarica(tmp_path, richiedi=richiedi, dormi=orologio.dormi, adesso=lambda: ADESSO)

    assert not (tmp_path / "biscotti-p1.json").exists()


def test_scrive_acquisizione_json(tmp_path, orologio):
    esegui_scarica(tmp_path, orologio, FintoOFF(orologio))

    acquisizione = json.loads((tmp_path / "acquisizione.json").read_text(encoding="utf-8"))
    assert acquisizione["data"] == ADESSO.isoformat()
    assert acquisizione["user_agent"] == ac.USER_AGENT
    assert acquisizione["categorie"] == TAG
    assert acquisizione["parametri"]["sort_by"] == "popularity_key"


# --- costruisci ----------------------------------------------------------------------


def scrivi_grezzi(cartella, pagine, data=ADESSO):
    """`pagine`: {(categoria, n): prodotti}; le categorie non indicate hanno una pagina 1 valida."""
    tutte = {(c, 1): pagina_valida(c, 20) for c in ORDINE}
    tutte.update(pagine)
    for (categoria, n), prodotti in tutte.items():
        corpo = {"count": len(prodotti), "page": n, "page_size": 30, "products": prodotti}
        (cartella / f"{categoria}-p{n}.json").write_text(json.dumps(corpo), encoding="utf-8")
    acquisizione = {
        "data": data.isoformat(), "user_agent": ac.USER_AGENT, "url": ac.URL_RICERCA,
        "parametri": {"sort_by": "popularity_key"}, "categorie": TAG,
    }
    (cartella / "acquisizione.json").write_text(json.dumps(acquisizione), encoding="utf-8")


def esegui_costruisci(tmp_path, pagine=None):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, pagine or {})
    catalogo = tmp_path / "catalogo.json"
    ac.costruisci(grezzi, catalogo)
    return json.loads(catalogo.read_text(encoding="utf-8"))


def codici(catalogo, categoria=None):
    return [p["code"] for p in catalogo["prodotti"] if categoria is None or p["categoria"] == categoria]


def test_scarta_i_prodotti_senza_codice_o_senza_nome(tmp_path):
    biscotti = [
        prodotto("", "Senza codice"),
        {"product_name": "Codice mancante"},
        {"code": "111", "product_name": "", "product_name_it": ""},
        {"code": "112", "product_name": "   "},
        {"code": "113"},
        {"code": "114", "product_name": "Solo nome"},
        {"code": "115", "product_name_it": "Solo nome italiano"},
    ]
    catalogo = esegui_costruisci(tmp_path, {("biscotti", 1): biscotti})

    assert codici(catalogo, "biscotti") == ["114", "115"]


def test_un_doppione_resta_nella_prima_categoria(tmp_path):
    catalogo = esegui_costruisci(tmp_path, {
        ("biscotti", 1): [prodotto("500"), prodotto("501")],
        ("cereali_colazione", 1): [prodotto("501"), prodotto("502")],
    })

    assert codici(catalogo, "biscotti") == ["500", "501"]
    assert codici(catalogo, "cereali_colazione") == ["502"]


def test_un_doppione_nella_stessa_categoria_compare_una_volta(tmp_path):
    catalogo = esegui_costruisci(tmp_path, {
        ("biscotti", 1): [prodotto("500", "Primo"), prodotto("500", "Secondo")],
    })

    assert [p["product_name"] for p in catalogo["prodotti"] if p["code"] == "500"] == ["Primo"]


def test_tiene_i_primi_20_validi_per_popolarita_pagina_1_poi_pagina_2(tmp_path):
    p1 = [prodotto(f"1{i:02d}") for i in range(18)] + [senza_nome(f"9{i:02d}") for i in range(12)]
    p2 = [prodotto(f"2{i:02d}") for i in range(10)]
    catalogo = esegui_costruisci(tmp_path, {("biscotti", 1): p1, ("biscotti", 2): p2})

    assert codici(catalogo, "biscotti") == [f"1{i:02d}" for i in range(18)] + ["200", "201"]


def test_categorie_nell_ordine_della_decisione(tmp_path):
    catalogo = esegui_costruisci(tmp_path)

    categorie = [p["categoria"] for p in catalogo["prodotti"]]
    assert categorie == [c for c in ORDINE for _ in range(20)]


def test_i_dati_incompleti_restano_come_sono(tmp_path):
    incompleto = {
        "code": "700", "product_name": "Incompleto",
        "nutriscore_grade": None,
        "nutriments": {"fat_100g": 3},
        "allergens_tags": [],
    }
    catalogo = esegui_costruisci(tmp_path, {("biscotti", 1): [incompleto]})

    p = catalogo["prodotti"][0]
    assert p["nutriscore_grade"] is None
    assert p["nutriments"] == {"fat_100g": 3}
    assert p["allergens_tags"] == []
    for assente in ["traces_tags", "brands", "ingredients_text", "product_name_it"]:
        assert assente not in p


def test_tiene_solo_i_campi_e_i_nutrienti_della_decisione(tmp_path):
    completo = {
        "code": "800", "product_name": "Completo", "product_name_it": "Completo",
        "brands": "Marca, Altra", "nutriscore_grade": "c", "image_url": "http://x",
        "nutriments": {
            "energy-kcal_100g": 450, "energy-kj_100g": 1880, "fat_100g": 15,
            "sugars_100g": 22, "salt_100g": 0.5, "proteins_100g": 7,
            "fiber_100g": 3, "salt_serving": 0.1, "energy-kcal_unit": "kcal",
        },
        "allergens_tags": ["en:gluten"], "traces_tags": ["en:nuts"],
        "ingredients_text": "farina", "categories_tags": ["en:biscuits"],
        "countries_tags": ["en:italy"], "last_modified_t": 1700000000, "ecoscore_grade": "b",
    }
    catalogo = esegui_costruisci(tmp_path, {("biscotti", 1): [completo]})

    p = catalogo["prodotti"][0]
    assert set(p) == {"categoria", *ac.CAMPI}
    assert set(p["nutriments"]) == set(ac.NUTRIENTI) == {
        "energy-kcal_100g", "energy-kj_100g", "fat_100g", "sugars_100g", "salt_100g", "proteins_100g",
    }
    assert p["brands"] == "Marca, Altra"
    assert p["categoria"] == "biscotti"


def test_meta_con_licenza_acquisizione_e_conteggi(tmp_path):
    catalogo = esegui_costruisci(tmp_path, {("snack_salati", 1): pagina_valida("snack_salati", 12)})

    meta = catalogo["meta"]
    assert "ODbL" in meta["licenza"]
    assert "Open Food Facts" in meta["fonte"]
    assert meta["data_acquisizione"] == ADESSO.isoformat()
    assert meta["user_agent"] == ac.USER_AGENT
    assert meta["parametri_ricerca"] == {"sort_by": "popularity_key"}
    assert meta["prodotti_per_categoria"] == {
        "biscotti": 20, "cereali_colazione": 20, "snack_salati": 12, "creme_spalmabili": 20,
    }
    assert meta["totale"] == 72


def test_costruisci_e_deterministico_con_fine_riga_lf(tmp_path):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {("biscotti", 1): [prodotto("900", "Biscotto è più buono")]})

    ac.costruisci(grezzi, tmp_path / "a.json")
    ac.costruisci(grezzi, tmp_path / "b.json")

    a = (tmp_path / "a.json").read_bytes()
    assert a == (tmp_path / "b.json").read_bytes()
    assert b"\r\n" not in a
    assert "è più".encode() in a  # UTF-8 leggibile, non è


def test_errore_se_manca_acquisizione_json(tmp_path):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {})
    (grezzi / "acquisizione.json").unlink()

    with pytest.raises(ErroreAcquisizione, match="acquisizione.json"):
        ac.costruisci(grezzi, tmp_path / "catalogo.json")


def test_errore_se_manca_la_pagina_1_di_una_categoria(tmp_path):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {})
    (grezzi / "creme_spalmabili-p1.json").unlink()

    with pytest.raises(ErroreAcquisizione, match="creme_spalmabili"):
        ac.costruisci(grezzi, tmp_path / "catalogo.json")
    assert not (tmp_path / "catalogo.json").exists()


def test_errore_se_un_file_grezzo_non_e_json_valido(tmp_path):
    grezzi = tmp_path / "grezzi"
    grezzi.mkdir()
    scrivi_grezzi(grezzi, {})
    (grezzi / "biscotti-p1.json").write_text("{non json", encoding="utf-8")

    with pytest.raises(ErroreAcquisizione, match="biscotti-p1.json"):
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
