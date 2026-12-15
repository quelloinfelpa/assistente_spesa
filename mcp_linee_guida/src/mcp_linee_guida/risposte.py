"""Struttura comune delle risposte (docs/contratti/ricerca.md, "Struttura comune").

Come in mcp_prodotti, ma senza il campo `avviso`: il contratto di ricerca non lo prevede.
"""

from typing import Any


def ok(dati: dict[str, Any]) -> dict[str, Any]:
    """Risposta riuscita."""
    return {"esito": "ok", "dati": dati}


def errore(codice: str, messaggio: str, dettagli: dict[str, Any] | None = None) -> dict[str, Any]:
    """Risposta di errore. `codice` è stabile (lo legge il codice), `messaggio` è per le persone."""
    contenuto: dict[str, Any] = {"codice": codice, "messaggio": messaggio}
    if dettagli is not None:
        contenuto["dettagli"] = dettagli
    return {"esito": "errore", "errore": contenuto}
