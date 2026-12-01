"""Indice Qdrant (specifica §3.4, decisione 0013).

Come si registrano impronta e completamento (scelta del piano, compito 3.4):
- ogni indicizzazione scrive in una collezione `linee_guida_<primi 12 caratteri dell'impronta>`;
- l'alias `linee_guida` punta alla collezione in uso e si sposta **solo a indicizzazione finita**;
- quindi l'indice è "completo e aggiornato" se e solo se l'alias punta alla collezione dell'impronta attuale.
  Una collezione interrotta a metà (container fermato) non ha l'alias: al riavvio si ricomincia da capo;
- finita l'indicizzazione si cancellano le altre collezioni `linee_guida_*`, vecchie o interrotte.

Gli id dei punti in Qdrant devono essere interi o UUID: si usa un UUID5 derivato dall'`id` del frammento,
quindi stabile tra un'indicizzazione e l'altra; l'`id` del contratto resta nel payload.
"""

import logging
import uuid
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from qdrant_client import QdrantClient, models

from mcp_linee_guida.frammenta import Frammento
from mcp_linee_guida.ricerca import Candidato

logger = logging.getLogger(__name__)

ALIAS = "linee_guida"
PREFISSO = "linee_guida_"
CAMPI_INDICIZZATI = ("direttiva", "documento")  # filtri esatti (keyword)
LOTTO_CARICAMENTO = 64
_SPAZIO_ID = uuid.UUID("6f1c2b7e-3d4a-4f5e-9a8b-0c1d2e3f4a5b")  # fisso: cambiarlo cambia tutti gli id


class Vettori(Protocol):
    def domanda(self, query: str) -> list[float]: ...
    def documenti(self, testi: Sequence[str]) -> list[list[float]]: ...


def nome_collezione(impronta: str) -> str:
    return f"{PREFISSO}{impronta[:12]}"


def id_qdrant(id_frammento: str) -> str:
    return str(uuid.uuid5(_SPAZIO_ID, id_frammento))


class Indice:
    def __init__(self, client: QdrantClient, vettori: Vettori, impronta: str, dimensioni: int) -> None:
        self._client = client
        self._vettori = vettori
        self._dimensioni = dimensioni
        self.collezione = nome_collezione(impronta)

    def collezione_in_uso(self) -> str | None:
        for alias in self._client.get_aliases().aliases:
            if alias.alias_name == ALIAS:
                return alias.collection_name
        return None

    def serve_indicizzare(self) -> bool:
        return self.collezione_in_uso() != self.collezione

    def indicizza(self, frammenti: Sequence[Frammento], avanzamento: Callable[[int, int], None] | None = None) -> None:
        client = self._client
        if client.collection_exists(self.collezione):
            # stessa impronta ma senza alias: un'indicizzazione interrotta, da rifare
            client.delete_collection(self.collezione)
        client.create_collection(
            self.collezione,
            vectors_config=models.VectorParams(size=self._dimensioni, distance=models.Distance.COSINE),
        )
        for campo in CAMPI_INDICIZZATI:
            client.create_payload_index(self.collezione, campo, models.PayloadSchemaType.KEYWORD)

        for inizio in range(0, len(frammenti), LOTTO_CARICAMENTO):
            lotto = frammenti[inizio : inizio + LOTTO_CARICAMENTO]
            vettori = self._vettori.documenti([f.testo_embedding for f in lotto])
            client.upsert(
                self.collezione,
                points=[
                    models.PointStruct(id=id_qdrant(f.id), vector=v, payload=f.payload())
                    for f, v in zip(lotto, vettori, strict=True)
                ],
                wait=True,
            )
            if avanzamento:
                avanzamento(inizio + len(lotto), len(frammenti))

        # solo ora la nuova collezione diventa quella in uso (operazioni applicate insieme)
        operazioni: list[Any] = []
        if self.collezione_in_uso() is not None:
            operazioni.append(models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=ALIAS)))
        operazioni.append(
            models.CreateAliasOperation(create_alias=models.CreateAlias(collection_name=self.collezione, alias_name=ALIAS))
        )
        client.update_collection_aliases(operazioni)

        for collezione in client.get_collections().collections:
            if collezione.name.startswith(PREFISSO) and collezione.name != self.collezione:
                logger.info("Cancello la collezione non più in uso %s", collezione.name)
                client.delete_collection(collezione.name)

    def cerca(self, query: str, direttiva: str | None, limite: int) -> list[Candidato]:
        filtro = None
        if direttiva is not None:
            filtro = models.Filter(must=[models.FieldCondition(key="direttiva", match=models.MatchValue(value=direttiva))])
        risposta = self._client.query_points(
            ALIAS, query=self._vettori.domanda(query), query_filter=filtro, limit=limite, with_payload=True
        )
        return [Candidato(punteggio=p.score, passaggio=dict(p.payload or {})) for p in risposta.points]
