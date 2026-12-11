"""Calcoli di `valutazione/valuta.py` (taratura, specifica §3.5): senza modello e senza Qdrant."""

import importlib.util
from pathlib import Path

import pytest

_PERCORSO = Path(__file__).resolve().parents[1] / "valutazione" / "valuta.py"
_spec = importlib.util.spec_from_file_location("valuta", _PERCORSO)
valuta = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(valuta)


def test_soglia_a_meta_tra_fuori_tema_e_con_risposta():
    # i valori misurati l'11/12: fuori tema al massimo 0,642, con risposta almeno 0,735
    assert valuta.soglia_assoluta([0.59, 0.642], [0.735, 0.86]) == 0.69


def test_soglia_impossibile_se_i_gruppi_si_sovrappongono():
    with pytest.raises(ValueError):
        valuta.soglia_assoluta([0.80], [0.75, 0.90])


def test_margine_minimo_arrotondato_per_eccesso_piu_scorta():
    assert valuta.margine_relativo([0.0, 0.031, 0.012]) == 0.05
    assert valuta.margine_relativo([0.04]) == 0.05
    assert valuta.margine_relativo([]) == 0.01


def _esito(punteggi, chiavi=None, attese=()):
    domanda = valuta.Domanda("d", None, tuple(attese), False, "t")
    return valuta.Esito(domanda, punteggi, chiavi or [f"lg: s{i}" for i in range(len(punteggi))])


def test_esito_server_segue_la_regola_di_ricerca():
    esito = _esito([0.80, 0.77, 0.74, 0.70])
    assert valuta.esito_server(esito, soglia=0.69, margine=0.05) == [1, 2]
    assert valuta.esito_server(esito, soglia=0.85, margine=0.05) == []


def test_posizione_della_prima_sezione_attesa():
    esito = _esito([0.8, 0.7, 0.6], ["lg: a", "dossier: b", "lg: c"], attese=("lg: c", "dossier: b"))
    assert esito.posizione_attesa() == 2
    assert _esito([0.8], ["lg: a"], attese=("lg: z",)).posizione_attesa() is None


def test_il_file_delle_domande_e_valido():
    domande = valuta.carica_domande()
    con = [d for d in domande if not d.senza_risposta]
    senza = [d for d in domande if d.senza_risposta]
    assert len(con) >= 25 and len(senza) >= 12
    assert all(d.sezioni_attese for d in con) and not any(d.sezioni_attese for d in senza)
    assert all(s.startswith(("lg: ", "dossier: ")) for d in con for s in d.sezioni_attese)
    assert any(d.tema == valuta.FUORI_TEMA for d in senza)
