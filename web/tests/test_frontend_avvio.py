"""Avvio del front-end: python -m frontend. uvicorn è sostituito: nessuna porta aperta."""

import logging

import httpx
import pytest

from frontend import __main__ as avvio

VARIABILI = ("BACKEND_URL", "FRONTEND_HOST", "FRONTEND_PORTA", "AGENTE_TIMEOUT", "LOG_LEVEL")


@pytest.fixture
def prova(tmp_path, monkeypatch):
    """Avvia main() con il .env dato; restituisce codice di uscita, avvii e client creati."""

    def esegui(env):
        (tmp_path / ".env").write_text(env, encoding="utf-8")
        monkeypatch.chdir(tmp_path)
        for nome in VARIABILI:
            monkeypatch.delenv(nome, raising=False)
        avvii, client = [], []
        monkeypatch.setattr(avvio.uvicorn, "run", lambda app, host, port: avvii.append((app, host, port)))
        vero = avvio.crea_app
        monkeypatch.setattr(avvio, "crea_app", lambda c: client.append(c) or vero(c))
        return avvio.main(), avvii, client

    yield esegui
    logging.getLogger("frontend").setLevel(logging.NOTSET)


def test_configurazione_non_valida(prova, capsys):
    codice, avvii, _ = prova("FRONTEND_PORTA=abc\n")
    assert (codice, avvii) == (2, [])
    errore = capsys.readouterr().err
    assert "Configurazione non valida:" in errore
    assert "FRONTEND_PORTA" in errore


def test_avvio_riuscito_anche_senza_back_end(prova):
    codice, avvii, _ = prova("FRONTEND_HOST=0.0.0.0\nFRONTEND_PORTA=8102\nBACKEND_URL=http://127.0.0.1:1\n")
    ((app, host, porta),) = avvii
    assert (codice, host, porta) == (0, "0.0.0.0", 8102)
    assert app.title == "Front-end dell'assistente"


def test_attesa_del_proxy(prova):
    # L'errore "fuori tempo" del back-end deve arrivare prima che il proxy si stanchi.
    _, _, (client,) = prova("AGENTE_TIMEOUT=200\nBACKEND_URL=http://backend:8001\n")
    assert str(client.base_url) == "http://backend:8001"
    assert client.timeout == httpx.Timeout(230, connect=5)
    # Un proxy configurato sul PC non deve intercettare la rete interna.
    assert client.trust_env is False


def test_livello_dei_log(prova):
    prova("LOG_LEVEL=ERROR\n")
    assert logging.getLogger("frontend").level == logging.ERROR
