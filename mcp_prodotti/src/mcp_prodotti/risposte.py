"""Struttura comune delle risposte (docs/contratti/prodotti.md, "Struttura comune")."""

from typing import Any

AVVISO = "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta."


def ok(dati: dict[str, Any]) -> dict[str, Any]:
    """Risposta riuscita; l'avviso sull'etichetta lo aggiunge sempre il codice, non il modello."""
    return {"esito": "ok", "dati": {**dati, "avviso": AVVISO}}


def errore(codice: str, messaggio: str, dettagli: dict[str, Any] | None = None) -> dict[str, Any]:
    """Risposta di errore. `codice` è stabile (lo legge il codice), `messaggio` è per le persone."""
    contenuto: dict[str, Any] = {"codice": codice, "messaggio": messaggio}
    if dettagli:
        contenuto["dettagli"] = dettagli
    return {"esito": "errore", "errore": contenuto}
