"""Tabella degli allergeni: i 14 del Regolamento UE 1169/2011 con i sinonimi del contratto prodotti.md."""

import pytest

from mcp_prodotti.allergeni import riconosci

# Tabella del contratto (categoria, tag Open Food Facts, sinonimi accettati).
CONTRATTO = [
    ("glutine", "en:gluten", ["frumento", "grano"]),
    ("crostacei", "en:crustaceans", ["gamberi"]),
    ("uova", "en:eggs", ["uovo"]),
    ("pesce", "en:fish", []),
    ("arachidi", "en:peanuts", ["noccioline"]),
    ("soia", "en:soybeans", []),
    ("latte", "en:milk", ["latticini", "proteine del latte"]),
    ("frutta a guscio", "en:nuts", ["nocciole", "mandorle", "noci"]),
    ("sedano", "en:celery", []),
    ("senape", "en:mustard", []),
    ("sesamo", "en:sesame-seeds", []),
    ("anidride solforosa e solfiti", "en:sulphur-dioxide-and-sulphites", ["solfiti"]),
    ("lupini", "en:lupin", []),
    ("molluschi", "en:molluscs", []),
]


@pytest.mark.parametrize("categoria,tag,sinonimi", CONTRATTO)
def test_categoria_e_sinonimi_portano_al_tag_del_contratto(categoria, tag, sinonimi):
    for nome in [categoria, *sinonimi]:
        assert riconosci(nome) == (categoria, tag), nome


@pytest.mark.parametrize("nome", ["  Frutta a Guscio ", "LATTE", "Proteine del latte"])
def test_ignora_maiuscole_e_spazi_esterni(nome):
    assert riconosci(nome) is not None


@pytest.mark.parametrize("nome", ["lattosio", "noce di cocco", "frutta", "glutine e latte", ""])
def test_nomi_non_in_tabella_non_riconosciuti(nome):
    # Nessuna deduzione: "lattosio" non è un allergene e non si collega al latte.
    assert riconosci(nome) is None
