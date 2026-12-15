import pytest


@pytest.fixture
def anyio_backend():
    # I test asincroni (client MCP in memoria) girano su asyncio.
    return "asyncio"
