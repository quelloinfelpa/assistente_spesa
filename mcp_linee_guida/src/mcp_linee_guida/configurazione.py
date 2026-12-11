"""Configurazione: il corpus (`corpus.toml`, decisione 0013) e le variabili d'ambiente (specifica §6)."""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

# Radice del componente (`mcp_linee_guida/`): il progetto è installato in modo modificabile da `uv sync`,
# sia in locale sia nell'immagine (/app), quindi corpus.toml e dati/ stanno due livelli sopra il pacchetto.
RADICE = Path(__file__).resolve().parents[2]
FILE_CORPUS = RADICE / "corpus.toml"


@dataclass(frozen=True)
class Documento:
    id: str  # "lg" o "dossier": prefisso degli id dei frammenti
    nome: str  # valore di `documento` nel contratto
    file: str  # nome del file in CARTELLA_PDF
    indirizzi: tuple[str, ...]  # in ordine di tentativo
    sha256: str
    scarto_pagina: int  # pagina stampata = pagina del file - scarto
    pagina_inizio: int | None = None  # pagine stampate da estrarre (None = dall'inizio / fino alla fine)
    pagina_fine: int | None = None

    def pagina_stampata(self, pagina_pdf: int) -> int:
        return pagina_pdf - self.scarto_pagina

    def pagina_pdf(self, pagina_stampata: int) -> int:
        return pagina_stampata + self.scarto_pagina


@dataclass(frozen=True)
class Parte:
    """Intervallo del Dossier (pagine stampate, estremi compresi) con la sua direttiva."""

    documento: str
    nome: str
    pagina_inizio: int
    pagina_fine: int
    direttiva: str
    # Per le parti limitate a una sezione: il testo prima di `inizio_dal_titolo` (nella prima pagina)
    # e da `fine_al_titolo` in poi (nell'ultima pagina) non appartiene alla parte (specifica §3.1).
    inizio_dal_titolo: str | None = None
    fine_al_titolo: str | None = None


@dataclass(frozen=True)
class Corpus:
    documenti: tuple[Documento, ...]
    parti: tuple[Parte, ...]

    def documento(self, id_: str) -> Documento:
        return next(d for d in self.documenti if d.id == id_)

    def parte_della_pagina(self, pagina: int, documento: str = "dossier") -> Parte | None:
        return next(
            (p for p in self.parti if p.documento == documento and p.pagina_inizio <= pagina <= p.pagina_fine),
            None,
        )


def carica_corpus(percorso: Path = FILE_CORPUS) -> Corpus:
    with percorso.open("rb") as f:
        dati = tomllib.load(f)
    documenti = tuple(Documento(**{**d, "indirizzi": tuple(d["indirizzi"])}) for d in dati["documenti"])
    parti = tuple(Parte(**p) for p in dati["parti"])
    return Corpus(documenti, parti)


@dataclass(frozen=True)
class Impostazioni:
    host: str
    porta: int
    qdrant_url: str
    soglia_assoluta: float
    margine_relativo: float
    dimensione_frammento: int
    cartella_pdf: Path

    @classmethod
    def da_ambiente(cls) -> "Impostazioni":
        # Soglia e margine dalla taratura dell'11/12 (docs/mcp_linee_guida/taratura.md, specifica §3.5);
        # 400 token: specifica §3.3.
        return cls(
            host=os.environ.get("MCP_LINEE_GUIDA_HOST", "127.0.0.1"),
            porta=int(os.environ.get("MCP_LINEE_GUIDA_PORT", "8002")),
            qdrant_url=os.environ.get("QDRANT_URL", "http://qdrant:6333"),
            soglia_assoluta=float(os.environ.get("SOGLIA_ASSOLUTA", "0.69")),
            margine_relativo=float(os.environ.get("MARGINE_RELATIVO", "0.05")),
            dimensione_frammento=int(os.environ.get("DIMENSIONE_FRAMMENTO", "400")),
            cartella_pdf=Path(os.environ.get("CARTELLA_PDF", RADICE / "dati")),
        )
