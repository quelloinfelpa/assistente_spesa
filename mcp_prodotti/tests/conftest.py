from pathlib import Path

import pytest

CATALOGO_FINTO = Path(__file__).parent / "dati" / "catalogo_finto.json"


@pytest.fixture
def anyio_backend():
    # I test asincroni (client MCP in memoria) girano su asyncio.
    return "asyncio"


@pytest.fixture(autouse=True)
def catalogo_finto(monkeypatch):
    # Tutti i test leggono il catalogo finto: prodotti inventati nel formato di `costruisci`, mai la rete.
    monkeypatch.setenv("MCP_PRODOTTI_CATALOGO", str(CATALOGO_FINTO))
