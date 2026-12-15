"""Server del front-end: pagina statica e proxy verso un back-end simulato (niente rete)."""

import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app import crea_app as crea_app_backend
from finti import ArchivioMemoria
from frontend import app as modulo
from frontend.app import crea_app

GIU = "Back-end non raggiungibile: controllare che sia avviato."
FUORI_TEMPO = "Il back-end non ha risposto in tempo."


class BackendFinto:
    """Registra le richieste ricevute e risponde con la funzione indicata."""

    def __init__(self, risposta=None):
        self.richieste: list[httpx.Request] = []
        self.risposta = risposta or (lambda r: httpx.Response(200, json={"ok": True}))

    def __call__(self, richiesta: httpx.Request) -> httpx.Response:
        richiesta.read()
        self.richieste.append(richiesta)
        return self.risposta(richiesta)


def cliente(risposta=None, **opzioni) -> tuple[TestClient, BackendFinto]:
    backend = BackendFinto(risposta)
    client_backend = httpx.Client(transport=httpx.MockTransport(backend), base_url="http://backend")
    return TestClient(crea_app(client_backend, **opzioni), raise_server_exceptions=False), backend


# ---------------- Pagina ----------------

@pytest.mark.parametrize("percorso", ["/", "/index.html"])
def test_pagina(percorso):
    r = cliente()[0].get(percorso)
    assert r.status_code == 200
    assert r.headers["content-type"] == "text/html; charset=utf-8"
    assert '<html lang="it">' in r.text


def test_intestazioni_di_sicurezza():
    r = cliente()[0].get("/")
    csp = dict(d.strip().split(" ", 1) for d in r.headers["content-security-policy"].split(";"))
    assert csp == {"default-src": "'self'", "object-src": "'none'", "base-uri": "'none'", "form-action": "'self'",
                   "frame-ancestors": "'none'"}
    assert r.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("percorso", ["/", "/api/chat", "/inesistente"])
def test_intestazioni_su_ogni_risposta(percorso):
    r = cliente()[0].get(percorso)
    assert "default-src 'self'" in r.headers["content-security-policy"]
    # Dopo un aggiornamento il browser non deve mescolare file vecchi e nuovi.
    assert r.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("nome, tipo", [("a.js", "text/javascript"), ("a.mjs", "text/javascript"),
                                        ("a.css", "text/css")])
def test_tipo_dei_file(tmp_path, monkeypatch, nome, tipo):
    (tmp_path / nome).write_text("/* è */", encoding="utf-8")
    monkeypatch.setattr(modulo, "CARTELLA_STATICA", tmp_path)
    r = cliente()[0].get("/" + nome)
    assert (r.status_code, r.headers["content-type"]) == (200, f"{tipo}; charset=utf-8")


@pytest.mark.parametrize("metodo, percorso, codice", [
    ("GET", "/inesistente", 404), ("GET", "/docs", 404), ("GET", "/openapi.json", 404), ("GET", "/api", 404),
    ("GET", "/%2e%2e/app.py", 404), ("GET", "/%00", 404), ("GET", "/" + "a" * 400, 404),
    ("POST", "/", 405), ("OPTIONS", "/api/chat", 405),
])
def test_errori_della_pagina_nella_forma_comune(metodo, percorso, codice):
    c, backend = cliente()
    r = c.request(metodo, percorso)
    assert (r.status_code, r.json()) == (codice, {"errore": "Operazione non disponibile."})
    assert backend.richieste == []


# ---------------- Proxy ----------------

@pytest.mark.parametrize("metodo, percorso, corpo", [
    ("GET", "/chat", None),
    ("POST", "/chat", None),
    ("GET", "/chat/3", None),
    ("PATCH", "/chat/1", {"titolo": "Biscotti"}),
    ("DELETE", "/chat/3", None),
    ("POST", "/chat/3/messaggi", {"messaggio": "ciao"}),
    ("GET", "/salute", None),
])
def test_inoltro(metodo, percorso, corpo):
    c, backend = cliente(lambda r: httpx.Response(201, json={"id": 3}))
    r = c.request(metodo, "/api" + percorso, json=corpo)
    assert (r.status_code, r.json()) == (201, {"id": 3})
    (ricevuta,) = backend.richieste
    assert (ricevuta.method, str(ricevuta.url)) == (metodo, "http://backend" + percorso)
    if corpo is not None:
        assert ricevuta.headers["content-type"] == "application/json"
        assert httpx.Response(200, content=ricevuta.content).json() == corpo


def test_parametri_fuori_contratto_non_inoltrati():
    c, backend = cliente()
    c.get("/api/chat?x=1")
    assert str(backend.richieste[0].url) == "http://backend/chat"


def test_cookie_e_altre_intestazioni_non_inoltrate():
    c, backend = cliente()
    c.get("/api/chat", headers={"cookie": "a=1", "authorization": "x", "x-forwarded-for": "y"})
    assert not {"cookie", "authorization", "x-forwarded-for"} & set(backend.richieste[0].headers)


def test_elimina_204_senza_corpo():
    r = cliente(lambda r: httpx.Response(204))[0].delete("/api/chat/3")
    assert (r.status_code, r.content) == (204, b"")


@pytest.mark.parametrize("codice", [400, 404, 409, 422, 500, 502, 503, 504])
def test_errori_del_backend_passano(codice):
    c, _ = cliente(lambda r: httpx.Response(codice, json={"errore": "Testo del back-end."}))
    r = c.get("/api/chat/9")
    assert (r.status_code, r.json()) == (codice, {"errore": "Testo del back-end."})


def test_utf8_nei_due_versi():
    domanda = '{"messaggio": "Perché è così? 😀"}'.encode()
    risposta = '{"risposta": "Perché sì 😀"}'.encode()
    tipo = "application/json; charset=utf-8"
    c, backend = cliente(lambda r: httpx.Response(200, content=risposta, headers={"content-type": tipo}))
    r = c.post("/api/chat/1/messaggi", content=domanda, headers={"content-type": tipo})
    assert backend.richieste[0].content == domanda
    assert backend.richieste[0].headers["content-type"] == tipo
    assert (r.content, r.headers["content-type"]) == (risposta, tipo)


@pytest.mark.parametrize("metodo, percorso", [
    ("GET", "/api/docs"), ("GET", "/api/openapi.json"), ("GET", "/api/chat/1/messaggi/2"), ("PUT", "/api/chat"),
    ("GET", "/api/chat/7/messaggi"), ("GET", "/api/"), ("PATCH", "/api/chat"),
    ("GET", "/api/chat/%2E%2E"), ("POST", "/api/chat/%2e%2e/messaggi"), ("GET", "/api/chat/%3Fx"),
    ("GET", "/api/chat/%2E"), ("GET", "/api/chat/7%0A"), ("GET", "/api/chat/%00"), ("DELETE", "/api/chat/1%252F2"),
    ("GET", "/api/chat//api/chat"), ("GET", "/api//chat"),
])
def test_fuori_contratto(metodo, percorso):
    c, backend = cliente()
    r = c.request(metodo, percorso)
    assert (r.status_code, r.json()) == (404, {"errore": "Operazione non disponibile."})
    assert backend.richieste == []


def test_il_contratto_si_puo_indicare():
    c, backend = cliente(contratto={"paths": {"/altro": {"get": {}}}})
    assert c.get("/api/altro").status_code == 200
    assert c.get("/api/chat").status_code == 404
    assert len(backend.richieste) == 1


def solleva(errore):
    def risposta(richiesta):
        raise errore

    return risposta


@pytest.mark.parametrize("errore, codice, testo", [
    (httpx.ConnectError("rifiutata"), 503, GIU),
    (httpx.ConnectTimeout("nessuna risposta"), 503, GIU),
    (httpx.ReadError("caduta"), 503, GIU),
    (httpx.RemoteProtocolError("chiusa"), 503, GIU),
    (httpx.ReadTimeout("lento"), 504, FUORI_TEMPO),
    (httpx.PoolTimeout("troppe richieste"), 504, FUORI_TEMPO),
    (httpx.DecodingError("gzip rotto"), 502, "Risposta del back-end non leggibile."),
])
def test_backend_che_non_risponde(caplog, errore, codice, testo):
    with caplog.at_level(logging.INFO, logger="frontend"):
        r = cliente(solleva(errore))[0].post("/api/chat/1/messaggi", json={"messaggio": "segretissima"})
    assert (r.status_code, r.json()) == (codice, {"errore": testo})
    assert "metodo=POST percorso=/chat/1/messaggi" in caplog.text
    assert "segretissima" not in caplog.text


def test_errore_imprevisto_senza_dettagli():
    r = cliente(solleva(RuntimeError("dettaglio interno")))[0].get("/api/chat")
    assert (r.status_code, r.json()) == (500, {"errore": "Errore interno del front-end."})


def test_log_senza_testo_delle_domande(caplog):
    with caplog.at_level(logging.INFO, logger="frontend"):
        cliente()[0].post("/api/chat/3/messaggi", json={"messaggio": "domanda segreta"})
    assert "inoltro metodo=POST percorso=/chat/3/messaggi codice=200" in caplog.text
    assert "domanda segreta" not in caplog.text


def test_un_percorso_inventato_non_crea_righe_di_log(caplog):
    with caplog.at_level(logging.INFO, logger="frontend"):
        cliente()[0].get("/api/x%0DERROR%20finto")
    (riga,) = [r.getMessage() for r in caplog.records if r.name == "frontend"]
    assert "\r" not in riga


def test_con_il_back_end_vero_e_archivio_in_memoria():
    """Proxy e back-end veri insieme: mancano solo la rete e l'agente."""
    vero = TestClient(crea_app_backend(ArchivioMemoria(180), object()), base_url="http://backend")
    c = TestClient(crea_app(vero))
    numero = c.post("/api/chat").json()["id"]
    assert c.patch(f"/api/chat/{numero}", json={"titolo": "Però 😀"}).json()["titolo"] == "Però 😀"
    assert c.get("/api/chat").json()[0]["titolo"] == "Però 😀"
    assert c.patch(f"/api/chat/{numero}", json={"titolo": " "}).status_code == 422
    assert c.delete(f"/api/chat/{numero}").status_code == 204
    r = c.get(f"/api/chat/{numero}")
    assert (r.status_code, list(r.json())) == (404, ["errore"])
