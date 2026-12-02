"""Embedding (specifica §3.2): prefissi e caricamento con un modello finto; il modello vero nei test `lento`."""

import math

import pytest

from mcp_linee_guida import embedding as modulo
from mcp_linee_guida.embedding import DIMENSIONI, MODELLO, REVISIONE, Embedding


def test_prefissi():
    assert modulo.testo_domanda("Quanto sale al giorno?") == "task: search result | query: Quanto sale al giorno?"
    assert modulo.testo_documento("Sale › Come comportarsi", "Riduci il sale.") == "title: Sale › Come comportarsi | text: Riduci il sale."


class ModelloFinto:
    def __init__(self):
        self.chiamate = []

    def encode(self, testi, **opzioni):
        self.chiamate.append((testi, opzioni))
        return [[float(len(t)), 0.0] for t in testi]

    def tokenizer(self, testo, add_special_tokens):
        assert add_special_tokens is False
        return {"input_ids": testo.split()}


def test_caricamento_solo_testo_float32_revisione_fissata():
    ricevuto = {}

    def caricatore(*args, **kwargs):
        ricevuto["args"], ricevuto["kwargs"] = args, kwargs
        return ModelloFinto()

    Embedding.carica(caricatore=caricatore, tipo_float32=lambda: "float32")
    assert ricevuto["args"] == (MODELLO,)
    assert ricevuto["kwargs"] == {
        "revision": REVISIONE,
        "device": "cpu",
        "model_kwargs": {"dtype": "float32"},
        "config_kwargs": {"vision_config": None, "audio_config": None},
    }


def test_domanda_con_prefisso_e_vettori_normalizzati():
    modello = ModelloFinto()
    embedding = Embedding(modello)
    embedding.domanda("sale")
    [(testi, opzioni)] = modello.chiamate
    assert testi == ["task: search result | query: sale"]
    assert opzioni["normalize_embeddings"] is True


def test_documenti_a_lotti_senza_aggiungere_prefissi():
    modello = ModelloFinto()
    vettori = Embedding(modello).documenti(["title: a | text: b", "title: c | text: d"], lotto=8)
    [(testi, opzioni)] = modello.chiamate
    assert testi == ["title: a | text: b", "title: c | text: d"]
    assert opzioni["batch_size"] == 8
    assert len(vettori) == 2 and all(isinstance(x, float) for x in vettori[0])


def test_conta_token_senza_token_speciali():
    assert Embedding(ModelloFinto()).conta_token("tre parole qui") == 3


# --- modello vero (scaricato con `uv run mcp-linee-guida-scarica-modello`) ---


def _modello_presente() -> bool:
    try:
        from huggingface_hub import snapshot_download

        snapshot_download(MODELLO, revision=REVISIONE, local_files_only=True)
        return True
    except Exception:
        return False


@pytest.fixture(scope="session")
def vero():
    if not _modello_presente():
        pytest.skip("modello non scaricato (uv run mcp-linee-guida-scarica-modello)")
    return Embedding.carica()


def _coseno(a, b):
    return sum(x * y for x, y in zip(a, b))


@pytest.mark.lento
def test_vettori_768_normalizzati(vero):
    v = vero.domanda("Quanto sale al giorno?")
    assert len(v) == DIMENSIONI
    assert math.isclose(math.sqrt(sum(x * x for x in v)), 1.0, abs_tol=1e-4)


@pytest.mark.lento
def test_domanda_piu_vicina_al_testo_giusto(vero):
    domanda = vero.domanda("Quanto sale al giorno?")
    sale, grassi = vero.documenti([
        modulo.testo_documento("Sale", "Non superare i 5 grammi di sale al giorno, cioè circa un cucchiaino."),
        modulo.testo_documento("Grassi", "Preferisci l'olio extravergine d'oliva ai grassi di origine animale come burro e strutto."),
    ])
    assert _coseno(domanda, sale) > _coseno(domanda, grassi)


@pytest.mark.lento
def test_tokenizer_vero(vero):
    assert 3 <= vero.conta_token("Riduci il sale a tavola.") <= 12
