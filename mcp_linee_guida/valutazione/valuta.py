"""Taratura di soglia e margine di `cerca_linee_guida` (specifica §3.5, piano compito 4.2).

Interroga l'indice già costruito (alias `linee_guida` in Qdrant) con le domande di `domande.jsonl`, con lo stesso
modello di embedding del server, e scrive `docs/mcp_linee_guida/taratura.md`:

- hit@1 e hit@5 sulle domande con risposta: una delle sezioni attese è il primo risultato / tra i primi 5;
- `SOGLIA_ASSOLUTA`: a metà tra il miglior punteggio più alto delle domande fuori tema e il più basso delle domande
  con risposta (a due decimali). La soglia deve fermare le domande che non c'entrano; quelle vicine al tema senza
  risposta non si separano col punteggio e le riconosce l'agente (specifica §3.5). Stare a metà, invece che a ridosso
  della domanda di prova peggiore, evita di adattare il valore alle sole domande di questo file;
- `MARGINE_RELATIVO`: il più piccolo (a due decimali) che non toglie mai la prima sezione attesa tra i primi 5,
  più un centesimo di scorta per lo stesso motivo;
- come cambierebbero gli esiti con altre soglie, e l'esito che il server darebbe a ogni domanda.

Non si confrontano dimensioni diverse dei frammenti: la dimensione resta 400 token (scelta di Michele, 11/12,
motivata nella specifica §3.3). Uso, dalla cartella `mcp_linee_guida/`, con Qdrant raggiungibile e l'indice pronto:

    QDRANT_URL=http://localhost:6333 uv run python valutazione/valuta.py
"""

import argparse
import json
import math
import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
FILE_DOMANDE = CARTELLA / "domande.jsonl"
FILE_RAPPORTO = CARTELLA.parents[1] / "docs" / "mcp_linee_guida" / "taratura.md"

SCORTA_MARGINE = 0.01
FUORI_TEMA = "fuori tema"
LIMITE_RICERCA = 10  # candidati letti per domanda (k massimo del contratto)
K = 5  # k predefinito di cerca_linee_guida


@dataclass(frozen=True)
class Domanda:
    domanda: str
    direttiva: str | None
    sezioni_attese: tuple[str, ...]  # "lg: <sezione>" o "dossier: <sezione>"
    senza_risposta: bool
    tema: str


@dataclass
class Esito:
    domanda: Domanda
    punteggi: list[float]  # dei candidati, in ordine decrescente
    chiavi: list[str]  # "lg: sezione" / "dossier: sezione" dei candidati, stesso ordine
    pagine: list[int | None] = field(default_factory=list)

    @property
    def migliore(self) -> float:
        return self.punteggi[0] if self.punteggi else 0.0

    def posizione_attesa(self) -> int | None:
        """Posizione (da 1) della prima sezione attesa tra i candidati, se c'è."""
        for i, chiave in enumerate(self.chiavi, start=1):
            if chiave in self.domanda.sezioni_attese:
                return i
        return None


def carica_domande(percorso: Path = FILE_DOMANDE) -> list[Domanda]:
    domande = []
    for riga in percorso.read_text(encoding="utf-8").splitlines():
        if riga.strip():
            d = json.loads(riga)
            domande.append(
                Domanda(d["domanda"], d["direttiva"], tuple(d["sezioni_attese"]), d["senza_risposta"], d["tema"])
            )
    return domande


def soglia_assoluta(migliori_fuori_tema: list[float], migliori_con_risposta: list[float]) -> float:
    """Punto medio, arrotondato al centesimo, tra il fuori tema più alto e la risposta più bassa."""
    alto_fuori_tema, basso_con_risposta = max(migliori_fuori_tema), min(migliori_con_risposta)
    if alto_fuori_tema >= basso_con_risposta:
        raise ValueError("Le domande fuori tema superano quelle con risposta: nessuna soglia le separa.")
    return math.floor((alto_fuori_tema + basso_con_risposta) / 2 * 100 + 0.5) / 100


def margine_relativo(distanze: list[float], scorta: float = SCORTA_MARGINE) -> float:
    """Il più piccolo margine a due decimali che non toglie nessuna delle distanze, più la scorta."""
    return round(math.ceil(max(distanze, default=0.0) * 100 - 1e-9) / 100 + scorta, 2)


def esito_server(esito: Esito, soglia: float, margine: float, k: int = K) -> list[int]:
    """Posizioni dei candidati che il server restituirebbe (stessa regola di `ricerca._filtra`)."""
    if not esito.punteggi:
        return []
    migliore = esito.punteggi[0]
    tenuti = [i for i, p in enumerate(esito.punteggi, start=1) if p >= soglia - 1e-9 and migliore - p <= margine + 1e-9]
    return tenuti[:k]


def _chiave(payload: dict) -> str:
    from mcp_linee_guida.direttive import DOCUMENTO_DOSSIER

    documento = "dossier" if payload.get("documento") == DOCUMENTO_DOSSIER else "lg"
    return f"{documento}: {payload.get('sezione')}"


def misura(domande: list[Domanda], qdrant_url: str) -> list[Esito]:
    from qdrant_client import QdrantClient

    from mcp_linee_guida.embedding import DIMENSIONI, Embedding
    from mcp_linee_guida.indice import ALIAS, Indice

    client = QdrantClient(url=qdrant_url, timeout=60)
    esistenti = set()
    offset = None
    while True:
        punti, offset = client.scroll(ALIAS, limit=256, offset=offset, with_payload=["documento", "sezione"])
        esistenti.update(_chiave(p.payload or {}) for p in punti)
        if offset is None:
            break
    mancanti = [(d.domanda, s) for d in domande for s in d.sezioni_attese if s not in esistenti]
    if mancanti:
        raise SystemExit("Sezioni attese che non esistono nell'indice:\n" + "\n".join(f"  {d}: {s}" for d, s in mancanti))

    indice = Indice(client, Embedding.carica(), impronta="", dimensioni=DIMENSIONI)
    esiti = []
    for d in domande:
        candidati = indice.cerca(d.domanda, d.direttiva, LIMITE_RICERCA)
        esiti.append(
            Esito(
                d,
                [c.punteggio for c in candidati],
                [_chiave(c.passaggio) for c in candidati],
                [c.passaggio.get("pagina") for c in candidati],
            )
        )
    return esiti


def _passaggi(n: int) -> str:
    return "1 passaggio" if n == 1 else f"{n} passaggi"


def _num(x: float) -> str:
    return f"{x:.3f}".replace(".", ",")


def _num2(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def rapporto(esiti: list[Esito]) -> str:
    con = [e for e in esiti if not e.domanda.senza_risposta]
    senza = [e for e in esiti if e.domanda.senza_risposta]
    hit1 = sum(e.posizione_attesa() == 1 for e in con)
    hit5 = sum((e.posizione_attesa() or 99) <= K for e in con)
    fuori = [e for e in senza if e.domanda.tema == FUORI_TEMA]
    vicine = [e for e in senza if e.domanda.tema != FUORI_TEMA]
    soglia = soglia_assoluta([e.migliore for e in fuori], [e.migliore for e in con])
    distanze = [e.migliore - e.punteggi[e.posizione_attesa() - 1] for e in con if (e.posizione_attesa() or 99) <= K]
    margine = margine_relativo(distanze)
    sopra = [e for e in senza if e.migliore >= soglia - 1e-9]
    perse = [e for e in con if e.migliore < soglia - 1e-9]

    def passano(gruppo: list[Esito], s: float) -> int:
        return sum(e.migliore >= s - 1e-9 for e in gruppo)

    righe = [
        "# Taratura di `cerca_linee_guida`",
        "",
        f"Generato da `mcp_linee_guida/valutazione/valuta.py` il {date.today():%d/%m/%Y} sull'indice da 400 token "
        f"(EmbeddingGemma 2, Qdrant), con le domande di `mcp_linee_guida/valutazione/domande.jsonl`. "
        "Regola e criteri nella specifica, §3.5. Non rigenerare a mano: rilanciare lo script.",
        "",
        "## Valori proposti",
        "",
        "| Valore | Proposto | Criterio |",
        "|---|---|---|",
        f"| `SOGLIA_ASSOLUTA` | **{_num2(soglia)}** | a metà tra la domanda fuori tema più alta "
        f"({_num(max(e.migliore for e in fuori))}) e la domanda con risposta più bassa "
        f"({_num(min(e.migliore for e in con))}) |",
        f"| `MARGINE_RELATIVO` | **{_num2(margine)}** | il più piccolo che non toglie mai la prima sezione attesa "
        f"tra i primi {K} ({_num2(margine - SCORTA_MARGINE)}), più {_num2(SCORTA_MARGINE)} di scorta |",
        "",
        "## Riepilogo",
        "",
        "| Misura | Valore |",
        "|---|---|",
        f"| Domande con risposta | {len(con)} |",
        f"| Domande senza risposta (fuori tema / vicine al tema) | {len(senza)} "
        f"({sum(e.domanda.tema == 'fuori tema' for e in senza)} / {sum(e.domanda.tema != 'fuori tema' for e in senza)}) |",
        f"| hit@1 (sezione attesa al primo posto) | {hit1}/{len(con)} ({hit1 / len(con):.0%}) |".replace("%", " %"),
        f"| hit@5 (sezione attesa tra i primi 5) | {hit5}/{len(con)} ({hit5 / len(con):.0%}) |".replace("%", " %"),
        f"| Miglior punteggio, domande con risposta (min – mediana – max) | {_num(min(e.migliore for e in con))} – "
        f"{_num(sorted(e.migliore for e in con)[len(con) // 2])} – {_num(max(e.migliore for e in con))} |",
        f"| Miglior punteggio, domande senza risposta (min – mediana – max) | {_num(min(e.migliore for e in senza))} – "
        f"{_num(sorted(e.migliore for e in senza)[len(senza) // 2])} – {_num(max(e.migliore for e in senza))} |",
        f"| Domande con risposta perse dalla soglia | {len(perse)} |",
        f"| Domande senza risposta che superano la soglia | {len(sopra)}/{len(senza)} "
        f"(fuori tema {passano(fuori, soglia)}, vicine al tema {passano(vicine, soglia)}) |",
        "",
        "## Che cosa cambierebbe con altre soglie",
        "",
        "Domande che superano la soglia (il loro miglior risultato arriva all'agente). Per quelle con risposta conviene "
        "il numero più alto, per le altre il più basso.",
        "",
        f"| Soglia | Con risposta ({len(con)}) | Vicine al tema senza risposta ({len(vicine)}) | "
        f"Fuori tema ({len(fuori)}) |",
        "|---|---|---|---|",
        *[
            f"| {_num2(s)}{' (scelta)' if abs(s - soglia) < 1e-9 else ''} | {passano(con, s)} | "
            f"{passano(vicine, s)} | {passano(fuori, s)} |"
            for s in sorted({0.60, 0.65, 0.69, 0.70, 0.73, 0.75, 0.79, soglia})
        ],
        "",
        "## Domande con risposta",
        "",
        "Posizione: dove compare la prima sezione attesa tra i 10 candidati (— se non compare). "
        "Passaggi: quanti ne restituirebbe il server con i valori proposti (k = 5).",
        "",
        "| Domanda | Filtro | Migliore | Primo risultato | Posizione attesa | Passaggi |",
        "|---|---|---|---|---|---|",
    ]
    for e in con:
        pos = e.posizione_attesa()
        restituiti = esito_server(e, soglia, margine)
        righe.append(
            f"| {e.domanda.domanda} | {e.domanda.direttiva or '—'} | {_num(e.migliore)} | "
            f"{e.chiavi[0] if e.chiavi else '—'} (p. {e.pagine[0] if e.pagine else '—'}) | {pos or '—'} | "
            f"{len(restituiti) or 'nessun_risultato'} |"
        )
    righe += [
        "",
        "## Domande senza risposta",
        "",
        "| Domanda | Tipo | Migliore | Primo risultato | Esito con i valori proposti |",
        "|---|---|---|---|---|",
    ]
    for e in senza:
        restituiti = esito_server(e, soglia, margine)
        righe.append(
            f"| {e.domanda.domanda} | {e.domanda.tema} | {_num(e.migliore)} | {e.chiavi[0] if e.chiavi else '—'} | "
            f"{_passaggi(len(restituiti)) if restituiti else '`nessun_risultato`'} |"
        )
    return "\n".join(righe) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--qdrant-url", default=os.environ.get("QDRANT_URL", "http://localhost:6333"))
    parser.add_argument("--uscita", type=Path, default=FILE_RAPPORTO)
    argomenti = parser.parse_args()
    esiti = misura(carica_domande(), argomenti.qdrant_url)
    argomenti.uscita.write_bytes(rapporto(esiti).encode("utf-8"))
    print(f"Scritto {argomenti.uscita}")


if __name__ == "__main__":
    main()
