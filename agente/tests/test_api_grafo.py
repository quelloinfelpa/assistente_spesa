"""POST /messaggio con il grafo vero: dall'HTTP alla risposta del contratto, senza LM Studio.

Il modello e il caricatore degli strumenti si sostituiscono nelle due funzioni di app.py che li creano.
"""

import httpx
import openai
import pytest
from langchain_core.messages import AIMessage

from agente import app as modulo_app
from agente.modelli import Risposta
from finti import FintoModello, chiamata
from test_grafo import COERENTE, IN_AMBITO
from test_servizio import caricatore

# Quello vero, salvato prima che le fixture lo sostituiscano.
CREA_CARICATORE = modulo_app.crea_caricatore

RICHIESTA = {"messaggio": "Quanti zuccheri al giorno?", "cronologia": []}


@pytest.fixture
def con_grafo(monkeypatch):
    """Grafo vero con modello finto: restituisce la funzione che prepara le risposte del modello."""
    monkeypatch.delenv("AGENTE_FINTO", raising=False)
    monkeypatch.setattr(modulo_app, "crea_caricatore", lambda impostazioni: caricatore())

    def prepara(risposte):
        modello = FintoModello(risposte)
        monkeypatch.setattr(modulo_app, "crea_modello", lambda impostazioni: modello)
        return modello

    return prepara


def test_post_messaggio_da_capo_a_fondo(client, con_grafo):
    con_grafo([
        IN_AMBITO,
        chiamata("cerca_linee_guida", {"query": "zuccheri"}),
        AIMessage("Limita gli zuccheri semplici [1]."),
        COERENTE,
    ])

    risposta = client.post("/messaggio", json=RICHIESTA)

    assert risposta.status_code == 200
    corpo = Risposta.model_validate(risposta.json())
    assert corpo.risposta == "Limita gli zuccheri semplici [1]."
    assert [f.numero for f in corpo.fonti] == [1]
    assert [c.nome for c in corpo.strumenti] == ["cerca_linee_guida"]
    assert corpo.limite_raggiunto is False


def test_modello_irraggiungibile_503_nel_formato_del_contratto(client, con_grafo):
    con_grafo([openai.APIConnectionError(request=httpx.Request("POST", "http://lmstudio.finto/v1"))])

    risposta = client.post("/messaggio", json=RICHIESTA)

    assert risposta.status_code == 503
    assert risposta.json()["errore"]["codice"] == "modello_non_raggiungibile"


def test_agente_finto_usa_le_risposte_fisse(client, monkeypatch):
    monkeypatch.setenv("AGENTE_FINTO", "1")

    def vietato(impostazioni):
        raise AssertionError("con AGENTE_FINTO=1 il modello non va creato")

    monkeypatch.setattr(modulo_app, "crea_modello", vietato)

    risposta = client.post("/messaggio", json={"messaggio": "prova #limite", "cronologia": []})

    assert risposta.status_code == 200
    assert risposta.json()["limite_raggiunto"] is True


def test_server_mcp_spenti_dichiarati_nella_risposta(client, con_grafo, monkeypatch):
    # Caricatore vero verso due porte chiuse: nessuno strumento, l'agente lo dichiara.
    monkeypatch.setenv("MCP_PRODOTTI_URL", "http://127.0.0.1:9/mcp")
    monkeypatch.setenv("MCP_LINEE_GUIDA_URL", "http://127.0.0.1:9/mcp")
    monkeypatch.setattr(modulo_app, "crea_caricatore", CREA_CARICATORE)
    con_grafo([IN_AMBITO, AIMessage("Non posso verificarlo ora."), COERENTE])

    corpo = client.post("/messaggio", json=RICHIESTA).json()

    assert "ricerca e verifica dei prodotti, ricerca nelle linee guida" in corpo["risposta"]
    assert corpo["strumenti"] == []
