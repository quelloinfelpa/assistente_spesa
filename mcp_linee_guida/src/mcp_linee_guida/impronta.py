"""Impronta della configurazione dell'indice (decisione 0013, specifica §3.4).

È lo SHA-256 di un JSON canonico (chiavi ordinate) con tutto ciò che cambia i frammenti o i vettori:
- impronte SHA-256 dei PDF e intervalli di pagine (documenti e parti del Dossier);
- parametri di chunking (`DIMENSIONE_FRAMMENTO` e le costanti di `frammenta`);
- nome, revisione e dimensioni del modello di embedding;
- il codice di `estrai.py` e `frammenta.py`: le regole di estrazione e di chunking stanno lì, e un
  numero di versione da aumentare a mano si dimentica; il prezzo è che anche una modifica solo
  estetica di quei due file fa reindicizzare.

Non ci sono soglia e margine: si applicano dopo la ricerca e cambiarli non richiede di reindicizzare.
Gli indirizzi dei PDF non ci sono: il contenuto è garantito dall'impronta del file.
"""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from mcp_linee_guida import embedding, frammenta
from mcp_linee_guida.configurazione import Corpus

_SORGENTI = tuple(Path(__file__).with_name(nome) for nome in ("estrai.py", "frammenta.py"))


def _impronta_codice(sorgenti: tuple[Path, ...]) -> str:
    h = hashlib.sha256()
    for percorso in sorgenti:
        # fine riga normalizzati: lo stesso codice dà la stessa impronta su Windows e su Linux
        h.update(percorso.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def configurazione_indice(corpus: Corpus, dimensione: int, sorgenti: tuple[Path, ...] = _SORGENTI) -> dict:
    return {
        "documenti": [
            {k: v for k, v in asdict(d).items() if k not in ("indirizzi", "nome")} for d in corpus.documenti
        ],
        "parti": [asdict(p) for p in corpus.parti],
        "chunking": {
            "dimensione": dimensione,
            "minimo": frammenta.MINIMO,
            "sovrapposizione": frammenta.SOVRAPPOSIZIONE,
            "rapporto_massimo": frammenta.RAPPORTO_MASSIMO,
        },
        "modello": {"nome": embedding.MODELLO, "revisione": embedding.REVISIONE, "dimensioni": embedding.DIMENSIONI},
        "codice": _impronta_codice(sorgenti),
    }


def impronta(corpus: Corpus, dimensione: int, sorgenti: tuple[Path, ...] = _SORGENTI) -> str:
    testo = json.dumps(configurazione_indice(corpus, dimensione, sorgenti), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(testo.encode("utf-8")).hexdigest()
