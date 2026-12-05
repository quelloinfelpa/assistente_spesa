"""Impostazioni del grafo lette da variabili d'ambiente (docs/agente/specifica-grafo.md, punto 7)."""

import pytest

from agente.config import leggi_impostazioni

VARIABILI_GRAFO = [
    "MAX_ITERAZIONI", "MAX_RIMANDI", "SOGLIA_RIASSUNTO", "MESSAGGI_RECENTI", "TEMPO_MASSIMO", "AGENTE_FINTO",
]


@pytest.fixture(autouse=True)
def ambiente_pulito(monkeypatch):
    for nome in VARIABILI_GRAFO:
        monkeypatch.delenv(nome, raising=False)


def test_valori_predefiniti():
    i = leggi_impostazioni()
    assert (i.max_iterazioni, i.max_rimandi, i.soglia_riassunto, i.messaggi_recenti) == (6, 1, 8, 4)
    assert i.tempo_massimo == 480.0
    assert i.agente_finto is False


def test_valori_da_ambiente(monkeypatch):
    monkeypatch.setenv("MAX_ITERAZIONI", "3")
    monkeypatch.setenv("MAX_RIMANDI", "0")
    monkeypatch.setenv("AGENTE_FINTO", "1")
    monkeypatch.setenv("TEMPO_MASSIMO", "12.5")
    i = leggi_impostazioni()
    assert i.max_iterazioni == 3
    assert i.max_rimandi == 0
    assert i.agente_finto is True
    assert i.tempo_massimo == 12.5


@pytest.mark.parametrize("valore", ["0", "no", "true", ""])
def test_agente_finto_vero_solo_con_1(monkeypatch, valore):
    monkeypatch.setenv("AGENTE_FINTO", valore)
    assert leggi_impostazioni().agente_finto is False


@pytest.mark.parametrize("nome,valore", [
    ("MAX_ITERAZIONI", "0"),
    ("MAX_ITERAZIONI", "tre"),
    ("SOGLIA_RIASSUNTO", "0"),
    ("MESSAGGI_RECENTI", "0"),
    ("MAX_RIMANDI", "-1"),
    ("TEMPO_MASSIMO", "0"),
    ("TEMPO_MASSIMO", "abc"),
])
def test_valori_non_validi(monkeypatch, nome, valore):
    monkeypatch.setenv(nome, valore)
    with pytest.raises(ValueError, match=nome):
        leggi_impostazioni()
