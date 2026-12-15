"""corpus.toml (decisione 0013) e variabili d'ambiente."""

import re

import pytest

from mcp_linee_guida.configurazione import Impostazioni, carica_corpus
from mcp_linee_guida.direttive import DIRETTIVE, DOCUMENTO_DOSSIER, DOCUMENTO_LINEE_GUIDA


@pytest.fixture(scope="module")
def corpus():
    return carica_corpus()


def test_due_documenti_con_i_nomi_del_contratto(corpus):
    assert [d.id for d in corpus.documenti] == ["lg", "dossier"]
    assert corpus.documento("lg").nome == DOCUMENTO_LINEE_GUIDA
    assert corpus.documento("dossier").nome == DOCUMENTO_DOSSIER


def test_impronte_e_indirizzi(corpus):
    for doc in corpus.documenti:
        assert re.fullmatch(r"[0-9a-f]{64}", doc.sha256)
        assert doc.indirizzi and all(u.startswith("https://") for u in doc.indirizzi)
    assert corpus.documento("lg").scarto_pagina == 1
    assert corpus.documento("dossier").scarto_pagina == 0


def test_parti_del_dossier(corpus):
    assert len(corpus.parti) == 7
    for parte in corpus.parti:
        assert parte.documento == "dossier"
        assert parte.direttiva in DIRETTIVE
        assert parte.pagina_inizio <= parte.pagina_fine


def test_intervalli_non_sovrapposti(corpus):
    ordinate = sorted(corpus.parti, key=lambda p: p.pagina_inizio)
    for prima, dopo in zip(ordinate, ordinate[1:]):
        assert prima.pagina_fine < dopo.pagina_inizio, (prima.nome, dopo.nome)


def test_parte_della_pagina(corpus):
    assert corpus.parte_della_pagina(863).direttiva == "zuccheri"
    assert corpus.parte_della_pagina(1000) is None


def test_impostazioni_predefinite(monkeypatch):
    for nome in ("MCP_LINEE_GUIDA_HOST", "MCP_LINEE_GUIDA_PORT", "QDRANT_URL", "SOGLIA_ASSOLUTA",
                 "MARGINE_RELATIVO", "DIMENSIONE_FRAMMENTO", "CARTELLA_PDF"):
        monkeypatch.delenv(nome, raising=False)
    imp = Impostazioni.da_ambiente()
    assert (imp.host, imp.porta, imp.qdrant_url) == ("127.0.0.1", 8002, "http://qdrant:6333")
    assert (imp.soglia_assoluta, imp.margine_relativo, imp.dimensione_frammento) == (0.69, 0.05, 400)
    assert imp.cartella_pdf.name == "dati"


def test_impostazioni_dall_ambiente(monkeypatch, tmp_path):
    monkeypatch.setenv("MCP_LINEE_GUIDA_PORT", "9000")
    monkeypatch.setenv("SOGLIA_ASSOLUTA", "0.55")
    monkeypatch.setenv("DIMENSIONE_FRAMMENTO", "250")
    monkeypatch.setenv("CARTELLA_PDF", str(tmp_path))
    imp = Impostazioni.da_ambiente()
    assert (imp.porta, imp.soglia_assoluta, imp.dimensione_frammento, imp.cartella_pdf) == (9000, 0.55, 250, tmp_path)
