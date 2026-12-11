"""Identificatori delle direttive e nomi dei documenti (docs/contratti/ricerca.md, "Direttive" e "Corpus").

Sono valori del contratto: `tests/test_direttive.py` li confronta con le tabelle del contratto.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Direttiva:
    numero: int
    titolo: str


DOCUMENTO_LINEE_GUIDA = "Linee guida per una sana alimentazione (CREA, 2018)"
DOCUMENTO_DOSSIER = "Linee guida per una sana alimentazione - Dossier scientifico (CREA, 2018)"

# Ordine e numerazione delle Linee guida 2018; il filtro usa gli identificatori, non i numeri,
# perché il Dossier ordina i capitoli in modo diverso.
DIRETTIVE: dict[str, Direttiva] = {
    "peso": Direttiva(1, "Controlla il peso e mantieniti sempre attivo"),
    "frutta_verdura": Direttiva(2, "Più frutta e verdura"),
    "cereali_legumi": Direttiva(3, "Più cereali integrali e legumi"),
    "acqua": Direttiva(4, "Bevi ogni giorno acqua in abbondanza"),
    "grassi": Direttiva(5, "Grassi: scegli quali e limita la quantità"),
    "zuccheri": Direttiva(6, "Zuccheri, dolci e bevande zuccherate: meno è meglio"),
    "sale": Direttiva(7, "Il sale? Meno è meglio"),
    "alcol": Direttiva(8, "Bevande alcoliche: il meno possibile"),
    "varieta": Direttiva(9, "Varia la tua alimentazione: come e perché"),
    "consigli_speciali": Direttiva(10, "Consigli speciali per..."),
    "diete_integratori": Direttiva(11, "Attenti alle diete e all'uso degli integratori senza basi scientifiche"),
    "sicurezza": Direttiva(12, "La sicurezza degli alimenti dipende anche da te"),
    "sostenibilita": Direttiva(13, "Sostenibilità delle diete: tutti possiamo contribuire"),
}


_PER_NUMERO = {str(d.numero): id_ for id_, d in DIRETTIVE.items()}


def normalizza_direttiva(direttiva: str | None) -> str | None:
    """Accetta anche il numero della direttiva nelle Linee guida ("7" -> "sale").

    Il modello vede la numerazione nell'elenco della descrizione dello strumento e nei casi di prova
    del 5/12 ha passato "7" invece di "sale" (Issue #44): una chiamata in più, circa 60 s su CPU.
    Un valore che non è né un identificatore né un numero valido resta com'è e dà direttiva_inesistente.
    """
    if direttiva is None:
        return None
    pulita = direttiva.strip().rstrip(".")
    return _PER_NUMERO.get(pulita, direttiva)
