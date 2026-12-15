"""Struttura comune di docs/contratti/ricerca.md: niente campo `avviso` (a differenza di prodotti.md)."""

from mcp_linee_guida.risposte import errore, ok


def test_ok():
    assert ok({"passaggi": []}) == {"esito": "ok", "dati": {"passaggi": []}}


def test_errore_senza_dettagli():
    assert errore("errore_interno", "x") == {
        "esito": "errore",
        "errore": {"codice": "errore_interno", "messaggio": "x"},
    }


def test_errore_con_dettagli():
    r = errore("direttiva_inesistente", "x", {"direttive_valide": ["sale"]})
    assert r["errore"]["dettagli"] == {"direttive_valide": ["sale"]}
