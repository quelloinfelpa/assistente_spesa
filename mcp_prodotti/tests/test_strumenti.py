"""I tre strumenti sul catalogo finto (tests/dati/catalogo_finto.json), secondo docs/contratti/prodotti.md.

I test chiamano direttamente le funzioni degli strumenti, senza passare da MCP.
Ogni prodotto del catalogo finto copre un caso: vedere i commenti accanto ai codici.
"""

import pytest

from mcp_prodotti import strumenti
from mcp_prodotti.risposte import AVVISO

FROLLINI = "8000000000011"     # dati completi e coerenti; allergeni, tracce e ingredienti compilati
INTEGRALI = "8000000000028"    # valori fuori soglia, Nutri-Score "unknown", marca vuota, ingredienti vuoti
FIOCCHI = "8000000000035"      # kcal e kJ incoerenti oltre il 10%; glutine sia negli allergeni sia nelle tracce
CREMA = "8000000000042"        # dati completi; manca il campo traces_tags
PATATINE = "8000000000059"     # valori esattamente ai bordi; Nutri-Score "not-applicable"; campi dei tag assenti
CACAO = "8000000000066"        # stessa marca dei frollini
SECCHI = "8000000000073"       # sale 0.5 come il cacao (pari merito)
MIELE = "8000000000080"        # kcal e kJ incoerenti del 9,8%: dentro la tolleranza
SOIA = "8000000000097"         # kcal e kJ incoerenti del 10,2%: fuori dalla tolleranza
AVENA = "8000000000103"
CRACKER = "0012345678905"      # zero iniziale; solo le kcal, nessuna marca, allergens_tags non è un elenco
INESISTENTE = "0000000000000"

CAMPI_VALORI = ["energia_kcal", "energia_kj", "grassi_g", "zuccheri_g", "sale_g", "proteine_g"]
CAMPI_PRODOTTO = {"codice_a_barre", "nome", "marca", "categoria", "nutriscore", "valori_100g", "non_verificabili"}


def controlla_ok(risposta):
    assert set(risposta) == {"esito", "dati"}
    assert risposta["esito"] == "ok"
    assert risposta["dati"]["avviso"] == AVVISO


def controlla_errore(risposta, codice):
    assert set(risposta) == {"esito", "errore"}
    assert risposta["esito"] == "errore"
    assert risposta["errore"]["codice"] == codice
    assert risposta["errore"]["messaggio"].strip()


def prodotto(codice):
    risposta = strumenti.cerca_prodotto(codice_a_barre=codice)
    controlla_ok(risposta)
    [trovato] = risposta["dati"]["prodotti"]
    assert set(trovato) == CAMPI_PRODOTTO
    assert set(trovato["valori_100g"]) == set(CAMPI_VALORI)
    return trovato


# --- cerca_prodotto: conversione dal formato di Open Food Facts --------------------------------

def test_prodotto_completo_nel_formato_del_contratto():
    assert prodotto(FROLLINI) == {
        "codice_a_barre": FROLLINI,
        "nome": "Frollini al burro",            # product_name_it prima di product_name
        "marca": "Mulino Felice",               # la prima marca di brands
        "categoria": "biscotti",
        "nutriscore": "d",
        "valori_100g": {"energia_kcal": 480, "energia_kj": 2008, "grassi_g": 20, "zuccheri_g": 24, "sale_g": 0.6, "proteine_g": 7},
        "non_verificabili": [],
    }


def test_nome_da_product_name_se_manca_quello_italiano():
    assert prodotto(INTEGRALI)["nome"] == "Biscotti integrali"


@pytest.mark.parametrize("codice", [INTEGRALI, CRACKER])
def test_marca_vuota_o_assente_e_null(codice):
    assert prodotto(codice)["marca"] is None


def test_valori_fuori_soglia_o_non_numerici_sono_non_verificabili():
    trovato = prodotto(INTEGRALI)
    # 950 kcal (> 900), grassi 150 g (> 100), sale negativo, proteine "abc", zuccheri e kJ assenti.
    assert trovato["valori_100g"] == {k: None for k in CAMPI_VALORI}
    assert trovato["non_verificabili"] == ["nutriscore", *CAMPI_VALORI]


def test_valori_esattamente_al_limite_sono_validi_ma_un_testo_no():
    trovato = prodotto(PATATINE)
    # 900 kcal, grassi 100 g, zuccheri 0: ammessi. Proteine "6.5" è un testo: mai convertito.
    assert trovato["valori_100g"] == {
        "energia_kcal": 900, "energia_kj": 3765.6, "grassi_g": 100, "zuccheri_g": 0, "sale_g": 1.5, "proteine_g": None,
    }
    assert trovato["non_verificabili"] == ["nutriscore", "proteine_g"]


def test_kcal_e_kj_incoerenti_oltre_il_10_per_cento_entrambi_null():
    trovato = prodotto(FIOCCHI)  # 380 kcal = 1590 kJ attesi, dichiarati 1800 (+13%)
    assert trovato["valori_100g"]["energia_kcal"] is None and trovato["valori_100g"]["energia_kj"] is None
    assert trovato["non_verificabili"] == ["energia_kcal", "energia_kj"]


def test_kcal_e_kj_dentro_la_tolleranza_restano():
    assert prodotto(MIELE)["valori_100g"]["energia_kj"] == 459.5      # 418,4 attesi: +9,8%
    assert prodotto(SOIA)["valori_100g"]["energia_kj"] is None        # 418,4 attesi: +10,2%


def test_kj_mancante_non_rende_dubbie_le_kcal():
    trovato = prodotto(CRACKER)
    assert trovato["valori_100g"] == {"energia_kcal": 410, **{k: None for k in CAMPI_VALORI[1:]}}
    assert trovato["non_verificabili"] == ["nutriscore", *CAMPI_VALORI[1:]]


@pytest.mark.parametrize("codice,atteso", [(FIOCCHI, "a"), (INTEGRALI, None), (PATATINE, None), (CRACKER, None)])
def test_nutriscore_solo_lettere_da_a_a_e(codice, atteso):
    # "A" → "a"; "unknown", "not-applicable" e campo assente → null.
    assert prodotto(codice)["nutriscore"] == atteso


def test_codice_con_zero_iniziale():
    assert prodotto(CRACKER)["codice_a_barre"] == CRACKER


# --- cerca_prodotto: ricerca ed errori ---------------------------------------------------------

def test_cerca_per_nome_ignora_maiuscole_e_cerca_nella_marca():
    risposta = strumenti.cerca_prodotto(nome="  MULINO felice ")
    controlla_ok(risposta)
    assert [p["codice_a_barre"] for p in risposta["dati"]["prodotti"]] == [FROLLINI, CACAO]


def test_cerca_con_categoria():
    # "cr" compare anche in "Crema alle nocciole", che la categoria esclude.
    risposta = strumenti.cerca_prodotto(nome="cr", categoria="snack_salati")
    controlla_ok(risposta)
    assert [p["codice_a_barre"] for p in risposta["dati"]["prodotti"]] == [PATATINE, CRACKER]


def test_troppe_corrispondenze_con_esempi():
    risposta = strumenti.cerca_prodotto(nome="biscotti")  # 6 prodotti
    controlla_errore(risposta, "troppe_corrispondenze")
    dettagli = risposta["errore"]["dettagli"]
    assert dettagli["totale"] == 6
    assert len(dettagli["esempi"]) == 5
    assert set(dettagli["esempi"][0]) == {"codice_a_barre", "nome", "marca"}


def test_categoria_restringe_sotto_il_massimo():
    risposta = strumenti.cerca_prodotto(nome="biscotti", categoria="cereali_colazione")
    controlla_errore(risposta, "nessun_prodotto")


def test_nessun_prodotto():
    controlla_errore(strumenti.cerca_prodotto(nome="tiramisù"), "nessun_prodotto")
    controlla_errore(strumenti.cerca_prodotto(codice_a_barre=INESISTENTE), "nessun_prodotto")


@pytest.mark.parametrize("argomenti", [
    {},
    {"nome": "  "},
    {"nome": "biscotti", "codice_a_barre": FROLLINI},
    {"nome": "biscotti", "categoria": "gelati"},
])
def test_cerca_parametri_non_validi(argomenti):
    controlla_errore(strumenti.cerca_prodotto(**argomenti), "parametri_non_validi")


# --- verifica_allergeni ------------------------------------------------------------------------

def esiti(codice, allergeni):
    risposta = strumenti.verifica_allergeni(codice_a_barre=codice, allergeni=allergeni)
    controlla_ok(risposta)
    return risposta["dati"]["risultati"]


def test_presente_tracce_assente_con_campo_e_motivo():
    risultati = esiti(FROLLINI, ["glutine", "nocciole", "sesamo"])
    assert risultati == [
        {"allergene": "glutine", "categoria": "glutine", "esito": "presente", "campo": "allergens_tags",
         "motivo": "en:gluten presente tra gli allergeni dichiarati"},
        {"allergene": "nocciole", "categoria": "frutta a guscio", "esito": "tracce", "campo": "traces_tags",
         "motivo": "en:nuts presente tra le tracce dichiarate"},
        {"allergene": "sesamo", "categoria": "sesamo", "esito": "assente",
         "campo": "allergens_tags, traces_tags, ingredients_text",
         "motivo": "ingredienti compilati, en:sesame-seeds non presente né tra gli allergeni né tra le tracce"},
    ]


def test_un_risultato_per_allergene_nello_stesso_ordine_anche_con_sinonimi_e_maiuscole():
    risultati = esiti(FROLLINI, [" LATTE ", "Uovo", "frumento", "soia"])
    assert [r["allergene"] for r in risultati] == ["LATTE", "Uovo", "frumento", "soia"]
    assert [(r["categoria"], r["esito"]) for r in risultati] == [
        ("latte", "presente"), ("uova", "presente"), ("glutine", "presente"), ("soia", "tracce"),
    ]


def test_presente_vince_sulle_tracce():
    [risultato] = esiti(FIOCCHI, ["glutine"])
    assert (risultato["esito"], risultato["campo"]) == ("presente", "allergens_tags")


def test_allergene_non_riconosciuto_non_verificabile():
    [risultato] = esiti(FROLLINI, ["lattosio"])
    assert risultato == {"allergene": "lattosio", "categoria": None, "esito": "non verificabile", "campo": None,
                         "motivo": "allergene non riconosciuto"}


def test_ingredienti_non_compilati_mai_assente():
    # Ingredienti vuoti e tag vuoti: nemmeno il glutine (nel nome "integrali") si deduce.
    risultati = esiti(INTEGRALI, ["glutine", "latte"])
    for r in risultati:
        assert (r["esito"], r["campo"], r["motivo"]) == ("non verificabile", "ingredients_text", "ingredienti non compilati")


def test_campo_dei_tag_assente_mai_assente():
    # Ingredienti compilati ma allergens_tags e traces_tags mancano del tutto: non si può escludere nulla.
    [risultato] = esiti(PATATINE, ["latte"])
    assert risultato["esito"] == "non verificabile"
    assert risultato["campo"] == "allergens_tags, traces_tags"


def test_campo_dei_tag_malformato_mai_assente():
    # allergens_tags è un testo invece di un elenco: dato incoerente.
    [risultato] = esiti(CRACKER, ["latte"])
    assert risultato["esito"] == "non verificabile"
    assert risultato["campo"] == "allergens_tags"


def test_tag_presente_vale_anche_se_l_altro_campo_manca():
    # Il tag tra gli allergeni basta per "presente"; senza traces_tags manca solo la possibilità di dire "assente".
    risultati = esiti(CREMA, ["latte", "sesamo"])
    assert [(r["esito"], r["campo"]) for r in risultati] == [
        ("presente", "allergens_tags"), ("non verificabile", "traces_tags"),
    ]


def test_verifica_prodotto_inesistente():
    controlla_errore(strumenti.verifica_allergeni(codice_a_barre=INESISTENTE, allergeni=["latte"]), "prodotto_inesistente")


@pytest.mark.parametrize("argomenti", [
    {"codice_a_barre": "", "allergeni": ["latte"]},
    {"codice_a_barre": FROLLINI, "allergeni": []},
    {"codice_a_barre": FROLLINI, "allergeni": ["latte", " "]},
])
def test_verifica_parametri_non_validi(argomenti):
    controlla_errore(strumenti.verifica_allergeni(**argomenti), "parametri_non_validi")


# --- confronta_prodotti ------------------------------------------------------------------------

def tabella(codici):
    risposta = strumenti.confronta_prodotti(codici_a_barre=codici)
    controlla_ok(risposta)
    return {riga["voce"]: riga for riga in risposta["dati"]["tabella"]}, risposta["dati"]


def test_confronto_con_migliore_calcolato_e_pari_merito():
    righe, dati = tabella([CACAO, SECCHI, AVENA])
    assert [p["codice_a_barre"] for p in dati["prodotti"]] == [CACAO, SECCHI, AVENA]
    assert list(righe) == ["nutriscore", *CAMPI_VALORI]
    assert righe["nutriscore"]["migliore"] == [AVENA]                 # b batte c
    assert righe["energia_kcal"]["valori"] == {CACAO: 470, SECCHI: 430, AVENA: 440}
    assert righe["energia_kcal"]["migliore"] == [SECCHI]
    assert righe["sale_g"]["migliore"] == [CACAO, SECCHI]             # 0.5 a pari merito, nell'ordine richiesto
    assert righe["proteine_g"]["migliore"] is None                    # nessun giudizio sulle proteine
    assert dati["non_verificabili"] == {}


def test_riga_con_valore_non_verificabile_senza_migliore():
    righe, dati = tabella([FROLLINI, FIOCCHI])
    assert righe["energia_kcal"]["valori"] == {FROLLINI: 480, FIOCCHI: None}
    assert righe["energia_kcal"]["migliore"] is None
    assert righe["grassi_g"]["migliore"] == [FIOCCHI]
    assert dati["non_verificabili"] == {FIOCCHI: ["energia_kcal", "energia_kj"]}


def test_nutriscore_non_verificabile_senza_migliore():
    righe, _ = tabella([FROLLINI, INTEGRALI])
    assert righe["nutriscore"]["valori"] == {FROLLINI: "d", INTEGRALI: None}
    assert righe["nutriscore"]["migliore"] is None


def test_confronta_prodotto_inesistente_elenca_i_codici_mancanti():
    risposta = strumenti.confronta_prodotti(codici_a_barre=[FROLLINI, INESISTENTE, "123"])
    controlla_errore(risposta, "prodotto_inesistente")
    assert risposta["errore"]["dettagli"]["codici_mancanti"] == [INESISTENTE, "123"]


@pytest.mark.parametrize("codici", [[FROLLINI], [FROLLINI, FROLLINI], [FROLLINI, CACAO, SECCHI, AVENA, MIELE, SOIA], [FROLLINI, ""]])
def test_confronta_parametri_non_validi(codici):
    controlla_errore(strumenti.confronta_prodotti(codici_a_barre=codici), "parametri_non_validi")
