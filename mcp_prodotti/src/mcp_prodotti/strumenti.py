"""Logica dei tre strumenti, senza MCP: ogni funzione restituisce il dizionario del contratto prodotti.md.

Tutto è deterministico: nessuna chiamata al modello. I parametri si validano prima di leggere il
catalogo; un catalogo mancante solleva ErroreCatalogo, che il server trasforma in `errore_interno`.
"""

from typing import Any

from mcp_prodotti import catalogo, regole
from mcp_prodotti import allergeni as tabella_allergeni
from mcp_prodotti.risposte import errore, ok

MASSIMO_RISULTATI = 5
MINIMO_CONFRONTO = 2
MASSIMO_CONFRONTO = 5
VOCI_CONFRONTO = ["nutriscore", *regole.NUTRIENTI]
# Righe del confronto senza "migliore": decidere se più proteine sia meglio è un giudizio nutrizionale.
SENZA_MIGLIORE = frozenset({"proteine_g"})


def _testo(valore: str | None) -> str | None:
    """Testo ripulito dagli spazi; una stringa vuota conta come parametro assente."""
    if valore is None:
        return None
    valore = valore.strip()
    return valore or None


def _intestazione(prodotto: dict[str, Any]) -> dict[str, Any]:
    return {k: prodotto[k] for k in ("codice_a_barre", "nome", "marca")}


def cerca_prodotto(
    nome: str | None = None,
    codice_a_barre: str | None = None,
    categoria: str | None = None,
) -> dict[str, Any]:
    nome, codice, categoria = _testo(nome), _testo(codice_a_barre), _testo(categoria)
    if (nome is None) == (codice is None):
        return errore("parametri_non_validi", "Indicare uno solo tra nome e codice a barre.")

    attivo = catalogo.attivo()
    if categoria is not None:
        categoria = categoria.lower()
        if categoria not in attivo.categorie:
            return errore(
                "parametri_non_validi",
                f"Categoria '{categoria}' inesistente. Categorie disponibili: {', '.join(attivo.categorie)}.",
            )

    prodotti = [regole.prodotto(p) for p in attivo.prodotti]
    if codice is not None:
        trovati = [p for p in prodotti if p["codice_a_barre"] == codice]
    else:
        cercato = nome.lower()
        trovati = [p for p in prodotti if cercato in f"{p['nome'] or ''} {p['marca'] or ''}".lower()]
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

    grezzo = catalogo.attivo().per_codice.get(codice)
    if grezzo is None:
        return errore("prodotto_inesistente", f"Nessun prodotto con codice a barre {codice} nel catalogo.")

    prodotto = regole.prodotto(grezzo)
    return ok({"prodotto": _intestazione(prodotto), "risultati": [tabella_allergeni.esito(grezzo, n) for n in nomi]})


def _migliore(voce: str, valori: dict[str, Any]) -> list[str] | None:
    """Codici col valore migliore (pari merito compresi, nell'ordine richiesto); None se manca un dato."""
    if voce in SENZA_MIGLIORE or any(v is None for v in valori.values()):
        return None
    # Nutri-Score: la lettera più vicina ad "a" è la minore; per energia, grassi, zuccheri e sale il valore più basso.
    minimo = min(valori.values())
    return [codice for codice, valore in valori.items() if valore == minimo]


def confronta_prodotti(codici_a_barre: list[str]) -> dict[str, Any]:
    codici = [_testo(c) for c in codici_a_barre]
    if None in codici or not MINIMO_CONFRONTO <= len(codici) <= MASSIMO_CONFRONTO:
        return errore("parametri_non_validi", f"Indicare da {MINIMO_CONFRONTO} a {MASSIMO_CONFRONTO} codici a barre.")
    if len(set(codici)) != len(codici):
        return errore("parametri_non_validi", "Codici a barre duplicati.")

    per_codice = catalogo.attivo().per_codice
    mancanti = [c for c in codici if c not in per_codice]
    if mancanti:
        return errore(
            "prodotto_inesistente",
            f"Codici non presenti nel catalogo: {', '.join(mancanti)}.",
            {"codici_mancanti": mancanti},
        )

    prodotti = [regole.prodotto(per_codice[c]) for c in codici]
    tabella = []
    for voce in VOCI_CONFRONTO:
        valori = {
            p["codice_a_barre"]: p["nutriscore"] if voce == "nutriscore" else p["valori_100g"][voce] for p in prodotti
        }
        tabella.append({"voce": voce, "valori": valori, "migliore": _migliore(voce, valori)})

    return ok({
        "prodotti": [_intestazione(p) for p in prodotti],
        "tabella": tabella,
        "non_verificabili": {p["codice_a_barre"]: p["non_verificabili"] for p in prodotti if p["non_verificabili"]},
    })
