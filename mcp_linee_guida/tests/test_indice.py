"""Indice Qdrant (specifica §3.4) con Qdrant in memoria e un embedding finto."""

import math
import uuid

import pytest
from qdrant_client import QdrantClient, models

from mcp_linee_guida.frammenta import Frammento
from mcp_linee_guida.indice import ALIAS, CAMPI_INDICIZZATI, Indice, id_qdrant, nome_collezione
from mcp_linee_guida.ricerca import CAMPI_PASSAGGIO

PAROLE = ("sale", "grassi", "zuccheri", "acqua")


class VettoriFinti:
    """Un asse per parola chiave: il testo è vicino alla domanda se parla delle stesse cose."""

    def _vettore(self, testo):
        v = [float(testo.lower().count(p)) for p in PAROLE] + [0.1]
        norma = math.sqrt(sum(x * x for x in v))
        return [x / norma for x in v]

    def domanda(self, query):
        return self._vettore(query)

    def documenti(self, testi):
        return [self._vettore(t) for t in testi]


def frammento(n, testo, direttiva):
    return Frammento(
        id=f"lg-p{n:04d}-01", testo=testo, testo_embedding=f"title: x | text: {testo}",
        documento="Linee guida per una sana alimentazione (CREA, 2018)", direttiva=direttiva,
        titolo_direttiva="titolo", sezione="Come comportarsi", percorso_sezione=("Come comportarsi",),
        pagina=n, pagina_fine=n, url=f"https://esempio/lg.pdf#page={n + 1}", tipo="testo", ordine=n,
    )


FRAMMENTI = [
    frammento(10, "Riduci il sale: non più di 5 g di sale al giorno.", "sale"),
    frammento(11, "Il sale nascosto nei prodotti confezionati.", "sale"),
    frammento(20, "Grassi saturi e grassi insaturi.", "grassi"),
    frammento(30, "Zuccheri aggiunti e bevande zuccherate.", "zuccheri"),
]


class ClientRegistrato(QdrantClient):
    """Qdrant in memoria ignora gli indici sul payload: qui si registra che vengano chiesti."""

    def __init__(self):
        super().__init__(":memory:")
        self.indici = []

    def create_payload_index(self, collection_name, field_name, field_schema=None, **kwargs):
        self.indici.append((collection_name, field_name, str(field_schema)))


@pytest.fixture
def client():
    return ClientRegistrato()


def indice(client, impronta="a" * 64):
    return Indice(client, VettoriFinti(), impronta, dimensioni=len(PAROLE) + 1)


def test_indice_vuoto_poi_indicizzato(client):
    i = indice(client)
    assert i.serve_indicizzare()
    i.indicizza(FRAMMENTI)
    assert not i.serve_indicizzare()
    assert i.collezione_in_uso().startswith("linee_guida_aaaaaaaaaaaa_")
    assert client.count(ALIAS).count == len(FRAMMENTI)


def test_impronta_diversa_reindicizza_e_cancella_la_vecchia(client):
    indice(client, "a" * 64).indicizza(FRAMMENTI)
    nuovo = indice(client, "b" * 64)
    assert nuovo.serve_indicizzare()
    nuovo.indicizza(FRAMMENTI[:2])
    assert not nuovo.serve_indicizzare()
    assert [c.name for c in client.get_collections().collections] == [nuovo.collezione_in_uso()]
    assert client.count(ALIAS).count == 2


def test_collezione_interrotta_senza_alias_va_rifatta(client):
    i = indice(client)
    # un'indicizzazione fermata a metà: la collezione c'è, l'alias no
    interrotta = f"{i.prefisso}_000000"
    client.create_collection(interrotta, vectors_config=models.VectorParams(size=5, distance=models.Distance.COSINE))
    assert i.serve_indicizzare()
    i.indicizza(FRAMMENTI)
    assert not i.serve_indicizzare()
    assert client.count(ALIAS).count == len(FRAMMENTI)
    assert not client.collection_exists(interrotta)


def test_interruzione_dopo_un_indice_completo_lascia_in_uso_il_vecchio(client):
    indice(client, "a" * 64).indicizza(FRAMMENTI)

    class Guasto(VettoriFinti):
        def documenti(self, testi):
            raise RuntimeError("container fermato")

    nuovo = Indice(client, Guasto(), "b" * 64, dimensioni=5)
    with pytest.raises(RuntimeError):
        nuovo.indicizza(FRAMMENTI)
    assert nuovo.serve_indicizzare()
    assert nuovo.collezione_in_uso().startswith(nome_collezione("a" * 64))


def test_reindicizzazione_forzata_non_tocca_la_collezione_in_uso(client):
    i = indice(client)
    i.indicizza(FRAMMENTI)
    in_uso = i.collezione_in_uso()

    class Controllo(VettoriFinti):
        def documenti(self, testi):
            # durante la nuova indicizzazione, con la stessa impronta, la ricerca funziona ancora
            assert client.count(ALIAS).count == len(FRAMMENTI)
            return super().documenti(testi)

    Indice(client, Controllo(), "a" * 64, dimensioni=5).indicizza(FRAMMENTI[:1])
    assert i.collezione_in_uso() != in_uso
    assert client.count(ALIAS).count == 1


def test_indici_sul_payload(client):
    i = indice(client)
    i.indicizza(FRAMMENTI)
    assert {(c, campo) for c, campo, _ in client.indici} == {(i.collezione_in_uso(), campo) for campo in CAMPI_INDICIZZATI}
    assert all("keyword" in tipo.lower() for _, _, tipo in client.indici)


def test_cerca_senza_filtro(client):
    i = indice(client)
    i.indicizza(FRAMMENTI)
    candidati = i.cerca("quanto sale al giorno?", None, 3)
    assert len(candidati) == 3
    assert candidati[0].passaggio["direttiva"] == "sale"
    assert candidati[0].punteggio >= candidati[1].punteggio >= candidati[2].punteggio


def test_cerca_con_filtro_solo_quella_direttiva(client):
    i = indice(client)
    i.indicizza(FRAMMENTI)
    candidati = i.cerca("sale", "grassi", 5)
    assert [c.passaggio["direttiva"] for c in candidati] == ["grassi"]


def test_passaggi_con_i_campi_del_contratto(client):
    i = indice(client)
    i.indicizza(FRAMMENTI)
    [c] = i.cerca("zuccheri", "zuccheri", 1)
    assert set(CAMPI_PASSAGGIO) - {"punteggio"} <= set(c.passaggio)
    assert c.passaggio["id"] == "lg-p0030-01"
    assert c.passaggio["url"].endswith("#page=31")


def test_id_qdrant_uuid_stabile():
    assert id_qdrant("lg-p0187-02") == id_qdrant("lg-p0187-02")
    assert id_qdrant("lg-p0187-02") != id_qdrant("lg-p0187-03")
    assert uuid.UUID(id_qdrant("lg-p0187-02")).version == 5


def test_id_dei_punti_derivati_dal_frammento(client):
    i = indice(client)
    i.indicizza(FRAMMENTI)
    [punto] = client.retrieve(ALIAS, [id_qdrant("lg-p0010-01")], with_payload=True)
    assert punto.payload["id"] == "lg-p0010-01"
