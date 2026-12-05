"""Numerazione dei passaggi e verifica delle citazioni (consegna 1.1.5, contratto messaggi.md).

Il modello vede i passaggi di cerca_linee_guida con un campo `numero` e li cita come [n].
Dopo il grafo il codice controlla ogni [n]: se corrisponde a un passaggio di questo turno diventa
una fonte, altrimenti viene tolto dal testo e riportato in `citazioni_scartate`. Il modello non può
quindi citare fonti che la ricerca non ha restituito.
"""

import copy
import re
from typing import Any

from agente.modelli import Fonte
from agente.registro import Registro

LUNGHEZZA_ESTRATTO = 200

# [3] oppure [1, 2]; il gruppo 1 è lo spazio prima della parentesi, tolto se la citazione sparisce.
# Solo numeri di 1-3 cifre: in un turno i passaggi sono al massimo qualche decina, mentre un numero
# più lungo tra parentesi (per esempio un codice a barre [8076809513388], scritto così dal modello
# nelle prove del 2/12) non è una citazione e resta nel testo invariato.
_CITAZIONE = re.compile(r"(\s*)\[(\d{1,3}(?:\s*,\s*\d{1,3})*)\]")


def numera_passaggi(registro: Registro, risultato: dict[str, Any]) -> dict[str, Any]:
    """Copia di un risultato `ok` di cerca_linee_guida con `numero` in ogni passaggio.

    I numeri partono da 1 e sono unici nel turno; un passaggio già visto (stesso `id`) riceve
    lo stesso numero. Il risultato originale non cambia: va intatto nella traccia.
    """
    numerato = copy.deepcopy(risultato)
    for passaggio in numerato["dati"]["passaggi"]:
        numero = registro.numeri_per_id.get(passaggio["id"])
        if numero is None:
            numero = len(registro.passaggi) + 1
            registro.numeri_per_id[passaggio["id"]] = numero
            registro.passaggi[numero] = passaggio
        passaggio["numero"] = numero
    return numerato


def _estratto(testo: str) -> str:
    if len(testo) <= LUNGHEZZA_ESTRATTO:
        return testo
    taglio = testo[: LUNGHEZZA_ESTRATTO + 1]
    # Se il carattere dopo il limite è uno spazio, il taglio cade già tra due parole.
    taglio = taglio[:-1] if taglio[-1] == " " else taglio.rsplit(" ", 1)[0]
    return taglio.rstrip() + "…"


def _fonte(numero: int, passaggio: dict[str, Any]) -> Fonte:
    return Fonte(
        numero=numero,
        documento=passaggio["documento"],
        direttiva=passaggio.get("titolo_direttiva"),
        sezione=passaggio["sezione"],
        pagina=passaggio.get("pagina"),
        url=passaggio.get("url"),
        estratto=_estratto(passaggio["testo"]),
    )


def applica_citazioni(testo: str, registro: Registro) -> tuple[str, list[Fonte], list[int]]:
    """Restituisce testo ripulito, fonti citate (in ordine di numero) e citazioni scartate."""
    citati: set[int] = set()
    scartate: list[int] = []

    def sostituisci(corrispondenza: re.Match) -> str:
        spazio, elenco = corrispondenza.groups()
        validi = []
        for numero in (int(n) for n in elenco.split(",")):
            if numero in registro.passaggi:
                validi.append(numero)
                citati.add(numero)
            elif numero not in scartate:
                scartate.append(numero)
        if not validi:
            return ""
        return f"{spazio}[{', '.join(str(n) for n in validi)}]"

    testo_pulito = _CITAZIONE.sub(sostituisci, testo)
    fonti = [_fonte(n, registro.passaggi[n]) for n in sorted(citati)]
    return testo_pulito, fonti, scartate
