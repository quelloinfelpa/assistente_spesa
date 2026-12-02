"""Stato del grafo: vive solo durante un turno (docs/agente/specifica-grafo.md, punto 2).

Ogni nodo riceve lo stato e restituisce solo i campi che cambia. `messaggi` usa il riduttore
`add_messages`: i messaggi restituiti da un nodo si aggiungono a quelli esistenti invece di
sostituirli. Gli altri campi vengono sovrascritti.

Traccia degli strumenti e passaggi di cerca_linee_guida non stanno qui ma nel `Registro`,
così restano disponibili anche se il grafo si ferma per un errore.
"""

from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class Stato(TypedDict, total=False):
    # Ingresso: cronologia della conversazione (dall'interfaccia) e messaggio nuovo.
    cronologia: list[BaseMessage]
    domanda: str
    # Eventuale riassunto, ultimi messaggi, domanda; poi risposte del modello e risultati degli strumenti.
    messaggi: Annotated[list[BaseMessage], add_messages]
    # Uscita del router.
    ambito: str
    motivo_ambito: str
    # Chiamate al nodo agente: è il contatore del limite di iterazioni.
    iterazioni: int
    # Rimandi del revisore e motivo del rimando in corso (assente o None quando non c'è).
    rimandi: int
    motivo_revisione: str | None
    # Testo finale scritto dai nodi rifiuto e limite; negli altri casi vale l'ultima risposta dell'agente.
    risposta: str
    limite_raggiunto: bool
