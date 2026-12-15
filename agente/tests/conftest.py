import pytest
from fastapi.testclient import TestClient

from agente.app import app


@pytest.fixture
def anyio_backend():
    # I test asincroni (controlli di /salute) girano su asyncio.
    return "asyncio"


@pytest.fixture
def client():
    # raise_server_exceptions=False: vogliamo vedere la risposta 500 del contratto, non l'eccezione.
    return TestClient(app, raise_server_exceptions=False)
