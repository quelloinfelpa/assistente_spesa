"""Le direttive e i documenti nel codice devono coincidere con il contratto docs/contratti/ricerca.md.

Il test legge le tabelle del contratto: se qualcuno cambia il contratto senza il codice (o viceversa),
fallisce qui invece che in integrazione.
"""

import re
from pathlib import Path

from mcp_linee_guida.direttive import DIRETTIVE, DOCUMENTO_DOSSIER, DOCUMENTO_LINEE_GUIDA

CONTRATTO = Path(__file__).parents[2] / "docs" / "contratti" / "ricerca.md"


def righe_tabella(titolo: str) -> list[list[str]]:
    """Celle delle righe della prima tabella sotto il titolo `## <titolo>`, senza intestazione."""
    testo = CONTRATTO.read_text(encoding="utf-8")
    sezione = testo.split(f"## {titolo}\n", 1)[1].split("\n## ", 1)[0]
    righe = [r for r in sezione.splitlines() if r.startswith("|")]
    return [[c.strip() for c in r.strip("|").split("|")] for r in righe[2:]]


def senza_backtick(cella: str) -> str:
    return re.fullmatch(r"`(.*)`", cella).group(1)


def test_direttive_uguali_al_contratto():
    attese = [(senza_backtick(id_), int(numero), titolo) for id_, numero, titolo in righe_tabella("Direttive")]
    assert len(attese) == 13
    nel_codice = [(id_, d.numero, d.titolo) for id_, d in DIRETTIVE.items()]
    assert nel_codice == attese


def test_documenti_uguali_al_contratto():
    attesi = [senza_backtick(riga[0]) for riga in righe_tabella("Corpus")]
    assert attesi == [DOCUMENTO_LINEE_GUIDA, DOCUMENTO_DOSSIER]
