"""Logica di cerca_linee_guida indipendente dal motore: validazione, soglia, margine, errori del contratto."""

import logging

import pytest

from mcp_linee_guida.direttive import DIRETTIVE, DOCUMENTO_LINEE_GUIDA
from mcp_linee_guida.ricerca import CAMPI_PASSAGGIO, Candidato, Soglie, cerca_linee_guida

SOGLIE = Soglie(assoluta=0.5, margine=0.1)


def passaggio(n: int, **extra) -> dict:
    """Passaggio con i campi del contratto (senza punteggio), più eventuali campi interni."""
    return {
        "id": f"lg-p{n:04d}-01",
        "testo": f"Testo {n}",
        "documento": DOCUMENTO_LINEE_GUIDA,
        "direttiva": "zuccheri",
        "titolo_direttiva": DIRETTIVE["zuccheri"].titolo,
        "sezione": "Come comportarsi",
        "pagina": n,
        "url": None,
        **extra,
    }


class MotoreFinto:
    def __init__(self, punteggi=(), pronto=True, guasto=False):
        self.candidati = [Candidato(p, passaggio(i + 1)) for i, p in enumerate(punteggi)]
        self._pronto = pronto
        self.guasto = guasto
        self.chiamate = []

    def pronto(self):
        return self._pronto

    def cerca(self, query, direttiva, limite):
        self.chiamate.append({"query": query, "direttiva": direttiva, "limite": limite})
        if self.guasto:
            raise RuntimeError("Qdrant irraggiungibile")
        return list(self.candidati)


def codice(risposta):
    assert risposta["esito"] == "errore"
    return risposta["errore"]["codice"]


# --- validazione dei parametri ---


@pytest.mark.parametrize("query", ["", "   ", "a" * 501])
def test_query_non_valida(query):
    motore = MotoreFinto([0.9])
    assert codice(cerca_linee_guida(motore, SOGLIE, query)) == "parametri_non_validi"
    assert motore.chiamate == []


def test_query_di_500_caratteri_accettata():
    assert cerca_linee_guida(MotoreFinto([0.9]), SOGLIE, "a" * 500)["esito"] == "ok"


@pytest.mark.parametrize("k", [0, 11, -1])
def test_k_fuori_intervallo(k):
    assert codice(cerca_linee_guida(MotoreFinto([0.9]), SOGLIE, "zuccheri", k=k)) == "parametri_non_validi"


def test_k_assente_vale_5():
    motore = MotoreFinto([0.9])
    cerca_linee_guida(motore, SOGLIE, "zuccheri")
    assert motore.chiamate[0]["limite"] == 5


def test_k_e_direttiva_passati_al_motore():
    motore = MotoreFinto([0.9])
    cerca_linee_guida(motore, SOGLIE, "zuccheri", direttiva="sale", k=3)
    assert motore.chiamate == [{"query": "zuccheri", "direttiva": "sale", "limite": 3}]


def test_direttiva_inesistente():
    risposta = cerca_linee_guida(MotoreFinto([0.9]), SOGLIE, "torte", direttiva="dolci")
    assert codice(risposta) == "direttiva_inesistente"
    assert risposta["errore"]["dettagli"] == {"direttive_valide": list(DIRETTIVE)}


# --- stato del motore ---


def test_indice_non_pronto():
    assert codice(cerca_linee_guida(MotoreFinto([0.9], pronto=False), SOGLIE, "zuccheri")) == "indice_non_pronto"


def test_parametri_validati_prima_dell_indice():
    # Un errore dei parametri si segnala subito: riprovare più tardi non lo risolverebbe.
    assert codice(cerca_linee_guida(MotoreFinto(pronto=False), SOGLIE, "")) == "parametri_non_validi"


def test_eccezione_del_motore_diventa_errore_interno(caplog):
    with caplog.at_level(logging.ERROR):
        risposta = cerca_linee_guida(MotoreFinto([0.9], guasto=True), SOGLIE, "zuccheri")
    assert codice(risposta) == "errore_interno"
    assert "Qdrant irraggiungibile" in caplog.text


# --- soglia e margine ---


def punteggi(risposta):
    return [p["punteggio"] for p in risposta["dati"]["passaggi"]]


def test_soglia_assoluta_e_ordine_decrescente():
    risposta = cerca_linee_guida(MotoreFinto([0.75, 0.40, 0.80]), SOGLIE, "zuccheri")
    assert punteggi(risposta) == [0.8, 0.75]


def test_margine_relativo():
    risposta = cerca_linee_guida(MotoreFinto([0.80, 0.65]), SOGLIE, "zuccheri")
    assert punteggi(risposta) == [0.8]


def test_margine_esatto_conserva_il_passaggio():
    # 0,80 - 0,70 in virgola mobile vale 0,10000000000000009: non deve scartare il secondo.
    risposta = cerca_linee_guida(MotoreFinto([0.80, 0.70]), SOGLIE, "zuccheri")
    assert punteggi(risposta) == [0.8, 0.7]


def test_tutti_sotto_soglia():
    risposta = cerca_linee_guida(MotoreFinto([0.2, 0.31]), SOGLIE, "tiramisù", direttiva="zuccheri")
    assert codice(risposta) == "nessun_risultato"
    assert risposta["errore"]["dettagli"] == {"direttiva": "zuccheri", "miglior_punteggio": 0.31}


def test_nessun_candidato():
    risposta = cerca_linee_guida(MotoreFinto([]), SOGLIE, "tiramisù")
    assert codice(risposta) == "nessun_risultato"
    assert risposta["errore"]["dettagli"] == {"direttiva": None, "miglior_punteggio": None}


# --- forma del risultato ---


@pytest.mark.parametrize("direttiva", [None, "zuccheri"])
def test_dati_direttiva_uguale_al_filtro(direttiva):
    risposta = cerca_linee_guida(MotoreFinto([0.9]), SOGLIE, "zuccheri", direttiva=direttiva)
    assert risposta["dati"]["direttiva"] == direttiva


def test_passaggi_con_esattamente_i_campi_del_contratto():
    motore = MotoreFinto()
    motore.candidati = [Candidato(0.712345678, passaggio(1, percorso_sezione=["x"], ordine=3, tipo="testo"))]
    [p] = cerca_linee_guida(motore, SOGLIE, "zuccheri")["dati"]["passaggi"]
    assert set(p) == set(CAMPI_PASSAGGIO)
    assert set(CAMPI_PASSAGGIO) == {
        "id", "testo", "documento", "direttiva", "titolo_direttiva", "sezione", "pagina", "punteggio", "url",
    }
    assert p["punteggio"] == 0.7123


def test_al_massimo_k_passaggi():
    risposta = cerca_linee_guida(MotoreFinto([0.9, 0.89, 0.88, 0.87]), SOGLIE, "zuccheri", k=2)
    assert punteggi(risposta) == [0.9, 0.89]


# --- direttiva come numero (Issue #44) ---


@pytest.mark.parametrize("valore", ["7", " 7 ", "7."])
def test_numero_della_direttiva_come_sinonimo(valore):
    motore = MotoreFinto([0.9])
    risposta = cerca_linee_guida(motore, SOGLIE, "sale", direttiva=valore)
    assert motore.chiamate[0]["direttiva"] == "sale"
    assert risposta["dati"]["direttiva"] == "sale"


@pytest.mark.parametrize("valore", ["0", "14", "sette", "Sale"])
def test_numero_o_nome_non_validi_restano_direttiva_inesistente(valore):
    assert codice(cerca_linee_guida(MotoreFinto([0.9]), SOGLIE, "sale", direttiva=valore)) == "direttiva_inesistente"
