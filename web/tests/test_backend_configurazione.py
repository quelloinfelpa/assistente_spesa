"""Configurazione del back-end: variabili obbligatorie, valori predefiniti e valori rifiutati."""

import logging

import pytest

from backend.configurazione import (
    ErroreConfigurazioneBackend,
    ParametriDatabase,
    carica_configurazione,
    configura_log,
)

MINIME = {"POSTGRES_USER": "utente", "POSTGRES_PASSWORD": "segreta", "POSTGRES_DB": "chat"}


def test_obbligatorie_mancanti():
    with pytest.raises(ErroreConfigurazioneBackend) as errore:
        carica_configurazione({})
    assert "POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB" in str(errore.value)


def test_obbligatoria_di_soli_spazi():
    with pytest.raises(ErroreConfigurazioneBackend, match="POSTGRES_PASSWORD"):
        carica_configurazione({**MINIME, "POSTGRES_PASSWORD": "   "})


def test_predefiniti():
    config = carica_configurazione(MINIME)
    assert config.database == ParametriDatabase(
        utente="utente", password="segreta", database="chat", host="127.0.0.1", porta=5432
    )
    assert config.host == "127.0.0.1"
    assert config.porta == 8081
    assert config.agente_url == "http://127.0.0.1:8000"
    assert config.agente_timeout == 660  # messaggi.md, "Tempi": almeno 660 s
    assert config.log_level == "INFO"


def test_valori_impostati():
    config = carica_configurazione(
        {
            **MINIME,
            "POSTGRES_HOST": "db",
            "POSTGRES_PORTA": "5433",
            "BACKEND_HOST": "0.0.0.0",
            "BACKEND_PORTA": "9000",
            "AGENTE_URL": "http://agente:8000",
            "AGENTE_TIMEOUT": "45",
            "LOG_LEVEL": "debug",
        }
    )
    assert (config.database.host, config.database.porta) == ("db", 5433)
    assert (config.host, config.porta) == ("0.0.0.0", 9000)
    assert config.agente_url == "http://agente:8000"
    assert config.agente_timeout == 45
    assert config.log_level == "DEBUG"


@pytest.mark.parametrize("variabile", ["POSTGRES_PORTA", "BACKEND_PORTA"])
@pytest.mark.parametrize("valore", ["0", "70000", "x"])
def test_porte_non_valide(variabile, valore):
    with pytest.raises(ErroreConfigurazioneBackend, match=variabile):
        carica_configurazione({**MINIME, variabile: valore})


def test_agente_url_non_http():
    with pytest.raises(ErroreConfigurazioneBackend, match="AGENTE_URL"):
        carica_configurazione({**MINIME, "AGENTE_URL": "localhost:8000"})


def test_log_level_non_valido():
    with pytest.raises(ErroreConfigurazioneBackend, match="LOG_LEVEL"):
        carica_configurazione({**MINIME, "LOG_LEVEL": "TANTO"})


@pytest.mark.parametrize("valore", ["0", "3601", "-1", "x", "1.5"])
def test_timeout_non_valido(valore):
    with pytest.raises(ErroreConfigurazioneBackend, match="AGENTE_TIMEOUT"):
        carica_configurazione({**MINIME, "AGENTE_TIMEOUT": valore})


@pytest.mark.parametrize("valore", ["1", "3600"])
def test_timeout_ai_limiti(valore):
    assert carica_configurazione({**MINIME, "AGENTE_TIMEOUT": valore}).agente_timeout == int(valore)


def test_password_non_compare_nella_rappresentazione():
    assert "segreta" not in repr(carica_configurazione(MINIME))


def test_configura_log():
    configura_log("DEBUG")
    assert logging.getLogger("backend").level == logging.DEBUG
    configura_log("INFO")
    assert logging.getLogger("backend").level == logging.INFO
