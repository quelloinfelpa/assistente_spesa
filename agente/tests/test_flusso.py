"""POST /messaggio/flusso: i passi del turno in NDJSON e per ultima la risposta (decisione 0015).

Stesso grafo vero e modello finto di test_api_grafo.py; con AGENTE_FINTO=1 le risposte fisse, senza attese.
"""

import json

import httpx
import openai
from langchain_core.messages import AIMessage

from agente import risposte_fisse, servizio
from agente.passi import AVVIO
from finti import chiamata
from test_api_grafo import RICHIESTA, con_grafo  # noqa: F401 (fixture)
from test_grafo import COERENTE, IN_AMBITO

RISPOSTE_LINEE_GUIDA = [
    IN_AMBITO,
    chiamata("cerca_linee_guida", {"query": "zuccheri"}),
    AIMessage("Limita gli zuccheri semplici [1]."),
    COERENTE,
]


def righe(risposta) -> list[dict]:
    return [json.loads(riga) for riga in risposta.text.splitlines() if riga.strip()]


def test_flusso_ndjson_con_passi_e_risposta(client, con_grafo):
    con_grafo(RISPOSTE_LINEE_GUIDA)

    risposta = client.post("/messaggio/flusso", json=RICHIESTA)

    assert risposta.status_code == 200
    assert risposta.headers["content-type"].startswith("application/x-ndjson")
    eventi = righe(risposta)
    passi, ultima = eventi[:-1], eventi[-1]
    assert passi
    for passo in passi:
        assert passo["tipo"] == "passo"
        assert passo["fase"] and passo["testo"]
    assert ultima["tipo"] == "risposta"
    assert ultima["risposta"]["risposta"] == "Limita gli zuccheri semplici [1]."


def test_ultima_riga_uguale_a_post_messaggio(client, con_grafo):
    con_grafo(RISPOSTE_LINEE_GUIDA)
    dal_flusso = righe(client.post("/messaggio/flusso", json=RICHIESTA))[-1]["risposta"]

    con_grafo(RISPOSTE_LINEE_GUIDA)
    intera = client.post("/messaggio", json=RICHIESTA).json()

    # La durata delle chiamate cambia da un'esecuzione all'altra: si confronta tutto il resto.
    for corpo in (dal_flusso, intera):
        for strumento in corpo["strumenti"]:
            strumento.pop("durata_ms")
    assert dal_flusso == intera


def test_flusso_modello_irraggiungibile(client, con_grafo):
    con_grafo([openai.APIConnectionError(request=httpx.Request("POST", "http://lmstudio.finto/v1"))])

    risposta = client.post("/messaggio/flusso", json=RICHIESTA)

    # Gli header partono con il primo passo: l'errore viaggia nell'ultima riga, non nello stato HTTP.
    assert risposta.status_code == 200
    ultima = righe(risposta)[-1]
    assert ultima["tipo"] == "errore"
    assert ultima["stato"] == 503
    assert ultima["errore"]["codice"] == "modello_non_raggiungibile"
    assert ultima["errore"]["messaggio"]


def test_flusso_errore_imprevisto(client, con_grafo, monkeypatch):
    async def guasto(richiesta, **kw):
        yield AVVIO
        raise RuntimeError("guasto simulato")

    monkeypatch.setattr(servizio, "esegui_turno", guasto)

    eventi = righe(client.post("/messaggio/flusso", json=RICHIESTA))

    assert [e["tipo"] for e in eventi] == ["passo", "errore"]
    assert eventi[1]["stato"] == 500
    assert eventi[1]["errore"]["codice"] == "errore_interno"


def test_flusso_richiesta_non_valida(client):
    risposta = client.post("/messaggio/flusso", json={"messaggio": ""})

    assert risposta.status_code == 422
    assert risposta.json()["errore"]["codice"] == "richiesta_non_valida"


def test_flusso_agente_finto(client, monkeypatch):
    monkeypatch.setenv("AGENTE_FINTO", "1")
    monkeypatch.setattr(risposte_fisse, "RITARDO_PASSI_FINTI", 0)
    richiesta = {"messaggio": "biscotti e nocciole", "cronologia": []}

    eventi = righe(client.post("/messaggio/flusso", json=richiesta))

    assert len([e for e in eventi[:-1] if e["tipo"] == "passo"]) >= 2
    assert all(e["tipo"] == "passo" for e in eventi[:-1])
    assert eventi[-1]["tipo"] == "risposta"
    assert eventi[-1]["risposta"] == client.post("/messaggio", json=richiesta).json()


def test_flusso_agente_finto_parola_chiave_errore(client, monkeypatch):
    monkeypatch.setenv("AGENTE_FINTO", "1")
    monkeypatch.setattr(risposte_fisse, "RITARDO_PASSI_FINTI", 0)

    eventi = righe(client.post("/messaggio/flusso", json={"messaggio": "prova #errore-modello", "cronologia": []}))

    assert eventi == [
        {
            "tipo": "errore",
            "stato": 503,
            "errore": {
                "codice": "modello_non_raggiungibile",
                "messaggio": "Il modello linguistico non risponde: verificare che LM Studio sia avviato.",
            },
        }
    ]
