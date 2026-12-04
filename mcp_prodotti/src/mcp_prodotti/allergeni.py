"""Allergeni: tabella dei nomi e regola dell'esito (docs/contratti/prodotti.md, decisione 0009).

La corrispondenza tra le parole dell'utente e i tag di Open Food Facts è una tabella scritta qui,
non un giudizio del modello. Un nome che non è in tabella resta "non verificabile": nessuna deduzione.
"""

from typing import Any

# I 14 allergeni del Regolamento UE 1169/2011: categoria -> (tag Open Food Facts, sinonimi accettati).
ALLERGENI: dict[str, tuple[str, tuple[str, ...]]] = {
    "glutine": ("en:gluten", ("frumento", "grano")),
    "crostacei": ("en:crustaceans", ("gamberi",)),
    "uova": ("en:eggs", ("uovo",)),
    "pesce": ("en:fish", ()),
    "arachidi": ("en:peanuts", ("noccioline",)),
    "soia": ("en:soybeans", ()),
    "latte": ("en:milk", ("latticini", "proteine del latte")),
    "frutta a guscio": ("en:nuts", ("nocciole", "mandorle", "noci")),
    "sedano": ("en:celery", ()),
    "senape": ("en:mustard", ()),
    "sesamo": ("en:sesame-seeds", ()),
    "anidride solforosa e solfiti": ("en:sulphur-dioxide-and-sulphites", ("solfiti",)),
    "lupini": ("en:lupin", ()),
    "molluschi": ("en:molluscs", ()),
}

# Nome (categoria o sinonimo, in minuscolo) -> (categoria, tag).
_NOMI = {
    nome: (categoria, tag)
    for categoria, (tag, sinonimi) in ALLERGENI.items()
    for nome in (categoria, *sinonimi)
}

_CAMPO_ALLERGENI = "allergens_tags"
_CAMPO_TRACCE = "traces_tags"
_CAMPO_INGREDIENTI = "ingredients_text"


def riconosci(nome: str) -> tuple[str, str] | None:
    """(categoria, tag) per un nome scritto dall'utente; None se non è in tabella."""
    return _NOMI.get(nome.strip().lower())


def _tag(grezzo: dict[str, Any], campo: str) -> list[str] | None:
    """Elenco dei tag; None se il campo manca o non è un elenco (dato assente o incoerente)."""
    valore = grezzo.get(campo)
    return valore if isinstance(valore, list) else None


def _risultato(nome: str, categoria: str | None, esito: str, campo: str | None, motivo: str) -> dict[str, Any]:
    return {"allergene": nome, "categoria": categoria, "esito": esito, "campo": campo, "motivo": motivo}


def esito(grezzo: dict[str, Any], nome: str) -> dict[str, Any]:
    """Esito di un allergene su un prodotto grezzo di Open Food Facts, con il campo da cui deriva.

    Regola del contratto, in quest'ordine: tag tra gli allergeni → presente; tag tra le tracce → tracce;
    ingredienti compilati e tag in nessuno dei due campi → assente; altrimenti non verificabile.
    "Assente" richiede che entrambi i campi dei tag esistano: se uno manca o è malformato non si può
    escludere nulla (regola generale: nel dubbio, non verificabile).
    """
    riconosciuto = riconosci(nome)
    if riconosciuto is None:
        return _risultato(nome, None, "non verificabile", None, "allergene non riconosciuto")
    categoria, tag = riconosciuto

    allergeni, tracce = _tag(grezzo, _CAMPO_ALLERGENI), _tag(grezzo, _CAMPO_TRACCE)
    if allergeni is not None and tag in allergeni:
        return _risultato(nome, categoria, "presente", _CAMPO_ALLERGENI, f"{tag} presente tra gli allergeni dichiarati")
    if tracce is not None and tag in tracce:
        return _risultato(nome, categoria, "tracce", _CAMPO_TRACCE, f"{tag} presente tra le tracce dichiarate")

    ingredienti = grezzo.get(_CAMPO_INGREDIENTI)
    if not isinstance(ingredienti, str) or not ingredienti.strip():
        return _risultato(nome, categoria, "non verificabile", _CAMPO_INGREDIENTI, "ingredienti non compilati")

    mancanti = [campo for campo, valori in ((_CAMPO_ALLERGENI, allergeni), (_CAMPO_TRACCE, tracce)) if valori is None]
    if mancanti:
        return _risultato(
            nome, categoria, "non verificabile", ", ".join(mancanti),
            f"{' e '.join(mancanti)} mancante o non valido: non si può escludere {tag}",
        )
    return _risultato(
        nome, categoria, "assente", f"{_CAMPO_ALLERGENI}, {_CAMPO_TRACCE}, {_CAMPO_INGREDIENTI}",
        f"ingredienti compilati, {tag} non presente né tra gli allergeni né tra le tracce",
    )
