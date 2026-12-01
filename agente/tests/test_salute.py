"""GET /salute: sempre 200, con lo stato di LM Studio e dei server MCP (contratto messaggi, decisione 0011)."""

import httpx
import pytest
from mcp.server.mcpserver import MCPServer

from agente import salute

# Porta locale su cui non ascolta nessuno: la connessione viene rifiutata subito.
SPENTO = "http://127.0.0.1:9"


def _lmstudio_finto(modelli: list[str]) -> httpx.MockTransport:
    def gestore(richiesta: httpx.Request) -> httpx.Response:
        assert richiesta.url.path == "/v1/models"
        return httpx.Response(200, json={"object": "list", "data": [{"id": m, "object": "model"} for m in modelli]})

    return httpx.MockTransport(gestore)


@pytest.mark.anyio
async def test_modello_presente():
    transport = _lmstudio_finto(["google/gemma-4-e4b", "altro"])
    assert await salute.modello_raggiungibile("http://lms/v1", "google/gemma-4-e4b", transport) is True


@pytest.mark.anyio
async def test_modello_non_caricato():
    transport = _lmstudio_finto(["altro"])
    assert await salute.modello_raggiungibile("http://lms/v1", "google/gemma-4-e4b", transport) is False


@pytest.mark.anyio
async def test_lmstudio_spento():
    assert await salute.modello_raggiungibile(f"{SPENTO}/v1", "google/gemma-4-e4b") is False


@pytest.mark.anyio
async def test_server_mcp_raggiungibile():
    server = MCPServer(name="finto")

    @server.tool()
    def eco(testo: str) -> str:
        return testo

    assert await salute.server_mcp_raggiungibile(server) is True


@pytest.mark.anyio
async def test_server_mcp_spento():
    assert await salute.server_mcp_raggiungibile(f"{SPENTO}/mcp") is False


def test_salute_sempre_200_anche_con_tutto_spento(client, monkeypatch):
    monkeypatch.setenv("LMSTUDIO_URL", f"{SPENTO}/v1")
    monkeypatch.setenv("MODELLO", "modello-di-prova")
    monkeypatch.setenv("MCP_PRODOTTI_URL", f"{SPENTO}/mcp")
    monkeypatch.setenv("MCP_LINEE_GUIDA_URL", f"{SPENTO}/mcp")
    risposta = client.get("/salute")
    assert risposta.status_code == 200
    assert risposta.json() == {
        "stato": "ok",
        "modello": {"nome": "modello-di-prova", "raggiungibile": False},
        "server_mcp": {"mcp_prodotti": False, "mcp_linee_guida": False},
    }
