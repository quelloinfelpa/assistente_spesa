"""Conformità di un agente al contratto docs/contratti/messaggi.md.

Senza AGENTE_PROVA_URL prova l'agente finto. Con AGENTE_PROVA_URL=http://... prova, con le stesse
regole, l'agente che risponde a quell'indirizzo: è la verifica di ingresso per l'integrazione.
Controlla solo ciò che vale per qualunque agente, mai il contenuto delle risposte.
"""

import json
import os
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from agente_finto.app import crea_app

INDIRIZZO = os.environ.get("AGENTE_PROVA_URL", "").strip()
ATTESA = 670  # poco più dei 660 secondi dell'interfaccia (TEMPO_MASSIMO dell'agente 600)
pytestmark = [pytest.mark.agente_vero] if INDIRIZZO else []

DOMANDE = ["Ciao, che cosa sai fare?", "Sono allergico alla frutta a guscio: quale biscotto posso comprare?",
           "Che cosa dicono le linee guida sui dolci?"]


@pytest.fixture(scope="module")
def client():
    if INDIRIZZO:
        with httpx.Client(base_url=INDIRIZZO.rstrip("/"), timeout=ATTESA) as vero:
            yield vero
    else:
        yield TestClient(crea_app(attesa_lenta=0, attesa_passo=0))


def _costante_vietata(nome):
    raise AssertionError(f"JSON non standard: {nome}")


def leggi(risposta) -> dict:
    """Il corpo come JSON standard, senza NaN né caratteri che PostgreSQL rifiuta."""
    dati = json.loads(risposta.content.decode("utf-8"), parse_constant=_costante_vietata)
    testo = json.dumps(dati, ensure_ascii=False)
    assert "\\u0000" not in testo
    testo.encode("utf-8")  # fallisce su mezza emoji
    return dati


def _testo(valore):
    return isinstance(valore, str) and valore.strip() != ""


def _intero(valore):
    return isinstance(valore, int) and not isinstance(valore, bool)


# Stessa regola dell'agente (agente/src/agente/fonti.py, _CITAZIONE; Issue #55): una citazione è [3] oppure
# [1, 3], con numeri di 1-3 cifre; un numero più lungo tra quadre (un codice a barre) non è una citazione.
_CITAZIONE = re.compile(r"\[(\d{1,3}(?:\s*,\s*\d{1,3})*)\]")


def citazioni(testo: str) -> set[int]:
    """I numeri citati nel testo, anche quelli scritti insieme ([1, 3] vale 1 e 3)."""
    return {int(n) for gruppo in _CITAZIONE.findall(testo) for n in gruppo.split(",")}


def controlla(dati: dict):
    assert {"risposta", "fonti", "strumenti", "citazioni_scartate", "limite_raggiunto"} <= set(dati)
    assert _testo(dati["risposta"])
    assert isinstance(dati["limite_raggiunto"], bool)
    assert isinstance(dati["citazioni_scartate"], list) and all(_intero(n) for n in dati["citazioni_scartate"])

    assert isinstance(dati["fonti"], list)
    for f in dati["fonti"]:
        assert {"numero", "documento", "direttiva", "sezione", "pagina", "url", "estratto"} <= set(f)
        assert _intero(f["numero"]) and f["numero"] > 0
        assert _testo(f["documento"]) and _testo(f["sezione"])
        assert f["direttiva"] is None or isinstance(f["direttiva"], str)
        assert f["pagina"] is None or _intero(f["pagina"])
        assert f["url"] is None or isinstance(f["url"], str)
        assert f["estratto"] is None or isinstance(f["estratto"], str)
    numeri = [f["numero"] for f in dati["fonti"]]
    assert len(numeri) == len(set(numeri)), "numeri di fonte ripetuti"

    assert citazioni(dati["risposta"]) == set(numeri), "le citazioni [n] e le fonti devono corrispondere"

    assert isinstance(dati["strumenti"], list)
    for s in dati["strumenti"]:
        assert {"nome", "argomenti", "esito", "codice", "durata_ms", "risultato"} <= set(s)
        assert _testo(s["nome"]) and isinstance(s["argomenti"], dict)
        assert s["esito"] in ("ok", "vuoto", "errore")
        assert (s["codice"] is None) if s["esito"] == "ok" else _testo(s["codice"])
        assert _intero(s["durata_ms"]) and s["durata_ms"] >= 0
        assert s["risultato"] is None or isinstance(s["risultato"], dict)
    if dati["fonti"]:
        assert "cerca_linee_guida" in [s["nome"] for s in dati["strumenti"]], "fonti senza ricerca nello stesso turno"


def test_salute(client):
    r = client.get("/salute")
    assert r.status_code == 200 and leggi(r)["stato"] == "ok"


@pytest.mark.parametrize("domanda", DOMANDE)
def test_risposta_conforme(client, domanda):
    r = client.post("/messaggio", json={"messaggio": domanda, "cronologia": []})
    assert r.status_code == 200, r.text
    controlla(leggi(r))


def test_accetta_una_coppia_di_cronologia(client):
    cronologia = [{"ruolo": "utente", "testo": "Ciao"}, {"ruolo": "assistente", "testo": "Ciao! Come posso aiutarti?"}]
    r = client.post("/messaggio", json={"messaggio": "E adesso?", "cronologia": cronologia})
    assert r.status_code == 200, r.text
    controlla(leggi(r))


@pytest.mark.parametrize("corpo", [
    {"cronologia": []},
    {"messaggio": "", "cronologia": []},
    {"messaggio": "ciao"},
    {"messaggio": "ciao", "cronologia": [{"ruolo": "sistema", "testo": "x"}]},
])
def test_richiesta_non_valida(client, corpo):
    r = client.post("/messaggio", json=corpo)
    assert r.status_code == 422
    errore = leggi(r)["errore"]
    assert errore["codice"] == "richiesta_non_valida" and _testo(errore["messaggio"])


def _risposta_con_fonte(**cambi) -> dict:
    fonte = {"numero": 1, "documento": "Documento", "direttiva": "Direttiva", "sezione": "Sezione", "pagina": 1,
             "url": None, "estratto": None, **cambi}
    return {"risposta": "Testo [1].", "fonti": [fonte], "citazioni_scartate": [], "limite_raggiunto": False,
            "strumenti": [{"nome": "cerca_linee_guida", "argomenti": {}, "esito": "ok", "codice": None,
                           "durata_ms": 1, "risultato": None}]}


@pytest.mark.parametrize("direttiva", ["Zuccheri, dolci e bevande zuccherate: meno è meglio", None])
def test_direttiva_testo_o_null(direttiva):
    # null per i passaggi delle parti introduttive, che non appartengono a nessuna direttiva
    controlla(_risposta_con_fonte(direttiva=direttiva))


@pytest.mark.parametrize("direttiva", [8, ["Direttiva"], {"titolo": "Direttiva"}, True])
def test_direttiva_di_altro_tipo_rifiutata(direttiva):
    with pytest.raises(AssertionError):
        controlla(_risposta_con_fonte(direttiva=direttiva))


def test_direttiva_mancante_rifiutata():
    risposta = _risposta_con_fonte()
    del risposta["fonti"][0]["direttiva"]
    with pytest.raises(AssertionError):
        controlla(risposta)


def _risposta_con_fonti(testo: str, numeri: list[int]) -> dict:
    risposta = _risposta_con_fonte()
    modello = risposta["fonti"][0]
    risposta["risposta"] = testo
    risposta["fonti"] = [{**modello, "numero": n} for n in numeri]
    return risposta


# Citazioni come le riconosce l'agente (agente/src/agente/fonti.py, _CITAZIONE): numeri di 1-3 cifre tra
# quadre, anche più d'uno separati da virgola; un numero più lungo (un codice a barre) resta testo.
@pytest.mark.parametrize("testo, numeri", [
    ("Testo [1, 3].", [1, 3]),
    ("Testo [1,3] e ancora [3].", [1, 3]),
    ("Testo [2 , 10 ,7].", [2, 7, 10]),
    ("Codice [8076809513388], testo [1].", [1]),
    ("Codice [8076809513388] e nessuna fonte.", []),
    ("Note [a], [1-3], [ 1 ] e [1, ] non sono citazioni; questa sì [4].", [4]),
])
def test_citazioni_come_le_riconosce_l_agente(testo, numeri):
    controlla(_risposta_con_fonti(testo, numeri))


@pytest.mark.parametrize("testo, numeri", [
    ("Testo [1, 3].", [1]),         # [3] citato senza fonte
    ("Testo [1].", [1, 3]),         # fonte 3 mai citata
    ("Codice [8076809513388].", [8076809513388]),
])
def test_citazioni_e_fonti_diverse_rifiutate(testo, numeri):
    with pytest.raises(AssertionError):
        controlla(_risposta_con_fonti(testo, numeri))


# ---------------- POST /messaggio/flusso (decisione 0015) ----------------

FINALI = ("risposta", "errore")


def righe_del_flusso(risposta) -> list[dict]:
    """Le righe NDJSON non vuote, ognuna JSON standard come i corpi di POST /messaggio."""
    contenuto = risposta.content
    assert contenuto.endswith(b"\n"), "ogni riga termina con \\n"
    return [leggi(httpx.Response(200, content=riga)) for riga in contenuto.split(b"\n") if riga.strip()]


@pytest.mark.parametrize("domanda", DOMANDE[:1])
def test_flusso_conforme(client, domanda):
    r = client.post("/messaggio/flusso", json={"messaggio": domanda, "cronologia": []})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/x-ndjson")
    righe = righe_del_flusso(r)
    assert all(isinstance(riga, dict) and riga.get("tipo") in ("passo", *FINALI) for riga in righe)
    for riga in righe:
        if riga["tipo"] == "passo":
            assert isinstance(riga.get("fase"), str) and _testo(riga.get("testo"))
    finali = [i for i, riga in enumerate(righe) if riga["tipo"] in FINALI]
    assert finali == [len(righe) - 1], "esattamente una riga finale, ed è l'ultima"
    finale = righe[-1]
    if finale["tipo"] == "risposta":
        controlla(finale["risposta"])
    else:
        assert _intero(finale["stato"]) and 500 <= finale["stato"] <= 599
        assert _testo(finale["errore"]["messaggio"])


def test_flusso_richiesta_non_valida(client):
    r = client.post("/messaggio/flusso", json={})
    assert r.status_code == 422
    errore = leggi(r)["errore"]
    assert errore["codice"] == "richiesta_non_valida" and _testo(errore["messaggio"])
