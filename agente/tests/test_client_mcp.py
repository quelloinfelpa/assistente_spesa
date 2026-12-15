"""Client MCP dell'agente con l'SDK `mcp` 2.x (decisione 0014, specifica del grafo punto 3).

I server sono veri `MCPServer` dell'SDK collegati in memoria (come nei test di /salute); il server
spento è una porta locale chiusa. Niente rete esterna.
"""

from typing import Any

import pytest
from mcp import Client
from mcp.server.mcpserver import MCPServer

from agente.registro import Registro
from agente.strumenti import carica_strumenti, converti

pytestmark = pytest.mark.anyio

SPENTO = "http://127.0.0.1:9/mcp"

PRODOTTO = {"esito": "ok", "dati": {"prodotti": [{"codice_a_barre": "8076809513388", "nome": "Biscotti frollini"}]}}
PASSAGGI = {"esito": "ok", "dati": {"passaggi": [
    {"id": "lg-1", "testo": "Limitare gli zuccheri.", "documento": "Linee guida", "direttiva": "zuccheri",
     "titolo_direttiva": "Zuccheri", "sezione": "Perché", "pagina": 70, "punteggio": 0.8, "url": None},
]}}


def server_prodotti() -> MCPServer:
    server = MCPServer(name="mcp_prodotti")

    @server.tool(description="Cerca un prodotto per nome o codice a barre.")
    def cerca_prodotto(nome: str | None = None, codice_a_barre: str | None = None) -> dict[str, Any]:
        return PRODOTTO

    return server


def server_linee_guida() -> MCPServer:
    server = MCPServer(name="mcp_linee_guida")

    @server.tool(description="Cerca passaggi nelle linee guida.")
    def cerca_linee_guida(query: str, k: int = 5) -> dict[str, Any]:
        return PASSAGGI

    return server


def per_nome(strumenti):
    return {s.name: s for s in strumenti}


async def test_carica_gli_strumenti_di_entrambi_i_server_con_nome_descrizione_e_schema():
    registro = Registro()
    strumenti = per_nome(await carica_strumenti(
        {"mcp_prodotti": server_prodotti(), "mcp_linee_guida": server_linee_guida()}, registro,
    ))

    assert set(strumenti) == {"cerca_prodotto", "cerca_linee_guida"}
    assert strumenti["cerca_prodotto"].description == "Cerca un prodotto per nome o codice a barre."
    schema = strumenti["cerca_linee_guida"].args_schema
    assert schema["required"] == ["query"] and set(schema["properties"]) == {"query", "k"}
    assert registro.server_non_disponibili == []


async def test_chiamata_passa_dal_server_e_finisce_nella_traccia():
    registro = Registro()
    strumenti = per_nome(await carica_strumenti(
        {"mcp_prodotti": server_prodotti(), "mcp_linee_guida": server_linee_guida()}, registro,
    ))

    testo = await strumenti["cerca_linee_guida"].ainvoke({"query": "zuccheri"})

    assert '"numero": 1' in testo  # il modello riceve i passaggi numerati dall'involucro
    [voce] = registro.traccia
    assert (voce.nome, voce.argomenti, voce.esito, voce.risultato) == (
        "cerca_linee_guida", {"query": "zuccheri"}, "ok", PASSAGGI,
    )


async def test_server_che_non_risponde_va_in_server_non_disponibili():
    registro = Registro()
    strumenti = per_nome(await carica_strumenti(
        {"mcp_prodotti": SPENTO, "mcp_linee_guida": server_linee_guida()}, registro, timeout_s=0.5,
    ))

    assert set(strumenti) == {"cerca_linee_guida"}
    assert registro.server_non_disponibili == ["mcp_prodotti"]


async def test_server_non_disponibili_nell_ordine_dei_server():
    registro = Registro()
    await carica_strumenti({"mcp_prodotti": SPENTO, "mcp_linee_guida": SPENTO}, registro, timeout_s=0.5)

    assert registro.server_non_disponibili == ["mcp_prodotti", "mcp_linee_guida"]


async def test_server_che_cade_durante_la_chiamata_da_strumento_non_disponibile():
    # Definizione presa da un server vivo, chiamata verso una porta chiusa: il server è caduto dopo l'elenco.
    async with Client(server_prodotti()) as client:
        [definizione] = (await client.list_tools()).tools
    registro = Registro()
    strumento = converti(SPENTO, definizione, registro)

    testo = await strumento.ainvoke({"nome": "biscotti"})

    assert "strumento_non_disponibile" in testo
    [voce] = registro.traccia
    assert (voce.esito, voce.codice, voce.risultato) == ("errore", "strumento_non_disponibile", None)
