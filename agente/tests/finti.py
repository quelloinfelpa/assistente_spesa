"""Modello linguistico finto per provare il grafo senza LM Studio.

Imita le tre cose che il grafo chiede a ChatOpenAI:
- `ainvoke(messaggi)`: risposta di testo (riassunto, rifiuto);
- `bind_tools(strumenti).ainvoke(messaggi)`: risposta con eventuali chiamate a strumenti (agente);
- `with_structured_output(schema).ainvoke(messaggi)`: oggetto Pydantic (router, revisore).

Le risposte si preparano in una lista e vengono consumate in ordine, una per chiamata.
Una voce `dict` diventa l'oggetto dello schema (se non è valida solleva ValidationError,
come farebbe un'uscita sbagliata del modello vero); una voce che è un'eccezione viene sollevata.
"""

import asyncio
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import Field


class FintoModello(BaseChatModel):
    risposte: list[Any] = Field(default_factory=list)
    chiamate: list[tuple[str, list[BaseMessage]]] = Field(default_factory=list)
    strumenti_collegati: list[str] = Field(default_factory=list)
    ritardo: float = 0.0

    def __init__(self, risposte: list[Any], **dati: Any) -> None:
        super().__init__(risposte=list(risposte), **dati)

    @property
    def _llm_type(self) -> str:
        return "finto"

    def _prossima(self, tipo: str, messaggi: list[BaseMessage]) -> Any:
        self.chiamate.append((tipo, list(messaggi)))
        assert self.risposte, f"risposte esaurite alla chiamata {len(self.chiamate)} ({tipo})"
        voce = self.risposte.pop(0)
        if isinstance(voce, BaseException):
            raise voce
        return voce

    def _risultato(self, tipo: str, messaggi: list[BaseMessage]) -> ChatResult:
        voce = self._prossima(tipo, messaggi)
        assert isinstance(voce, AIMessage), f"attesa un AIMessage per una chiamata '{tipo}', non {voce!r}"
        return ChatResult(generations=[ChatGeneration(message=voce)])

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        return self._risultato(kwargs.get("tipo_finto", "testo"), messages)

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        await asyncio.sleep(self.ritardo)
        return self._risultato(kwargs.get("tipo_finto", "testo"), messages)

    def bind_tools(self, tools, **kwargs):
        self.strumenti_collegati = [convert_to_openai_tool(t)["function"]["name"] for t in tools]
        # Il parametro arriva a _generate/_agenerate: distingue le chiamate dell'agente.
        return self.bind(tipo_finto="strumenti")

    def with_structured_output(self, schema, **kwargs):
        def converti(voce: Any) -> Any:
            assert isinstance(voce, dict), f"atteso un dict per una chiamata strutturata, non {voce!r}"
            return schema.model_validate(voce)

        def sincrona(messaggi):
            return converti(self._prossima("strutturata", list(messaggi)))

        async def asincrona(messaggi):
            await asyncio.sleep(self.ritardo)
            return converti(self._prossima("strutturata", list(messaggi)))

        return RunnableLambda(sincrona, afunc=asincrona)


def chiamata(nome: str, argomenti: dict[str, Any], id: str = "c1") -> AIMessage:
    """Risposta del modello che chiede di eseguire uno strumento."""
    return AIMessage(content="", tool_calls=[{"name": nome, "args": argomenti, "id": id, "type": "tool_call"}])
