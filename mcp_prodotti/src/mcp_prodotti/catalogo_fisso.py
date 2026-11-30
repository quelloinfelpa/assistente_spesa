"""PROVVISORIO: catalogo fisso dello scheletro.

Due prodotti finti, presi dagli esempi di docs/contratti/prodotti.md, già nel formato
di uscita. Servono solo a far girare il sistema completo prima che esista il catalogo
acquisito da Open Food Facts; questo file sparisce quando arriva il catalogo vero.
"""

from typing import Any

PRODOTTI: dict[str, dict[str, Any]] = {
    "8076809513388": {
        "codice_a_barre": "8076809513388",
        "nome": "Biscotti frollini",
        "marca": "Marca A",
        "categoria": "biscotti",
        "nutriscore": "d",
        "valori_100g": {
            "energia_kcal": 480,
            "energia_kj": 2010,
            "grassi_g": 22.0,
            "zuccheri_g": None,
            "sale_g": 0.6,
            "proteine_g": 6.5,
        },
        "non_verificabili": ["zuccheri_g"],
    },
    "8000300123456": {
        "codice_a_barre": "8000300123456",
        "nome": "Biscotti integrali",
        "marca": "Marca B",
        "categoria": "biscotti",
        "nutriscore": "b",
        "valori_100g": {
            "energia_kcal": 440,
            "energia_kj": 1841,
            "grassi_g": 15.0,
            "zuccheri_g": 18.0,
            "sale_g": 0.6,
            "proteine_g": 9.0,
        },
        "non_verificabili": [],
    },
}

# Colonna "migliore" del confronto tra i due prodotti, copiata dall'esempio del contratto.
# Con il catalogo vero sarà calcolata dal codice.
MIGLIORE_NEL_CONFRONTO: dict[str, list[str] | None] = {
    "nutriscore": ["8000300123456"],
    "energia_kcal": ["8000300123456"],
    "energia_kj": ["8000300123456"],
    "grassi_g": ["8000300123456"],
    "zuccheri_g": None,
    "sale_g": ["8076809513388", "8000300123456"],
    "proteine_g": None,
}
