"""Da prodotto grezzo di Open Food Facts a prodotto del contratto (docs/contratti/prodotti.md, decisione 0009).

Il catalogo conserva i campi così come li ha inseriti chi ha compilato Open Food Facts; queste regole
si applicano a ogni richiesta. Un dato mancante o dubbio diventa `null` e compare in `non_verificabili`:
mai stimato, convertito o sostituito con 0.
"""

from typing import Any

# Campo del contratto -> chiave di `nutriments` in Open Food Facts.
NUTRIENTI = {
    "energia_kcal": "energy-kcal_100g",
    "energia_kj": "energy-kj_100g",
    "grassi_g": "fat_100g",
    "zuccheri_g": "sugars_100g",
    "sale_g": "salt_100g",
    "proteine_g": "proteins_100g",
}
GRAMMI = ("grassi_g", "zuccheri_g", "sale_g", "proteine_g")

MASSIMO_GRAMMI = 100   # per 100 g di prodotto
MASSIMO_KCAL = 900     # i grassi puri danno circa 900 kcal per 100 g: oltre è un errore di inserimento
KJ_PER_KCAL = 4.184
TOLLERANZA_ENERGIA = 0.10  # arrotondamenti delle etichette; oltre il 10% kcal e kJ si contraddicono

NUTRISCORE_VALIDI = frozenset("abcde")


def _numero(valore: Any) -> float | int | None:
    """Solo numeri veri: un testo (anche "6.5") non viene convertito, perché sarebbe un'interpretazione."""
    if isinstance(valore, bool) or not isinstance(valore, int | float):
        return None
    return valore


def _plausibile(campo: str, valore: float | int) -> bool:
    if valore < 0:
        return False
    if campo in GRAMMI:
        return valore <= MASSIMO_GRAMMI
    if campo == "energia_kcal":
        return valore <= MASSIMO_KCAL
    return True


def valori_100g(nutrienti: Any) -> dict[str, float | int | None]:
    nutrienti = nutrienti if isinstance(nutrienti, dict) else {}
    valori: dict[str, float | int | None] = {}
    for campo, chiave in NUTRIENTI.items():
        valore = _numero(nutrienti.get(chiave))
        valori[campo] = valore if valore is not None and _plausibile(campo, valore) else None

    kcal, kj = valori["energia_kcal"], valori["energia_kj"]
    # Il controllo di coerenza vale solo se ci sono entrambi: un valore mancante non rende dubbio l'altro.
    if kcal is not None and kj is not None:
        atteso = kcal * KJ_PER_KCAL
        if abs(kj - atteso) > TOLLERANZA_ENERGIA * atteso:
            valori["energia_kcal"] = valori["energia_kj"] = None
    return valori


def nutriscore(grezzo: Any) -> str | None:
    """Lettera da a ad e; "unknown", "not-applicable", campo assente o altro → None."""
    if not isinstance(grezzo, str):
        return None
    lettera = grezzo.strip().lower()
    return lettera if lettera in NUTRISCORE_VALIDI else None


def _testo(valore: Any) -> str | None:
    if not isinstance(valore, str):
        return None
    return valore.strip() or None


def nome(grezzo: dict[str, Any]) -> str | None:
    return _testo(grezzo.get("product_name_it")) or _testo(grezzo.get("product_name"))


def marca(grezzo: dict[str, Any]) -> str | None:
    """La prima marca di `brands` (OFF le separa con virgole); None se il campo è vuoto o assente."""
    testo = _testo(grezzo.get("brands"))
    return _testo(testo.split(",")[0]) if testo else None


def prodotto(grezzo: dict[str, Any]) -> dict[str, Any]:
    """Prodotto nel formato di uscita di cerca_prodotto."""
    valori = valori_100g(grezzo.get("nutriments"))
    lettera = nutriscore(grezzo.get("nutriscore_grade"))
    non_verificabili = (["nutriscore"] if lettera is None else []) + [c for c, v in valori.items() if v is None]
    return {
        "codice_a_barre": grezzo["code"],
        "nome": nome(grezzo),
        "marca": marca(grezzo),
        "categoria": grezzo.get("categoria"),
        "nutriscore": lettera,
        "valori_100g": valori,
        "non_verificabili": non_verificabili,
    }
