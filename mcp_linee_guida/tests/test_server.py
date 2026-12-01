"""Il server visto da un client MCP (in memoria, senza rete)."""

import json

import pytest
from mcp import Client

from mcp_linee_guida import server as modulo_server
from mcp_linee_guida.direttive import DIRETTIVE
from motore_fisso import MotoreFisso
from mcp_linee_guida.server import server

pytestmark = pytest.mark.anyio


@pytest.fixture(autouse=True)
def motore_fisso(monkeypatch):
    # il server vero usa Qdrant; qui bastano i passaggi fissi per provare il protocollo MCP
    monkeypatch.setattr(modulo_server, "motore", MotoreFisso())


def leggi(risultato):
    """Il JSON del contratto, come lo riceve il modello: il testo del primo blocco."""
    assert not risultato.is_error
    return json.loads(risultato.content[0].text)


async def test_un_solo_strumento_con_le_direttive_nella_descrizione():
    async with Client(server) as client:
        strumenti = (await client.list_tools()).tools
    assert [s.name for s in strumenti] == ["cerca_linee_guida"]
    descrizione = strumenti[0].description
    assert descrizione and descrizione.strip()
    for identificatore in DIRETTIVE:
        assert f"`{identificatore}`" in descrizione


async def test_parametri_tipizzati():
    async with Client(server) as client:
        [strumento] = (await client.list_tools()).tools
    schema = strumento.input_schema
    assert schema["required"] == ["query"]
    assert set(schema["properties"]) == {"query", "direttiva", "k"}
    assert schema["properties"]["query"]["type"] == "string"
    tipi_k = {t.get("type") for t in schema["properties"]["k"].get("anyOf", [schema["properties"]["k"]])}
    assert "integer" in tipi_k


async def test_risposta_ok_arriva_come_json_del_contratto():
    async with Client(server) as client:
        risposta = leggi(await client.call_tool("cerca_linee_guida", {"query": "zuccheri"}))
    assert risposta["esito"] == "ok"
    assert risposta["dati"]["direttiva"] is None
    assert risposta["dati"]["passaggi"]


async def test_errore_del_contratto_non_e_errore_mcp():
    # Gli errori previsti dal contratto viaggiano nel JSON, non come isError,
    # così il modello li riceve intatti.
    async with Client(server) as client:
        risposta = leggi(await client.call_tool("cerca_linee_guida", {"query": ""}))
    assert risposta["esito"] == "errore"
    assert risposta["errore"]["codice"] == "parametri_non_validi"


async def test_nessun_risultato_con_le_soglie_provvisorie():
    async with Client(server) as client:
        risposta = leggi(await client.call_tool("cerca_linee_guida", {"query": "ricetta del tiramisù"}))
    assert risposta["errore"]["codice"] == "nessun_risultato"


async def test_soglie_dalle_variabili_d_ambiente(monkeypatch):
    # Con soglia 0 anche il tiramisù passa: le soglie si leggono davvero dall'ambiente.
    monkeypatch.setenv("SOGLIA_ASSOLUTA", "0")
    monkeypatch.setenv("MARGINE_RELATIVO", "1")
    async with Client(server) as client:
        risposta = leggi(await client.call_tool("cerca_linee_guida", {"query": "ricetta del tiramisù"}))
    assert risposta["esito"] == "ok"


async def test_eccezione_imprevista_diventa_errore_interno(monkeypatch):
    def guasto(*_, **__):
        raise RuntimeError("guasto imprevisto")

    monkeypatch.setattr(modulo_server.ricerca, "cerca_linee_guida", guasto)
    async with Client(server) as client:
        risposta = leggi(await client.call_tool("cerca_linee_guida", {"query": "zuccheri"}))
    assert risposta["esito"] == "errore"
    assert risposta["errore"]["codice"] == "errore_interno"
