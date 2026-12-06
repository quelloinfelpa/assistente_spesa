"""Configurazione del front-end: indirizzo del back-end, dove ascoltare, attesa."""

import pytest

from frontend.configurazione import ErroreConfigurazioneFrontend, carica_configurazione, leggi_ambiente


def test_predefiniti():
    c = carica_configurazione({})
    assert (c.backend_url, c.host, c.porta, c.agente_timeout, c.log_level) == (
        "http://127.0.0.1:8081", "127.0.0.1", 8080, 660, "INFO")


def test_valori_dall_ambiente():
    c = carica_configurazione({"BACKEND_URL": " http://backend:8001/ ", "FRONTEND_HOST": "0.0.0.0",
                               "FRONTEND_PORTA": "8102", "AGENTE_TIMEOUT": "300", "LOG_LEVEL": "debug"})
    assert c.backend_url == "http://backend:8001"
    assert (c.host, c.porta, c.agente_timeout, c.log_level) == ("0.0.0.0", 8102, 300, "DEBUG")


def test_backend_url_non_valido():
    with pytest.raises(ErroreConfigurazioneFrontend, match="BACKEND_URL"):
        carica_configurazione({"BACKEND_URL": "ftp://x"})


@pytest.mark.parametrize("nome, valore", [
    ("FRONTEND_PORTA", "0"), ("FRONTEND_PORTA", "65536"), ("FRONTEND_PORTA", "abc"),
    ("AGENTE_TIMEOUT", "0"), ("AGENTE_TIMEOUT", "3601"), ("AGENTE_TIMEOUT", "due minuti"),
])
def test_numeri_non_validi(nome, valore):
    with pytest.raises(ErroreConfigurazioneFrontend, match=nome):
        carica_configurazione({nome: valore})


def test_log_level_non_valido():
    with pytest.raises(ErroreConfigurazioneFrontend, match="LOG_LEVEL"):
        carica_configurazione({"LOG_LEVEL": "molto"})


def test_env_sovrascritto_dall_ambiente(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("FRONTEND_PORTA=9000\nBACKEND_URL=http://da-file:1\n", encoding="utf-8")
    monkeypatch.setenv("FRONTEND_PORTA", "9001")
    monkeypatch.delenv("BACKEND_URL", raising=False)
    ambiente = leggi_ambiente(tmp_path)
    assert (ambiente["FRONTEND_PORTA"], ambiente["BACKEND_URL"]) == ("9001", "http://da-file:1")
