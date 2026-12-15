"""Registro del turno: ciò che il codice raccoglie durante una richiesta, fuori dallo stato del grafo.

Gli involucri degli strumenti ci scrivono la traccia e i passaggi di cerca_linee_guida; dopo il
grafo il servizio lo legge per costruire `strumenti` e `fonti` della risposta. Stando fuori dallo
stato, traccia e passaggi restano disponibili anche se il grafo si ferma al limite o per un errore
(docs/agente/specifica-grafo.md, punto 2).
"""

from dataclasses import dataclass, field
from typing import Any

from agente.modelli import ChiamataStrumento


@dataclass
class Registro:
    traccia: list[ChiamataStrumento] = field(default_factory=list)
    # numero citabile [n] -> passaggio restituito da cerca_linee_guida in questo turno
    passaggi: dict[int, dict[str, Any]] = field(default_factory=dict)
    # id stabile del passaggio (contratto ricerca.md) -> numero, per riconoscere i doppioni
    numeri_per_id: dict[str, int] = field(default_factory=dict)
    # server MCP che non hanno risposto all'elenco degli strumenti all'inizio del turno
    server_non_disponibili: list[str] = field(default_factory=list)
