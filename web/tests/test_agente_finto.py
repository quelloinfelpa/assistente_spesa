"""L'agente finto: ogni scenario della specifica (§9), provato senza rete."""

import pytest
from fastapi.testclient import TestClient

from agente_finto.app import crea_app

SCENARI_200 = ["ciao", "sono allergico", "linee guida sui dolci", "vuoto", "non disponibile", "limite", "lento"]


@pytest.fixture
def client():
    return TestClient(crea_app(attesa_lenta=0))


def corpo(messaggio, cronologia=()):
    return {"messaggio": messaggio, "cronologia": list(cronologia)}


def test_risposta_semplice_dichiara_di_essere_finta(client):
    r = client.post("/messaggio", json=corpo("ciao"))
    assert r.status_code == 200
    assert r.json()["risposta"].startswith("**[AGENTE FINTO]**")
    assert r.json()["fonti"] == [] and r.json()["strumenti"] == []


def test_conta_i_turni_ricevuti(client):
    coppia = [{"ruolo": "utente", "testo": "ciao"}, {"ruolo": "assistente", "testo": "eccomi"}]
    assert "turni ricevuti: 0" in client.post("/messaggio", json=corpo("ciao")).json()["risposta"]
    assert "turni ricevuti: 1" in client.post("/messaggio", json=corpo("ancora", coppia)).json()["risposta"]


@pytest.mark.parametrize("testo", SCENARI_200)
def test_ogni_risposta_e_dichiarata_finta_e_completa(client, testo):
    r = client.post("/messaggio", json=corpo(testo))
    assert r.status_code == 200
    assert r.json()["risposta"].startswith("**[AGENTE FINTO]**")
    assert set(r.json()) == {"risposta", "fonti", "strumenti", "citazioni_scartate", "limite_raggiunto"}
    assert r.json()["citazioni_scartate"] == []
    for s in r.json()["strumenti"]:
        assert set(s) == {"nome", "argomenti", "esito", "codice", "durata_ms", "risultato"}
    for f in r.json()["fonti"]:
        assert set(f) == {"numero", "documento", "direttiva", "sezione", "pagina", "url", "estratto"}


@pytest.mark.parametrize("testo,strumenti,fonti", [
    ("sono allergico", 2, 0), ("linee guida sui dolci", 1, 1), ("vuoto", 1, 0), ("non disponibile", 1, 0)])
def test_scenari(client, testo, strumenti, fonti):
    dati = client.post("/messaggio", json=corpo(testo)).json()
    assert (len(dati["strumenti"]), len(dati["fonti"])) == (strumenti, fonti)


def test_scenario_senza_distinguere_le_maiuscole(client):
    assert len(client.post("/messaggio", json=corpo("ALLERGIA alle noci")).json()["strumenti"]) == 2


def test_allergie_con_tabella(client):
    assert "|---|" in client.post("/messaggio", json=corpo("allergie")).json()["risposta"]


@pytest.mark.parametrize("testo,esito,codice", [
    ("vuoto", "vuoto", "nessun_prodotto"),
    ("non disponibile", "errore", "strumento_non_disponibile")])
def test_esito_e_codice(client, testo, esito, codice):
    s = client.post("/messaggio", json=corpo(testo)).json()["strumenti"][0]
    assert (s["esito"], s["codice"]) == (esito, codice)


def test_limite(client):
    assert client.post("/messaggio", json=corpo("limite")).json()["limite_raggiunto"] is True


def test_errore_modello(client):
    r = client.post("/messaggio", json=corpo("errore modello"))
    assert r.status_code == 503 and r.json()["errore"]["codice"] == "modello_non_raggiungibile"
    assert r.json()["errore"]["messaggio"].strip()


def test_errore_modello_prima_degli_altri_scenari(client):
    assert client.post("/messaggio", json=corpo("allergia, errore modello")).status_code == 503


def test_rotto_non_rispetta_il_contratto(client):
    r = client.post("/messaggio", json=corpo("rotto"))
    assert r.status_code == 200 and "risposta" not in r.json()


def test_lento_aspetta(monkeypatch):
    attese = []
    monkeypatch.setattr("agente_finto.app.time.sleep", attese.append)
    assert TestClient(crea_app(attesa_lenta=7)).post("/messaggio", json=corpo("lento")).status_code == 200
    assert attese == [7]


@pytest.mark.parametrize("dati", [
    {"messaggio": "", "cronologia": []},
    {"messaggio": "  \n", "cronologia": []},
    {"messaggio": "ciao"},
    {"cronologia": []},
    {"messaggio": "ciao", "cronologia": [{"ruolo": "sistema", "testo": "x"}]},
    {"messaggio": "ciao", "cronologia": [{"ruolo": "utente"}]},
    [],
])
def test_richiesta_non_valida(client, dati):
    r = client.post("/messaggio", json=dati)
    assert r.status_code == 422
    assert set(r.json()) == {"errore"}
    assert r.json()["errore"]["codice"] == "richiesta_non_valida"
    assert r.json()["errore"]["messaggio"].strip()


def test_salute(client):
    r = client.get("/salute")
    assert r.status_code == 200 and r.json()["stato"] == "ok"
