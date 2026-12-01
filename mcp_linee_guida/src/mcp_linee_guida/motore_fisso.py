"""PROVVISORIO: motore con passaggi fissi per lo scheletro.

Quattro passaggi inventati, già nel formato del contratto, per permettere a agente e interfaccia
di integrare `cerca_linee_guida` prima che esista l'indice vero. Testi, sezioni e pagine NON sono
estratti dai documenti CREA (il testo inizia con "[PASSAGGIO DI PROVA]"). Dalla fase 3 il server
usa il motore Qdrant e questo modulo resta solo per i test.

Punteggio fittizio e deterministico: la frazione delle parole della query (di almeno 4 lettere)
presenti nel testo del passaggio. Una query senza parole in comune (es. "tiramisù") ottiene 0 e
produce `nessun_risultato` con le soglie provvisorie del server.
"""

import re
from typing import Any

from mcp_linee_guida.direttive import DIRETTIVE, DOCUMENTO_DOSSIER, DOCUMENTO_LINEE_GUIDA
from mcp_linee_guida.ricerca import Candidato

URL_LINEE_GUIDA = (
    "https://www.crea.gov.it/documents/59764/0/LINEE-GUIDA+DEFINITIVO+%281%29.pdf/3c13ff3d-74dc-88d7-0985-4678aec18537"
)
URL_DOSSIER = "https://www.epicentro.iss.it/alimentazione/pdf/Dossier-Scientifico-Linee-Guida-2018.pdf"


def _passaggio(id_: str, documento: str, direttiva: str, sezione: str, pagina: int, testo: str) -> dict[str, Any]:
    # Nelle Linee guida la pagina del file PDF è la pagina stampata + 1; nel Dossier coincidono (specifica §3.1).
    if documento == DOCUMENTO_LINEE_GUIDA:
        url = f"{URL_LINEE_GUIDA}#page={pagina + 1}"
    else:
        url = f"{URL_DOSSIER}#page={pagina}"
    return {
        "id": id_,
        "testo": f"[PASSAGGIO DI PROVA] {testo}",
        "documento": documento,
        "direttiva": direttiva,
        "titolo_direttiva": DIRETTIVE[direttiva].titolo,
        "sezione": sezione,
        "pagina": pagina,
        "url": url,
    }


PASSAGGI: list[dict[str, Any]] = [
    _passaggio(
        "lg-p0187-02",
        DOCUMENTO_LINEE_GUIDA,
        "zuccheri",
        "Come comportarsi",
        187,
        "Testo finto dello scheletro, non tratto dal documento. Parla di zuccheri, dolci e bevande "
        "zuccherate: limitarne il consumo e leggere l'etichetta dei prodotti confezionati.",
    ),
    _passaggio(
        "lg-p0203-01",
        DOCUMENTO_LINEE_GUIDA,
        "sale",
        "Come comportarsi",
        203,
        "Testo finto dello scheletro, non tratto dal documento. Parla di quanto sale consumare al giorno "
        "e del sale nascosto in pane, salumi, formaggi e snack confezionati.",
    ),
    _passaggio(
        "lg-p0098-01",
        DOCUMENTO_LINEE_GUIDA,
        "grassi",
        "Quali grassi scegliere",
        98,
        "Testo finto dello scheletro, non tratto dal documento. Parla di grassi saturi e insaturi, "
        "olio extravergine di oliva e burro.",
    ),
    _passaggio(
        "dossier-p0863-01",
        DOCUMENTO_DOSSIER,
        "zuccheri",
        "1.2.3 Zuccheri liberi",
        863,
        "Testo finto dello scheletro, non tratto dal documento. Parla della definizione di zuccheri "
        "liberi e della differenza con gli zuccheri totali.",
    ),
]

_PAROLA = re.compile(r"\w+")


def _parole(testo: str) -> set[str]:
    return {p for p in _PAROLA.findall(testo.lower()) if len(p) >= 4}


class MotoreFisso:
    """Rispetta il protocollo `Motore` di `ricerca.py`."""

    def pronto(self) -> bool:
        return True

    def cerca(self, query: str, direttiva: str | None, limite: int) -> list[Candidato]:
        parole_query = _parole(query)
        candidati = []
        for passaggio in PASSAGGI:
            if direttiva is not None and passaggio["direttiva"] != direttiva:
                continue
            comuni = parole_query & _parole(passaggio["testo"])
            punteggio = len(comuni) / len(parole_query) if parole_query else 0.0
            candidati.append(Candidato(punteggio, passaggio))
        candidati.sort(key=lambda c: c.punteggio, reverse=True)
        return candidati[:limite]
