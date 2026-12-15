"""Il documento OpenAPI del back-end è il contratto del front-end (solo i test importano backend)."""

import json

import httpx
import pytest

from backend.app import crea_app as crea_app_backend
from finti import ArchivioMemoria
from frontend import contratto
from frontend.contratto import ErroreContratto, ammessa, carica_contratto, operazioni, scarica_contratto

OPERAZIONI = [("GET", "/chat"), ("POST", "/chat"), ("GET", "/chat/7"), ("PATCH", "/chat/7"), ("DELETE", "/chat/7"),
              ("POST", "/chat/7/messaggi"), ("GET", "/chat/7/avanzamento"), ("GET", "/salute")]


def test_contratto_uguale_al_backend():
    attuale = crea_app_backend(ArchivioMemoria(180), object()).openapi()
    assert carica_contratto() == attuale, "contratto non aggiornato: rigenerare con python -m frontend.contratto"


def test_il_contratto_e_scritto_come_lo_scrive_il_programma():
    # Rigenerarlo senza cambiamenti non deve produrre differenze in Git.
    testo = json.dumps(carica_contratto(), ensure_ascii=False, indent=2) + "\n"
    assert contratto.FILE_CONTRATTO.read_text(encoding="utf-8") == testo


def test_operazioni_del_contratto():
    ammesse = operazioni(carica_contratto())
    assert len(ammesse) == len(OPERAZIONI)
    for metodo, percorso in OPERAZIONI:
        assert ammessa(ammesse, metodo, percorso), (metodo, percorso)
        assert ammessa(ammesse, metodo.lower(), percorso), (metodo, percorso)


@pytest.mark.parametrize("metodo, percorso", [
    ("GET", "/chat/7/messaggi"), ("PUT", "/chat"), ("PATCH", "/chat"), ("DELETE", "/chat"), ("GET", "/docs"),
    ("GET", "/openapi.json"), ("GET", "/chat/1/messaggi/2"), ("GET", "/chat/"), ("GET", "/"), ("GET", ""),
    ("GET", "/altro/chat"),
])
def test_operazioni_fuori_contratto(metodo, percorso):
    assert not ammessa(operazioni(carica_contratto()), metodo, percorso)


# Percorsi già decodificati che, riscritti nella richiesta, arriverebbero al back-end diversi.
@pytest.mark.parametrize("metodo, percorso", [
    ("GET", "/chat/.."), ("GET", "/chat/."), ("POST", "/chat/../messaggi"), ("GET", "/chat/?x"), ("GET", "/chat/#x"),
    ("GET", "/chat/7\n"), ("GET", "/chat\n"), ("GET", "/chat/7\x00"), ("GET", "/chat/7\x7f"), ("GET", "/chat/7 "),
    ("DELETE", "/chat/7%2Fmessaggi"), ("GET", "/chat/%2E%2E"), ("GET", "/chat/7\\..\\docs"),
])
def test_percorsi_pericolosi(metodo, percorso):
    assert not ammessa(operazioni(carica_contratto()), metodo, percorso)


def test_solo_i_metodi_http_contano_come_operazioni():
    ammesse = operazioni({"paths": {"/a.b": {"get": {}, "parameters": [], "summary": "x"}}})
    assert len(ammesse) == 1
    assert ammessa(ammesse, "GET", "/a.b")
    assert not ammessa(ammesse, "GET", "/aXb")


def client_con(gestore) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(gestore), base_url="http://backend")


def test_scarica_scrive_il_file(tmp_path):
    documento = {"openapi": "3.1.0", "info": {"title": "è"}, "paths": {}}
    richieste = []

    def gestore(richiesta):
        richieste.append(richiesta.url.path)
        return httpx.Response(200, json=documento)

    destinazione = tmp_path / "contratto.json"
    scarica_contratto(client_con(gestore), destinazione)
    assert richieste == ["/openapi.json"]
    assert destinazione.read_bytes().decode("utf-8") == json.dumps(documento, ensure_ascii=False, indent=2) + "\n"


def _giu(richiesta):
    raise httpx.ConnectError("rifiutata")


@pytest.mark.parametrize("gestore, motivo", [
    (_giu, "Back-end non raggiungibile"),
    (lambda r: httpx.Response(500, text="no"), "500"),
    (lambda r: httpx.Response(200, text="<html>"), "JSON"),
    (lambda r: httpx.Response(200, content=b"\xff\xfe{"), "JSON"),
    (lambda r: httpx.Response(200, json=[]), "OpenAPI"),
    (lambda r: httpx.Response(200, json={"errore": "x"}), "OpenAPI"),
])
def test_se_non_si_scarica_il_file_resta_com_era(tmp_path, gestore, motivo):
    destinazione = tmp_path / "contratto.json"
    destinazione.write_text("vecchio", encoding="utf-8")
    with pytest.raises(ErroreContratto, match=motivo):
        scarica_contratto(client_con(gestore), destinazione)
    assert destinazione.read_text(encoding="utf-8") == "vecchio"


@pytest.fixture
def cartella(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("BACKEND_URL", raising=False)
    monkeypatch.setattr(contratto, "FILE_CONTRATTO", tmp_path / "contratto.json")
    return tmp_path


def test_main_backend_giu(cartella, capsys):
    (cartella / ".env").write_text("BACKEND_URL=http://127.0.0.1:1\n", encoding="utf-8")
    assert contratto.main() == 1
    assert "Back-end non raggiungibile" in capsys.readouterr().err
    assert not (cartella / "contratto.json").exists()


def test_main_configurazione_non_valida(cartella, monkeypatch, capsys):
    monkeypatch.setenv("BACKEND_URL", "ftp://x")
    assert contratto.main() == 2
    assert "Configurazione non valida:" in capsys.readouterr().err


def test_main_riuscito(cartella, monkeypatch, capsys):
    vero = httpx.Client
    trasporto = httpx.MockTransport(lambda r: httpx.Response(200, json={"paths": {}}))
    monkeypatch.setattr(contratto.httpx, "Client", lambda **k: vero(transport=trasporto, **k))
    assert contratto.main() == 0
    assert json.loads((cartella / "contratto.json").read_text(encoding="utf-8")) == {"paths": {}}
    assert "Contratto aggiornato" in capsys.readouterr().out


# ---------------- Campi letti dalla pagina ----------------

# logica.js e api.js, più quelli che servono alla pagina: se il back-end ne cambia il nome, qui si vede.
CAMPI_LETTI = {
    "DatiChat": {"id", "titolo"},
    "VoceChat": {"id", "titolo", "creata", "ultimo_messaggio"},
    "ChatCompleta": {"id", "titolo", "in_corso", "messaggi"},
    "Messaggio": {"ruolo", "testo", "fonti", "strumenti", "limite_raggiunto"},
    "Fonte": {"numero", "documento", "direttiva", "sezione", "pagina", "url", "estratto"},
    "StrumentoUsato": {"nome", "argomenti", "esito", "codice", "durata_ms", "risultato"},
    "Scambio": {"domanda", "risposta"},
    "RispostaErrore": {"errore"},
}


@pytest.mark.parametrize("schema", CAMPI_LETTI)
def test_i_campi_letti_dalla_pagina_esistono_nel_contratto(schema):
    assert CAMPI_LETTI[schema] - set(carica_contratto()["components"]["schemas"][schema]["properties"]) == set()
