"""Impronta della configurazione dell'indice (specifica §3.4)."""

from dataclasses import replace

import pytest

from mcp_linee_guida import embedding, frammenta
from mcp_linee_guida.configurazione import Corpus, carica_corpus
from mcp_linee_guida.impronta import impronta

CORPUS = carica_corpus()


@pytest.fixture
def sorgenti(tmp_path):
    a, b = tmp_path / "estrai.py", tmp_path / "frammenta.py"
    a.write_text("x = 1\n")
    b.write_text("y = 2\n")
    return (a, b)


def test_stessa_configurazione_stessa_impronta(sorgenti):
    assert impronta(CORPUS, 400, sorgenti) == impronta(carica_corpus(), 400, sorgenti)
    assert len(impronta(CORPUS, 400, sorgenti)) == 64


def _con_documento(**modifiche) -> Corpus:
    lg = replace(CORPUS.documento("lg"), **modifiche)
    return Corpus(tuple(lg if d.id == "lg" else d for d in CORPUS.documenti), CORPUS.parti)


def _con_parte(**modifiche) -> Corpus:
    return Corpus(CORPUS.documenti, (replace(CORPUS.parti[0], **modifiche), *CORPUS.parti[1:]))


@pytest.mark.parametrize(
    "corpus",
    [
        _con_documento(sha256="0" * 64),
        _con_documento(pagina_fine=200),
        _con_parte(pagina_fine=700),
        _con_parte(direttiva="sale"),
    ],
    ids=["impronta_pdf", "intervallo_documento", "intervallo_parte", "direttiva_parte"],
)
def test_cambia_con_il_corpus(sorgenti, corpus):
    assert impronta(corpus, 400, sorgenti) != impronta(CORPUS, 400, sorgenti)


def test_cambia_con_la_dimensione_dei_frammenti(sorgenti):
    assert impronta(CORPUS, 250, sorgenti) != impronta(CORPUS, 400, sorgenti)


@pytest.mark.parametrize(
    ("modulo", "nome", "valore"),
    [
        (embedding, "MODELLO", "altro/modello"),
        (embedding, "REVISIONE", "abc"),
        (embedding, "DIMENSIONI", 512),
        (frammenta, "SOVRAPPOSIZIONE", 0.2),
        (frammenta, "MINIMO", 50),
    ],
)
def test_cambia_con_modello_e_regole(sorgenti, monkeypatch, modulo, nome, valore):
    prima = impronta(CORPUS, 400, sorgenti)
    monkeypatch.setattr(modulo, nome, valore)
    assert impronta(CORPUS, 400, sorgenti) != prima


def test_cambia_con_il_codice_di_estrazione(sorgenti):
    prima = impronta(CORPUS, 400, sorgenti)
    sorgenti[0].write_text("x = 3\n")
    assert impronta(CORPUS, 400, sorgenti) != prima


def test_fine_riga_non_contano(sorgenti):
    prima = impronta(CORPUS, 400, sorgenti)
    sorgenti[0].write_bytes(b"x = 1\r\n")
    assert impronta(CORPUS, 400, sorgenti) == prima


def test_non_cambia_con_soglie_e_indirizzi(sorgenti, monkeypatch):
    prima = impronta(CORPUS, 400, sorgenti)
    monkeypatch.setenv("SOGLIA_ASSOLUTA", "0.9")
    monkeypatch.setenv("MARGINE_RELATIVO", "0.5")
    assert impronta(_con_documento(indirizzi=("https://altro.example/lg.pdf",)), 400, sorgenti) == prima


def test_sorgenti_veri_presenti():
    assert len(impronta(CORPUS, 400)) == 64
