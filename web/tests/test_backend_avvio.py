"""Avvio del back-end: python -m backend. uvicorn è sostituito: nessuna porta aperta."""

import pytest

from backend import __main__ as avvio
from backend.archivio import ArchivioPostgres, ErroreDatabase

VARIABILI = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_HOST", "POSTGRES_PORTA", "BACKEND_HOST",
             "BACKEND_PORTA", "AGENTE_URL", "AGENTE_TIMEOUT", "LOG_LEVEL")
ENV = "POSTGRES_USER=utente\nPOSTGRES_PASSWORD=segretissima\nPOSTGRES_DB=chat\n"


@pytest.fixture
def prova(tmp_path, monkeypatch):
    """Avvia main() con il .env dato e restituisce codice di uscita e passi compiuti, in ordine."""

    def esegui(env, prepara=None):
        passi = []
        (tmp_path / ".env").write_text(env, encoding="utf-8")
        monkeypatch.chdir(tmp_path)
        for nome in VARIABILI:
            monkeypatch.delenv(nome, raising=False)
        monkeypatch.setattr(avvio.uvicorn, "run", lambda app, host, port: passi.append(("avvia", app, host, port)))
        monkeypatch.setattr(ArchivioPostgres, "prepara", prepara or (
            lambda archivio: passi.append(("prepara", archivio.parametri.host, archivio.scadenza_turno))))
        monkeypatch.setattr(ArchivioPostgres, "recupera_interrotte", lambda archivio: passi.append(("recupera",)) or 2)
        vero = avvio.AgenteRemoto
        monkeypatch.setattr(avvio, "AgenteRemoto",
                            lambda url, timeout: passi.append(("agente", url, timeout)) or vero(url, timeout))
        return avvio.main(), passi

    return esegui


def test_configurazione_non_valida(prova, capsys):
    codice, passi = prova("POSTGRES_USER=utente\n")
    assert (codice, passi) == (2, [])
    assert "POSTGRES_PASSWORD" in capsys.readouterr().err


def test_database_non_disponibile(prova, capsys):
    def giu(archivio):
        raise ErroreDatabase("connessione rifiutata")

    codice, passi = prova(ENV, prepara=giu)
    assert (codice, passi) == (3, [])
    errore = capsys.readouterr().err
    assert "Database non disponibile" in errore
    assert "segretissima" not in errore


def test_database_che_cade_durante_il_recupero(prova, monkeypatch):
    def cade(archivio):
        # Si spegne subito dopo prepara: anche recupera_interrotte deve dare l'uscita 3.
        def giu(_):
            raise ErroreDatabase("connessione persa")

        monkeypatch.setattr(ArchivioPostgres, "recupera_interrotte", giu)

    assert prova(ENV, prepara=cade) == (3, [])


def test_avvio_riuscito(prova):
    codice, passi = prova(ENV + "POSTGRES_HOST=db\nBACKEND_HOST=0.0.0.0\nBACKEND_PORTA=8101\n"
                                "AGENTE_URL=http://agente:8000\nAGENTE_TIMEOUT=30\n")
    assert codice == 0
    prepara, recupera, agente, (nome, app, host, porta) = passi
    assert prepara == ("prepara", "db", 90)  # AGENTE_TIMEOUT + 60
    assert recupera == ("recupera",)
    assert agente == ("agente", "http://agente:8000", 30)
    assert (nome, host, porta) == ("avvia", "0.0.0.0", 8101)
    assert "/chat/{chat_id}/messaggi" in app.openapi()["paths"]
