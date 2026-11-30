"""Logica dei tre strumenti, senza MCP: ogni funzione restituisce il dizionario del contratto.

Scheletro: la validazione dei parametri e gli errori sono definitivi; i dati vengono dal
catalogo fisso (catalogo_fisso.py) e le parti segnate PROVVISORIO vanno sostituite.
"""

from typing import Any

from mcp_prodotti.catalogo_fisso import MIGLIORE_NEL_CONFRONTO, PRODOTTI
from mcp_prodotti.risposte import errore, ok

MASSIMO_RISULTATI = 5
MINIMO_CONFRONTO = 2
MASSIMO_CONFRONTO = 5
VOCI_CONFRONTO = ["nutriscore", "energia_kcal", "energia_kj", "grassi_g", "zuccheri_g", "sale_g", "proteine_g"]


def _testo(valore: str | None) -> str | None:
    """Testo ripulito dagli spazi; una stringa vuota conta come parametro assente."""
    if valore is None:
        return None
    valore = valore.strip()
    return valore or None


def _intestazione(prodotto: dict[str, Any]) -> dict[str, str]:
    return {k: prodotto[k] for k in ("codice_a_barre", "nome", "marca")}


def cerca_prodotto(
    nome: str | None = None,
    codice_a_barre: str | None = None,
    categoria: str | None = None,
) -> dict[str, Any]:
    nome, codice, categoria = _testo(nome), _testo(codice_a_barre), _testo(categoria)

    if (nome is None) == (codice is None):
        return errore("parametri_non_validi", "Indicare uno solo tra nome e codice a barre.")

    categorie = sorted({p["categoria"] for p in PRODOTTI.values()})
    if categoria is not None:
        categoria = categoria.lower()
        if categoria not in categorie:
            return errore(
                "parametri_non_validi",
                f"Categoria '{categoria}' inesistente. Categorie disponibili: {', '.join(categorie)}.",
            )

    if codice is not None:
        trovati = [p for p in PRODOTTI.values() if p["codice_a_barre"] == codice]
    else:
        cercato = nome.lower()
        trovati = [p for p in PRODOTTI.values() if cercato in f"{p['nome']} {p['marca']}".lower()]
    if categoria is not None:
        trovati = [p for p in trovati if p["categoria"] == categoria]

    if not trovati:
        return errore("nessun_prodotto", f"Nessun prodotto trovato per '{codice or nome}'.")
    if len(trovati) > MASSIMO_RISULTATI:
        return errore(
            "troppe_corrispondenze",
            f"{len(trovati)} prodotti corrispondono a '{nome}': precisare nome, marca o categoria.",
            {"totale": len(trovati), "esempi": [_intestazione(p) for p in trovati[:MASSIMO_RISULTATI]]},
        )
    return ok({"prodotti": trovati})


def verifica_allergeni(codice_a_barre: str, allergeni: list[str]) -> dict[str, Any]:
    codice = _testo(codice_a_barre)
    nomi = [_testo(a) for a in allergeni]

    if codice is None:
        return errore("parametri_non_validi", "Codice a barre mancante.")
    if not nomi or None in nomi:
        return errore("parametri_non_validi", "Indicare almeno un allergene, senza voci vuote.")

    prodotto = PRODOTTI.get(codice)
    if prodotto is None:
        return errore("prodotto_inesistente", f"Nessun prodotto con codice a barre {codice} nel catalogo.")

    # PROVVISORIO: la regola dell'esito (contratto, "Regola dell'esito") non è ancora
    # implementata. Finché manca, l'unico esito onesto è "non verificabile", mai "assente".
    risultati = [
        {
            "allergene": nome,
            "categoria": None,
            "esito": "non verificabile",
            "campo": None,
            "motivo": "verifica non ancora disponibile (server in versione provvisoria)",
        }
        for nome in nomi
    ]
    return ok({"prodotto": _intestazione(prodotto), "risultati": risultati})


def confronta_prodotti(codici_a_barre: list[str]) -> dict[str, Any]:
    codici = [_testo(c) for c in codici_a_barre]

    if None in codici or not MINIMO_CONFRONTO <= len(codici) <= MASSIMO_CONFRONTO:
        return errore(
            "parametri_non_validi",
            f"Indicare da {MINIMO_CONFRONTO} a {MASSIMO_CONFRONTO} codici a barre.",
        )
    if len(set(codici)) != len(codici):
        return errore("parametri_non_validi", "Codici a barre duplicati.")

    mancanti = [c for c in codici if c not in PRODOTTI]
    if mancanti:
        return errore(
            "prodotto_inesistente",
            f"Codici non presenti nel catalogo: {', '.join(mancanti)}.",
            {"codici_mancanti": mancanti},
        )

    prodotti = [PRODOTTI[c] for c in codici]
    tabella = []
    for voce in VOCI_CONFRONTO:
        valori = {
            p["codice_a_barre"]: p["nutriscore"] if voce == "nutriscore" else p["valori_100g"][voce]
            for p in prodotti
        }
        # PROVVISORIO: "migliore" copiato dall'esempio del contratto, non calcolato.
        tabella.append({"voce": voce, "valori": valori, "migliore": MIGLIORE_NEL_CONFRONTO[voce]})

    return ok(
        {
            "prodotti": [_intestazione(p) for p in prodotti],
            "tabella": tabella,
            "non_verificabili": {p["codice_a_barre"]: p["non_verificabili"] for p in prodotti if p["non_verificabili"]},
        }
    )
