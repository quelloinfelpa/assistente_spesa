"""L'agente finto: ogni scenario della specifica (§9), provato senza rete."""

import json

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


# ---------------- POST /messaggio/flusso (decisione 0015) ----------------

INIZIO = ["Collego gli strumenti", "Leggo la domanda", "Scelgo come rispondere"]


@pytest.fixture
def client_flusso():
    return TestClient(crea_app(attesa_lenta=0, attesa_passo=0))


def righe(r):
    return [json.loads(x) for x in r.text.splitlines() if x.strip()]


def passi(r):
    return [riga["testo"] for riga in righe(r) if riga["tipo"] == "passo"]


def test_flusso_messaggio_semplice(client_flusso):
    r = client_flusso.post("/messaggio/flusso", json=corpo("ciao"))
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/x-ndjson")
    assert passi(r) == [*INIZIO, "Controllo la risposta"]
    attesa = client_flusso.post("/messaggio", json=corpo("ciao")).json()
    assert righe(r)[-1] == {"tipo": "risposta", "risposta": attesa}


def test_flusso_fasi_come_nel_contratto(client_flusso):
    fasi = [riga["fase"] for riga in righe(client_flusso.post("/messaggio/flusso", json=corpo("allergie")))[:-1]]
    assert fasi == ["avvio", "lettura", "ragionamento", "strumento", "strumento", "ragionamento", "revisione"]


def test_flusso_allergie(client_flusso):
    r = client_flusso.post("/messaggio/flusso", json=corpo("allergie"))
    assert passi(r) == [*INIZIO, "Cerco il prodotto «prodotto»", "Verifico gli allergeni",
                        "Leggo i risultati e preparo la risposta", "Controllo la risposta"]
    assert len(righe(r)[-1]["risposta"]["strumenti"]) == 2


def test_flusso_linee_guida(client_flusso):
    assert "Cerco nelle linee guida" in passi(client_flusso.post("/messaggio/flusso", json=corpo("linee guida")))


def test_flusso_errore_modello(client_flusso):
    r = client_flusso.post("/messaggio/flusso", json=corpo("errore modello"))
    assert r.status_code == 200
    assert passi(r) == ["Collego gli strumenti", "Leggo la domanda"]
    finale = righe(r)[-1]
    assert (finale["tipo"], finale["stato"], finale["errore"]["codice"]) == ("errore", 503, "modello_non_raggiungibile")
    assert finale["errore"]["messaggio"].strip()


def test_flusso_interrotto_senza_riga_finale(client_flusso):
    r = client_flusso.post("/messaggio/flusso", json=corpo("interrotto"))
    assert r.status_code == 200 and righe(r) and all(riga["tipo"] == "passo" for riga in righe(r))


def test_interrotto_su_messaggio_resta_una_risposta(client):
    # Lo scenario riguarda solo il flusso: POST /messaggio non può "interrompersi" a metà.
    assert client.post("/messaggio", json=corpo("interrotto")).status_code == 200


def test_flusso_rotto(client_flusso):
    finale = righe(client_flusso.post("/messaggio/flusso", json=corpo("rotto")))[-1]
    assert finale == {"tipo": "risposta", "risposta": {"fonti": [], "strumenti": []}}


def test_flusso_righe_in_utf8_una_per_riga(client_flusso):
    r = client_flusso.post("/messaggio/flusso", json=corpo("allergie"))
    assert r.content.endswith(b"\n") and "«prodotto»".encode("utf-8") in r.content


def test_flusso_un_passo_ogni_attesa_passo(monkeypatch):
    attese = []
    monkeypatch.setattr("agente_finto.app.time.sleep", attese.append)
    r = TestClient(crea_app(attesa_lenta=0, attesa_passo=1.5)).post("/messaggio/flusso", json=corpo("ciao"))
    assert attese == [1.5] * len(righe(r))


@pytest.mark.parametrize("dati", [{}, {"messaggio": "", "cronologia": []}, []])
def test_flusso_richiesta_non_valida(client_flusso, dati):
    r = client_flusso.post("/messaggio/flusso", json=dati)
    assert r.status_code == 422 and r.json()["errore"]["codice"] == "richiesta_non_valida"


@pytest.mark.parametrize("testo, stato", [("errore modello", 503), ("interrotto", 502), ("rotto", 502)])
def test_il_back_end_legge_il_flusso_dell_agente_finto(testo, stato):
    # Le due metà insieme: AgenteRemoto (back-end) contro questo agente finto, senza rete.
    from backend.agente_remoto import AgenteRemoto, ErroreAgente

    remoto = AgenteRemoto("http://agente", 120, client=TestClient(crea_app(attesa_lenta=0, attesa_passo=0)))
    visti = []
    assert remoto.invia("sono allergico", [], al_passo=visti.append).risposta.startswith("**[AGENTE FINTO]**")
    assert visti == [*INIZIO, "Cerco il prodotto «prodotto»", "Verifico gli allergeni",
                     "Leggo i risultati e preparo la risposta", "Controllo la risposta"]
    with pytest.raises(ErroreAgente) as e:
        remoto.invia(testo, [])
    assert e.value.stato == stato
