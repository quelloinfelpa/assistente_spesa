"""Formato dei risultati secondo docs/contratti/prodotti.md (decisione 0009).

I test chiamano direttamente le funzioni degli strumenti, senza passare da MCP.
Nello scheletro il catalogo è fisso: due prodotti presi dagli esempi del contratto.
"""

import pytest

from mcp_prodotti import strumenti
from mcp_prodotti.risposte import AVVISO

FROLLINI = "8076809513388"
INTEGRALI = "8000300123456"
INESISTENTE = "0000000000000"

CAMPI_VALORI = ["energia_kcal", "energia_kj", "grassi_g", "zuccheri_g", "sale_g", "proteine_g"]
CAMPI_PRODOTTO = {
    "codice_a_barre", "nome", "marca", "categoria", "nutriscore", "valori_100g", "non_verificabili",
}
ESITI_ALLERGENI = {"presente", "tracce", "assente", "non verificabile"}


def controlla_ok(risposta):
    assert set(risposta) == {"esito", "dati"}
    assert risposta["esito"] == "ok"
    assert risposta["dati"]["avviso"] == AVVISO


def controlla_errore(risposta, codice):
    assert set(risposta) == {"esito", "errore"}
    assert risposta["esito"] == "errore"
    assert risposta["errore"]["codice"] == codice
    assert isinstance(risposta["errore"]["messaggio"], str)
    assert risposta["errore"]["messaggio"].strip()


def controlla_prodotto(prodotto):
    assert set(prodotto) == CAMPI_PRODOTTO
    assert isinstance(prodotto["codice_a_barre"], str)
    assert prodotto["nutriscore"] in {"a", "b", "c", "d", "e", None}
    assert list(prodotto["valori_100g"]) == CAMPI_VALORI
    # Ogni campo null compare in non_verificabili, e solo quelli.
    nulli = {k for k, v in prodotto["valori_100g"].items() if v is None}
    if prodotto["nutriscore"] is None:
        nulli.add("nutriscore")
    assert set(prodotto["non_verificabili"]) == nulli


# --- cerca_prodotto ---------------------------------------------------------


def test_cerca_per_nome_restituisce_prodotti_conformi():
    risposta = strumenti.cerca_prodotto(nome="biscotti")
    controlla_ok(risposta)
    prodotti = risposta["dati"]["prodotti"]
    assert 1 <= len(prodotti) <= 5
    for prodotto in prodotti:
        controlla_prodotto(prodotto)


def test_cerca_per_nome_ignora_maiuscole_e_cerca_nella_marca():
    assert strumenti.cerca_prodotto(nome="FROLLINI")["dati"]["prodotti"][0]["codice_a_barre"] == FROLLINI
    risposta = strumenti.cerca_prodotto(nome="marca b")
    assert [p["codice_a_barre"] for p in risposta["dati"]["prodotti"]] == [INTEGRALI]


def test_cerca_per_codice_a_barre():
    risposta = strumenti.cerca_prodotto(codice_a_barre=FROLLINI)
    controlla_ok(risposta)
    assert [p["codice_a_barre"] for p in risposta["dati"]["prodotti"]] == [FROLLINI]


def test_cerca_valore_mancante_e_null_e_non_verificabile():
    prodotto = strumenti.cerca_prodotto(codice_a_barre=FROLLINI)["dati"]["prodotti"][0]
    assert prodotto["valori_100g"]["zuccheri_g"] is None
    assert prodotto["non_verificabili"] == ["zuccheri_g"]


def test_cerca_con_categoria_esistente():
    controlla_ok(strumenti.cerca_prodotto(nome="biscotti", categoria="biscotti"))


def test_cerca_nessun_prodotto():
    controlla_errore(strumenti.cerca_prodotto(nome="prodotto che non esiste"), "nessun_prodotto")
    controlla_errore(strumenti.cerca_prodotto(codice_a_barre=INESISTENTE), "nessun_prodotto")


@pytest.mark.parametrize(
    "argomenti",
    [
        {},
        {"nome": "   "},
        {"nome": "biscotti", "codice_a_barre": FROLLINI},
        {"nome": "biscotti", "categoria": "categoria inesistente"},
    ],
    ids=["nessun_parametro", "nome_vuoto", "entrambi", "categoria_inesistente"],
)
def test_cerca_parametri_non_validi(argomenti):
    controlla_errore(strumenti.cerca_prodotto(**argomenti), "parametri_non_validi")


# --- verifica_allergeni -----------------------------------------------------


def test_verifica_un_risultato_per_allergene_nello_stesso_ordine():
    richiesti = ["latte", "nocciole", "lattosio"]
    risposta = strumenti.verifica_allergeni(codice_a_barre=FROLLINI, allergeni=richiesti)
    controlla_ok(risposta)
    dati = risposta["dati"]
    assert dati["prodotto"] == {"codice_a_barre": FROLLINI, "nome": "Biscotti frollini", "marca": "Marca A"}
    assert [r["allergene"] for r in dati["risultati"]] == richiesti
    for risultato in dati["risultati"]:
        assert set(risultato) == {"allergene", "categoria", "esito", "campo", "motivo"}
        assert risultato["esito"] in ESITI_ALLERGENI
        assert risultato["motivo"].strip()


def test_verifica_scheletro_non_dichiara_mai_assente():
    # Finché la regola vera non è implementata, ogni esito è "non verificabile".
    risposta = strumenti.verifica_allergeni(codice_a_barre=FROLLINI, allergeni=["latte", "glutine"])
    assert {r["esito"] for r in risposta["dati"]["risultati"]} == {"non verificabile"}


def test_verifica_prodotto_inesistente():
    risposta = strumenti.verifica_allergeni(codice_a_barre=INESISTENTE, allergeni=["latte"])
    controlla_errore(risposta, "prodotto_inesistente")


@pytest.mark.parametrize(
    "argomenti",
    [
        {"codice_a_barre": "", "allergeni": ["latte"]},
        {"codice_a_barre": FROLLINI, "allergeni": []},
        {"codice_a_barre": FROLLINI, "allergeni": ["  "]},
    ],
    ids=["codice_vuoto", "elenco_vuoto", "solo_allergeni_vuoti"],
)
def test_verifica_parametri_non_validi(argomenti):
    controlla_errore(strumenti.verifica_allergeni(**argomenti), "parametri_non_validi")


# --- confronta_prodotti -----------------------------------------------------


def test_confronta_tabella_conforme():
    risposta = strumenti.confronta_prodotti(codici_a_barre=[FROLLINI, INTEGRALI])
    controlla_ok(risposta)
    dati = risposta["dati"]
    assert [p["codice_a_barre"] for p in dati["prodotti"]] == [FROLLINI, INTEGRALI]
    assert [riga["voce"] for riga in dati["tabella"]] == ["nutriscore", *CAMPI_VALORI]
    for riga in dati["tabella"]:
        assert set(riga) == {"voce", "valori", "migliore"}
        assert set(riga["valori"]) == {FROLLINI, INTEGRALI}
        if None in riga["valori"].values() or riga["voce"] == "proteine_g":
            assert riga["migliore"] is None
        else:
            assert riga["migliore"] and set(riga["migliore"]) <= {FROLLINI, INTEGRALI}
    assert dati["non_verificabili"] == {FROLLINI: ["zuccheri_g"]}


def test_confronta_rispetta_ordine_richiesto():
    risposta = strumenti.confronta_prodotti(codici_a_barre=[INTEGRALI, FROLLINI])
    assert [p["codice_a_barre"] for p in risposta["dati"]["prodotti"]] == [INTEGRALI, FROLLINI]


def test_confronta_prodotto_inesistente_elenca_i_codici_mancanti():
    risposta = strumenti.confronta_prodotti(codici_a_barre=[FROLLINI, INESISTENTE])
    controlla_errore(risposta, "prodotto_inesistente")
    assert risposta["errore"]["dettagli"] == {"codici_mancanti": [INESISTENTE]}


@pytest.mark.parametrize(
    "codici",
    [
        [FROLLINI],
        [FROLLINI, FROLLINI],
        ["1", "2", "3", "4", "5", "6"],
    ],
    ids=["uno_solo", "duplicati", "piu_di_cinque"],
)
def test_confronta_parametri_non_validi(codici):
    controlla_errore(strumenti.confronta_prodotti(codici_a_barre=codici), "parametri_non_validi")
