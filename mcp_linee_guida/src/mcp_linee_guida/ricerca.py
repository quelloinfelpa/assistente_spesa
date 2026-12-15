"""Logica di `cerca_linee_guida`, indipendente da dove arrivano i candidati (docs/contratti/ricerca.md).

Qui stanno validazione dei parametri, soglia di pertinenza, margine relativo e forma del risultato.
Il "motore" fornisce soltanto i candidati con il loro punteggio: nei test è `motore_fisso`,
nel server è Qdrant (`indice`, `avvio`). Così la regola di ricerca (specifica §3.5) si scrive e si prova una volta sola.
"""

import logging
from dataclasses import dataclass
from typing import Any, Protocol

from mcp_linee_guida.direttive import DIRETTIVE, normalizza_direttiva
from mcp_linee_guida.risposte import errore, ok

logger = logging.getLogger(__name__)

LUNGHEZZA_MASSIMA_QUERY = 500
K_MINIMO, K_MASSIMO, K_PREDEFINITO = 1, 10, 5

# Campi di ogni passaggio restituito, nell'ordine dell'esempio del contratto. Il motore può
# fornire campi interni in più (percorso_sezione, ordine, ...): non escono dal server.
CAMPI_PASSAGGIO = ("id", "testo", "documento", "direttiva", "titolo_direttiva", "sezione", "pagina", "punteggio", "url")

# Tolleranza per gli arrotondamenti in virgola mobile nel confronto con il margine
# (0,80 - 0,70 vale 0,10000000000000009).
_EPSILON = 1e-9


@dataclass(frozen=True)
class Candidato:
    punteggio: float
    passaggio: dict[str, Any]  # i campi del contratto tranne `punteggio`, più eventuali campi interni


class Motore(Protocol):
    def pronto(self) -> bool:
        """Vero quando l'indice è utilizzabile (falso durante l'indicizzazione del primo avvio)."""
        ...

    def cerca(self, query: str, direttiva: str | None, limite: int) -> list[Candidato]:
        """I migliori `limite` candidati per la query, filtrati per direttiva se indicata."""
        ...


@dataclass(frozen=True)
class Soglie:
    assoluta: float  # punteggio minimo di un passaggio
    margine: float  # differenza massima di punteggio dal migliore


def _valida(query: str, direttiva: str | None, k: int) -> dict[str, Any] | None:
    """Errore del contratto se i parametri non vanno bene, altrimenti None."""
    if not query.strip():
        return errore("parametri_non_validi", "La query è vuota: indicare una domanda o un argomento.")
    if len(query) > LUNGHEZZA_MASSIMA_QUERY:
        return errore(
            "parametri_non_validi",
            f"La query supera {LUNGHEZZA_MASSIMA_QUERY} caratteri ({len(query)}): riformularla più breve.",
        )
    if isinstance(k, bool) or not K_MINIMO <= k <= K_MASSIMO:
        return errore("parametri_non_validi", f"k deve essere un intero da {K_MINIMO} a {K_MASSIMO} (ricevuto {k}).")
    if direttiva is not None and direttiva not in DIRETTIVE:
        return errore(
            "direttiva_inesistente",
            f"La direttiva '{direttiva}' non esiste: usare uno degli identificatori in direttive_valide.",
            {"direttive_valide": list(DIRETTIVE)},
        )
    return None


def _filtra(candidati: list[Candidato], soglie: Soglie, k: int) -> list[Candidato]:
    """Regola della specifica §3.5: soglia assoluta, poi margine dal migliore, al massimo k."""
    ordinati = sorted(candidati, key=lambda c: c.punteggio, reverse=True)
    if not ordinati:
        return []
    migliore = ordinati[0].punteggio
    tenuti = [
        c
        for c in ordinati
        if c.punteggio >= soglie.assoluta - _EPSILON and migliore - c.punteggio <= soglie.margine + _EPSILON
    ]
    return tenuti[:k]


def _formatta(candidato: Candidato) -> dict[str, Any]:
    dati = {**candidato.passaggio, "punteggio": round(candidato.punteggio, 4)}
    return {campo: dati.get(campo) for campo in CAMPI_PASSAGGIO}


def cerca_linee_guida(
    motore: Motore,
    soglie: Soglie,
    query: str,
    direttiva: str | None = None,
    k: int | None = None,
) -> dict[str, Any]:
    """Esegue `cerca_linee_guida` e restituisce il JSON del contratto (mai un'eccezione)."""
    k = K_PREDEFINITO if k is None else k
    direttiva = normalizza_direttiva(direttiva)
    if (problema := _valida(query, direttiva, k)) is not None:
        return problema

    try:
        if not motore.pronto():
            return errore(
                "indice_non_pronto",
                "L'indicizzazione dei documenti è in corso: riprovare tra qualche minuto.",
            )
        candidati = motore.cerca(query.strip(), direttiva, k)
    except Exception:
        logger.exception("Errore del motore di ricerca")
        return errore("errore_interno", "Errore interno del server linee guida: riprovare più tardi.")

    tenuti = _filtra(candidati, soglie, k)
    if not tenuti:
        migliore = max((c.punteggio for c in candidati), default=None)
        ambito = f" nella direttiva '{direttiva}'" if direttiva else ""
        return errore(
            "nessun_risultato",
            f"Nessun passaggio pertinente per '{query.strip()}'{ambito}.",
            {"direttiva": direttiva, "miglior_punteggio": None if migliore is None else round(migliore, 4)},
        )
    return ok({"direttiva": direttiva, "passaggi": [_formatta(c) for c in tenuti]})
