"""Scaricamento dei PDF con verifica dell'impronta, senza rete (apri_url iniettato)."""

import hashlib
import io

import pytest

from mcp_linee_guida.configurazione import Documento
from mcp_linee_guida.scarica import ErroreScaricamento, scarica_documento

CONTENUTO = b"%PDF-1.4 finto"
IMPRONTA = hashlib.sha256(CONTENUTO).hexdigest()


def documento(*indirizzi, sha256=IMPRONTA):
    return Documento("lg", "Linee guida", "lg.pdf", tuple(indirizzi), sha256, 1)


class Rete:
    """apri_url finto: a ogni indirizzo un contenuto oppure un'eccezione."""

    def __init__(self, risposte):
        self.risposte = risposte
        self.chiamate = []

    def __call__(self, url):
        self.chiamate.append(url)
        risposta = self.risposte[url]
        if isinstance(risposta, Exception):
            raise risposta
        return io.BytesIO(risposta)


def test_file_gia_presente_e_corretto_non_si_riscarica(tmp_path):
    (tmp_path / "lg.pdf").write_bytes(CONTENUTO)
    rete = Rete({})
    assert scarica_documento(documento("https://a"), tmp_path, rete) == tmp_path / "lg.pdf"
    assert rete.chiamate == []


def test_file_presente_ma_diverso_si_riscarica(tmp_path):
    (tmp_path / "lg.pdf").write_bytes(b"vecchio")
    scarica_documento(documento("https://a"), tmp_path, Rete({"https://a": CONTENUTO}))
    assert (tmp_path / "lg.pdf").read_bytes() == CONTENUTO


def test_primo_indirizzo_in_errore_si_usa_il_secondo(tmp_path):
    rete = Rete({"https://a": OSError("404"), "https://b": CONTENUTO})
    scarica_documento(documento("https://a", "https://b"), tmp_path, rete)
    assert rete.chiamate == ["https://a", "https://b"]
    assert (tmp_path / "lg.pdf").read_bytes() == CONTENUTO


def test_impronta_sbagliata(tmp_path):
    with pytest.raises(ErroreScaricamento) as e:
        scarica_documento(documento("https://a"), tmp_path, Rete({"https://a": b"file cambiato"}))
    messaggio = str(e.value)
    assert "Linee guida" in messaggio
    assert "https://a" in messaggio
    assert IMPRONTA in messaggio
    assert hashlib.sha256(b"file cambiato").hexdigest() in messaggio
    assert list(tmp_path.iterdir()) == []  # né il file finale né quello temporaneo


def test_tutti_gli_indirizzi_falliti(tmp_path):
    rete = Rete({"https://a": OSError("timeout"), "https://b": OSError("404")})
    with pytest.raises(ErroreScaricamento) as e:
        scarica_documento(documento("https://a", "https://b"), tmp_path, rete)
    assert "https://a" in str(e.value) and "https://b" in str(e.value)
    assert "timeout" in str(e.value)
