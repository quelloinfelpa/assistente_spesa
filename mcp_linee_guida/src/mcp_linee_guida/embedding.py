"""Embedding con EmbeddingGemma 2 (specifica §3.2).

- Solo la parte testuale: le parti per immagini e audio non si caricano (~270 M parametri invece di 740 M).
- float32 su CPU: mai float16, che con questo modello produce vettori errati senza dare errori.
- Vettori da 768 dimensioni normalizzati, così il coseno di Qdrant coincide col prodotto scalare.
- Prefissi del modello: la domanda con `task: search result | query: `, i documenti con
  `title: ... | text: ...` (lo costruisce `frammenta`, perché il titolo dipende dalla sezione).
- Revisione fissata: un aggiornamento del modello su Hugging Face non cambia i vettori di nascosto,
  e la revisione entra nell'impronta dell'indice (§3.4).

Le librerie pesanti (torch, sentence-transformers) si importano solo quando si carica il modello:
il resto del server e i test veloci non le toccano.
"""

import logging
from collections.abc import Callable, Sequence
from typing import Any

logger = logging.getLogger(__name__)

MODELLO = "google/embeddinggemma-2"
REVISIONE = "f9972ac22e696a105c482202646979e33e4b5a1e"  # 2026-10-28
DIMENSIONI = 768
PREFISSO_DOMANDA = "task: search result | query: "
LOTTO = 16  # frammenti per chiamata al modello durante l'indicizzazione


def testo_domanda(query: str) -> str:
    return f"{PREFISSO_DOMANDA}{query}"


def testo_documento(titolo: str, testo: str) -> str:
    return f"title: {titolo} | text: {testo}"


def _sentence_transformer(*args: Any, **kwargs: Any) -> Any:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(*args, **kwargs)


def _float32() -> Any:
    import torch

    return torch.float32


class Embedding:
    """Calcola i vettori di domande e frammenti e conta i token con il tokenizer del modello."""

    def __init__(self, modello: Any) -> None:
        self._modello = modello

    @classmethod
    def carica(
        cls,
        caricatore: Callable[..., Any] = _sentence_transformer,
        tipo_float32: Callable[[], Any] = _float32,
    ) -> "Embedding":
        logger.info("Caricamento del modello di embedding %s@%s", MODELLO, REVISIONE[:7])
        modello = caricatore(
            MODELLO,
            revision=REVISIONE,
            device="cpu",
            model_kwargs={"dtype": tipo_float32()},
            config_kwargs={"vision_config": None, "audio_config": None},
        )
        return cls(modello)

    def _codifica(self, testi: Sequence[str], lotto: int) -> list[list[float]]:
        vettori = self._modello.encode(
            list(testi), batch_size=lotto, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )
        return [[float(x) for x in v] for v in vettori]

    def domanda(self, query: str) -> list[float]:
        return self._codifica([testo_domanda(query)], 1)[0]

    def documenti(self, testi: Sequence[str], lotto: int = LOTTO) -> list[list[float]]:
        """`testi` hanno già il prefisso `title: ... | text: ...`."""
        return self._codifica(testi, lotto)

    def conta_token(self, testo: str) -> int:
        """Token del solo testo, senza quelli speciali: è la misura usata dal chunking (§3.3)."""
        return len(self._modello.tokenizer(testo, add_special_tokens=False)["input_ids"])


def scarica() -> None:
    """Scarica il modello nella cache di Hugging Face (usato dal Dockerfile, poi si lavora offline)."""
    from huggingface_hub import snapshot_download

    logging.basicConfig(level=logging.INFO)
    percorso = snapshot_download(MODELLO, revision=REVISIONE)
    logger.info("Modello %s@%s in %s", MODELLO, REVISIONE[:7], percorso)
