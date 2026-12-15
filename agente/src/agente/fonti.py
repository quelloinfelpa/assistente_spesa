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

# Nomi di strumenti e codici di esito/errore che il modello a volte scrive tra parentesi quadre come
# se fossero citazioni (prove con LM Studio: [nessun_risultato] il 2/12, [verifica_allergeni] il 5/12).
# Non sono fonti: si tolgono dal testo con lo spazio che li precede. Elenco chiuso, preso dai
# contratti: i nomi degli strumenti sono fissati dalla consegna; i codici vengono da prodotti.md e
# ricerca.md (errori e risultati vuoti degli strumenti) e da messaggi.md (strumento_non_disponibile
# nella traccia, codici HTTP dell'agente). Ogni altra parola tra parentesi resta nel testo.
NOMI_NON_CITAZIONI = frozenset({
    # strumenti
    "cerca_linee_guida", "cerca_prodotto", "verifica_allergeni", "confronta_prodotti",
    # prodotti.md
    "parametri_non_validi", "nessun_prodotto", "troppe_corrispondenze", "prodotto_inesistente",
    # ricerca.md
    "direttiva_inesistente", "nessun_risultato", "indice_non_pronto", "errore_interno",
    # messaggi.md
    "strumento_non_disponibile", "richiesta_non_valida", "modello_non_raggiungibile", "tempo_scaduto",
    # esiti di verifica_allergeni (prodotti.md); caso 10 del 5/12: "[tracce]" scritto come citazione
    "presente", "tracce", "assente", "non verificabile",
})

# [verifica_allergeni], [`nessun_risultato`], [non verificabile] oppure [cerca_prodotto, tracce]:
# sono solo candidati, tolti se ogni elemento è in NOMI_NON_CITAZIONI (uno spazio interno è ammesso
# per "non verificabile"; "[verifica allergeni]" resta perché non è nell'elenco).
_NOME = r"`?[a-z_]+(?: [a-z_]+)?`?"
_RIFERIMENTO_NOME = re.compile(rf"(\s*)\[({_NOME}(?:\s*,\s*{_NOME})*)\]")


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


def _togli_nomi(testo: str) -> str:
    """Toglie i riferimenti tra parentesi quadre fatti solo di nomi di strumenti o codici di esito.

    Non finiscono in `citazioni_scartate`: il contratto messaggi.md ne fa un elenco di numeri, e non
    sono tentativi di citare una fonte non recuperata ma etichette copiate dai risultati.
    """

    def sostituisci(corrispondenza: re.Match) -> str:
        nomi = [n.strip().strip("`") for n in corrispondenza.group(2).split(",")]
        if all(n in NOMI_NON_CITAZIONI for n in nomi):
            return ""
        return corrispondenza.group(0)

    return _RIFERIMENTO_NOME.sub(sostituisci, testo)


def togli_citazioni(testo: str) -> str:
    """Toglie dal testo ogni citazione [n] o [n, m], con lo spazio che la precede.

    Serve per le risposte dell'assistente nella cronologia: ogni turno rinumera da 1 i passaggi di
    cerca_linee_guida, quindi un [2] di una risposta vecchia, ripreso dal modello, verrebbe collegato
    al passaggio 2 del turno nuovo, che è un altro. Stessa regola di `_CITAZIONE`: i numeri più
    lunghi di 3 cifre (codici a barre) restano.
    """
    return _CITAZIONE.sub("", testo)


def applica_citazioni(testo: str, registro: Registro) -> tuple[str, list[Fonte], list[int]]:
    """Restituisce testo ripulito, fonti citate (in ordine di numero) e citazioni scartate.

    Prima toglie i nomi di strumenti e i codici di esito tra parentesi quadre, poi verifica le [n].
    """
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

    testo_pulito = _CITAZIONE.sub(sostituisci, _togli_nomi(testo))
    fonti = [_fonte(n, registro.passaggi[n]) for n in sorted(citati)]
    return testo_pulito, fonti, scartate
