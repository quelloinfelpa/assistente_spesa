"""Il modello finto usato dai test del grafo si comporta come ChatOpenAI per ciò che il grafo usa."""

import time
from typing import Literal

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from pydantic import BaseModel, ValidationError

from finti import FintoModello, chiamata


class Schema(BaseModel):
    ambito: Literal["in_ambito", "fuori_ambito"]
    motivo: str


@tool
def cerca_prodotto(nome: str) -> str:
    """Cerca un prodotto."""
    return "{}"


DOMANDA = [HumanMessage("ciao")]


@pytest.mark.anyio
async def test_consuma_le_risposte_in_ordine():
    modello = FintoModello([AIMessage("primo"), {"ambito": "in_ambito", "motivo": "x"}, ValueError("guasto")])

    assert (await modello.ainvoke(DOMANDA)).content == "primo"
    assert await modello.with_structured_output(Schema).ainvoke(DOMANDA) == Schema(ambito="in_ambito", motivo="x")
    with pytest.raises(ValueError, match="guasto"):
        await modello.ainvoke(DOMANDA)


@pytest.mark.anyio
async def test_registra_tipo_e_messaggi():
    modello = FintoModello([AIMessage("a"), {"ambito": "fuori_ambito", "motivo": "y"}, AIMessage("b")])

    await modello.ainvoke(DOMANDA)
    await modello.with_structured_output(Schema, method="json_schema").ainvoke(DOMANDA)
    await modello.bind_tools([cerca_prodotto]).ainvoke(DOMANDA)

    assert [tipo for tipo, _ in modello.chiamate] == ["testo", "strutturata", "strumenti"]
    assert all(messaggi[0].content == "ciao" for _, messaggi in modello.chiamate)


@pytest.mark.anyio
async def test_bind_tools_registra_i_nomi_e_restituisce_le_chiamate():
    modello = FintoModello([chiamata("cerca_prodotto", {"nome": "frollini"}, id="c7")])

    risposta = await modello.bind_tools([cerca_prodotto]).ainvoke(DOMANDA)

    assert modello.strumenti_collegati == ["cerca_prodotto"]
    assert risposta.tool_calls[0]["name"] == "cerca_prodotto"
    assert risposta.tool_calls[0]["args"] == {"nome": "frollini"}
    assert risposta.tool_calls[0]["id"] == "c7"


@pytest.mark.anyio
async def test_dict_non_valido_solleva_validation_error():
    modello = FintoModello([{"ambito": "boh"}])

    with pytest.raises(ValidationError):
        await modello.with_structured_output(Schema).ainvoke(DOMANDA)


@pytest.mark.anyio
async def test_risposte_esaurite_solleva_assertion_error():
    modello = FintoModello([])

    with pytest.raises(AssertionError, match="esaurite"):
        await modello.ainvoke(DOMANDA)


@pytest.mark.anyio
async def test_ritardo_prima_di_rispondere():
    modello = FintoModello([AIMessage("lento")], ritardo=0.05)

    inizio = time.perf_counter()
    await modello.ainvoke(DOMANDA)

    assert time.perf_counter() - inizio >= 0.05
