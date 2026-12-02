"""Grafo dell'agente con LangGraph (docs/agente/specifica-grafo.md, punto 1).

    START → riassunto → router ──fuori_ambito──→ rifiuto → END
                           │ in_ambito
                           ↓
              ┌──────→  agente  ⇄  strumenti
              │            │  └── iterazioni = MAX_ITERAZIONI ──→ limite → END
              │   nessuna chiamata a strumenti
              │            ↓
              └─ non_coerente (rimandi < MAX_RIMANDI) ── revisore ── coerente / rimandi esauriti → END

Condizione di arresto: il modello risponde senza chiedere strumenti, oppure il contatore delle
chiamate al nodo agente raggiunge MAX_ITERAZIONI (nodo limite, testo fisso scritto dal codice).
Modello e strumenti arrivano da fuori: nei test sono finti, in produzione ChatOpenAI e gli strumenti MCP.
"""

from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode

from agente.config import Impostazioni
from agente.nodi import (
    instrada_dopo_agente,
    instrada_dopo_revisore,
    instrada_dopo_router,
    nodo_agente,
    nodo_limite,
    nodo_revisore,
    nodo_riassunto,
    nodo_rifiuto,
    nodo_router,
)
from agente.registro import Registro
from agente.stato import Stato


def limite_ricorsione(impostazioni: Impostazioni) -> int:
    """`recursion_limit` di LangGraph: rete di sicurezza, mai raggiunta da un grafo corretto.

    LangGraph conta ogni passo (ogni nodo eseguito). Il percorso più lungo possibile è
    riassunto, router, poi per ogni chiamata all'agente al massimo agente + strumenti + revisore,
    più il nodo limite: 4 passi per ogni chiamata all'agente (rimandi compresi) danno ampio margine.
    """
    return 4 * (impostazioni.max_iterazioni + impostazioni.max_rimandi) + 10


def costruisci_grafo(
    modello: BaseChatModel, strumenti: list[BaseTool], impostazioni: Impostazioni, registro: Registro
) -> CompiledStateGraph:
    grafo = StateGraph(Stato)

    grafo.add_node("riassunto", nodo_riassunto(modello, impostazioni))
    grafo.add_node("router", nodo_router(modello))
    grafo.add_node("rifiuto", nodo_rifiuto(modello))
    grafo.add_node("agente", nodo_agente(modello, strumenti, registro))
    # ToolNode esegue tutte le chiamate chieste dal modello in quel passo; uno strumento inesistente
    # diventa un ToolMessage di errore per il modello, senza eccezioni. Legge "messaggi", non "messages".
    grafo.add_node("strumenti", ToolNode(strumenti, messages_key="messaggi"))
    grafo.add_node("revisore", nodo_revisore(modello, impostazioni))
    grafo.add_node("limite", nodo_limite(impostazioni, registro))

    grafo.add_edge(START, "riassunto")
    grafo.add_edge("riassunto", "router")
    grafo.add_conditional_edges("router", instrada_dopo_router, ["rifiuto", "agente"])
    grafo.add_edge("rifiuto", END)
    grafo.add_conditional_edges("agente", instrada_dopo_agente(impostazioni), ["strumenti", "limite", "revisore"])
    grafo.add_edge("strumenti", "agente")
    grafo.add_conditional_edges("revisore", instrada_dopo_revisore, {"agente": "agente", "fine": END})
    grafo.add_edge("limite", END)

    return grafo.compile()
