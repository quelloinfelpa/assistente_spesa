"""Il server visto da un client MCP (in memoria, senza rete)."""

import json

import pytest
from mcp import Client

from mcp_prodotti import server as modulo_server
from mcp_prodotti.server import server

pytestmark = pytest.mark.anyio


def leggi(risultato):
    """Il JSON del contratto, come lo riceve il modello: il testo del primo blocco."""
    assert not risultato.is_error
    return json.loads(risultato.content[0].text)


async def test_espone_i_tre_strumenti_con_i_nomi_della_traccia():
    async with Client(server) as client:
        strumenti = {s.name: s for s in (await client.list_tools()).tools}
    assert set(strumenti) == {"cerca_prodotto", "verifica_allergeni", "confronta_prodotti"}
    for strumento in strumenti.values():
        assert strumento.description and strumento.description.strip()


async def test_parametri_tipizzati():
    async with Client(server) as client:
        schemi = {s.name: s.input_schema for s in (await client.list_tools()).tools}
    assert set(schemi["cerca_prodotto"]["properties"]) == {"nome", "codice_a_barre", "categoria"}
    assert not schemi["cerca_prodotto"].get("required")
    assert set(schemi["verifica_allergeni"]["required"]) == {"codice_a_barre", "allergeni"}
    assert schemi["verifica_allergeni"]["properties"]["allergeni"]["type"] == "array"
    assert schemi["confronta_prodotti"]["required"] == ["codici_a_barre"]


async def test_risposta_ok_arriva_come_json_del_contratto():
    async with Client(server) as client:
        risposta = leggi(await client.call_tool("cerca_prodotto", {"nome": "biscotti"}))
    assert risposta["esito"] == "ok"
    assert risposta["dati"]["prodotti"]


async def test_errore_del_contratto_non_e_errore_mcp():
    # Gli errori previsti dal contratto viaggiano nel JSON, non come isError,
    # così il modello li riceve intatti.
    async with Client(server) as client:
        risposta = leggi(await client.call_tool("cerca_prodotto", {}))
    assert risposta["esito"] == "errore"
    assert risposta["errore"]["codice"] == "parametri_non_validi"


async def test_eccezione_imprevista_diventa_errore_interno(monkeypatch):
    def guasto(**_):
        raise RuntimeError("catalogo illeggibile")

    monkeypatch.setattr(modulo_server.strumenti, "cerca_prodotto", guasto)
    async with Client(server) as client:
        risposta = leggi(await client.call_tool("cerca_prodotto", {"nome": "biscotti"}))
    assert risposta["esito"] == "errore"
    assert risposta["errore"]["codice"] == "errore_interno"
