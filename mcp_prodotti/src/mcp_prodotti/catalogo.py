"""Catalogo locale (decisione del catalogo, punto 5): `data/catalogo.json` scritto da `costruisci`.

Il percorso si può cambiare con MCP_PRODOTTI_CATALOGO (i test puntano al catalogo finto). Il file si
legge alla prima richiesta e resta in memoria; se manca o non è valido ogni strumento risponde
`errore_interno`, senza far cadere il server, e il file viene cercato di nuovo alla richiesta dopo.
"""

import json
import os
from dataclasses import dataclass
from functools import cache, cached_property
from pathlib import Path
from typing import Any

# mcp_prodotti/data/catalogo.json, sia in sviluppo sia nell'immagine (/app/data/catalogo.json).
PREDEFINITO = Path(__file__).resolve().parents[2] / "data" / "catalogo.json"


class ErroreCatalogo(Exception):
    """Catalogo mancante o non valido."""


@dataclass(frozen=True)
class Catalogo:
    prodotti: tuple[dict[str, Any], ...]  # nell'ordine del file (popolarità, poi categoria)

    @cached_property
    def per_codice(self) -> dict[str, dict[str, Any]]:
        return {p["code"]: p for p in self.prodotti}

    @cached_property
    def categorie(self) -> list[str]:
        return sorted({p["categoria"] for p in self.prodotti if p.get("categoria")})


@cache
def _carica(percorso: str) -> Catalogo:
    try:
        contenuto = json.loads(Path(percorso).read_text(encoding="utf-8"))
    except (OSError, ValueError) as errore:
        raise ErroreCatalogo(f"catalogo non leggibile ({percorso}): {errore}") from errore
    prodotti = contenuto.get("prodotti") if isinstance(contenuto, dict) else None
    if not isinstance(prodotti, list) or not all(isinstance(p, dict) and isinstance(p.get("code"), str) for p in prodotti):
        raise ErroreCatalogo(f"catalogo non valido ({percorso}): manca l'elenco 'prodotti' con i codici")
    return Catalogo(tuple(prodotti))


def attivo() -> Catalogo:
    """Il catalogo indicato da MCP_PRODOTTI_CATALOGO (o quello predefinito). Solleva ErroreCatalogo."""
    return _carica(os.environ.get("MCP_PRODOTTI_CATALOGO", str(PREDEFINITO)))
