"""Avvio automatico (specifica §7): il server risponde subito, l'indice si prepara in background."""

import json
import threading

import pytest
from mcp import Client
from qdrant_client import QdrantClient
from test_indice import FRAMMENTI, VettoriFinti

from mcp_linee_guida import server as modulo_server
from mcp_linee_guida.avvio import Dipendenze, MotoreQdrant, prepara


class Vettori(VettoriFinti):
    def conta_token(self, testo):
        return len(testo.split())


class Orologio:
    def __init__(self):
        self.ora = 0.0

    def __call__(self):
        return self.ora


def dipendenze(client, orologio=None, frammenti=FRAMMENTI, **altro):
    orologio = orologio or Orologio()
    costruiti = []

    def costruisci(conta_token):
        costruiti.append(conta_token)
        return frammenti

    dip = Dipendenze(
        crea_client=lambda url: client,
        carica_embedding=Vettori,
        costruisci_frammenti=costruisci,
        impronta=lambda: "a" * 64,
        dimensioni=5,
        orologio=orologio,
        dormi=lambda s: setattr(orologio, "ora", orologio.ora + s),
        **altro,
    )
    dip.costruiti = costruiti
    return dip


async def chiama(query="quanto sale al giorno?"):
    async with Client(modulo_server.server) as client:
        risultato = await client.call_tool("cerca_linee_guida", {"query": query})
    assert not risultato.is_error
    return json.loads(risultato.content[0].text)


@pytest.fixture
def motore(monkeypatch):
    m = MotoreQdrant()
    monkeypatch.setattr(modulo_server, "motore", m)
    monkeypatch.setenv("SOGLIA_ASSOLUTA", "0")
    return m


@pytest.mark.anyio
async def test_durante_l_indicizzazione_indice_non_pronto_poi_ok(motore):
    iniziata, via_libera = threading.Event(), threading.Event()

    class Lenti(Vettori):
        def documenti(self, testi):
            iniziata.set()
            via_libera.wait(5)
            return super().documenti(testi)

    dip = dipendenze(QdrantClient(":memory:"))
    dip.carica_embedding = Lenti
    thread = threading.Thread(target=prepara, args=(motore, "http://qdrant:6333", dip))
    thread.start()
    assert iniziata.wait(5)
    assert (await chiama())["errore"]["codice"] == "indice_non_pronto"
    via_libera.set()
    thread.join(5)
    risposta = await chiama()
    assert risposta["esito"] == "ok"
    assert risposta["dati"]["passaggi"][0]["direttiva"] == "sale"


def test_conta_token_del_modello_passato_al_chunking(motore):
    dip = dipendenze(QdrantClient(":memory:"))
    prepara(motore, "x", dip)
    assert dip.costruiti[0]("tre parole qui") == 3


def test_riavvio_con_la_stessa_impronta_non_reindicizza(motore):
    client = QdrantClient(":memory:")
    prepara(motore, "x", dipendenze(client))
    secondo = dipendenze(client)
    prepara(MotoreQdrant(), "x", secondo)
    assert secondo.costruiti == []  # nessuna estrazione né chunking


def test_forza_reindicizza(motore):
    client = QdrantClient(":memory:")
    prepara(motore, "x", dipendenze(client))
    secondo = dipendenze(client)
    prepara(MotoreQdrant(), "x", secondo, forza=True)
    assert len(secondo.costruiti) == 1


class ClientIrraggiungibile:
    def __init__(self, guasti):
        self.guasti = guasti

    def __call__(self, url):
        if self.guasti > 0:
            self.guasti -= 1
            raise ConnectionError("Qdrant non raggiungibile")
        return self.client


@pytest.mark.anyio
async def test_qdrant_irraggiungibile_prima_non_pronto_poi_errore_interno_poi_ok(motore):
    orologio = Orologio()
    stati = []
    crea = ClientIrraggiungibile(guasti=40)
    crea.client = QdrantClient(":memory:")
    dip = dipendenze(None, orologio)
    dip.crea_client = crea

    def dormi(secondi):
        stati.append((orologio.ora, _stato(motore)))
        orologio.ora += secondi

    dip.dormi = dormi
    prepara(motore, "x", dip, attesa_massima=120, intervallo=5)
    assert stati[0] == (0, "non_pronto")
    assert all(s == "non_pronto" for t, s in stati if t < 120)
    assert all(s == "errore" for t, s in stati if t >= 120)
    assert _stato(motore) == "pronto"  # Qdrant è tornato: indicizzato e pronto
    assert (await chiama())["esito"] == "ok"


@pytest.mark.anyio
async def test_errore_qdrant_diventa_errore_interno_senza_far_cadere_il_server(motore):
    motore.segnala_errore("Qdrant non raggiungibile")
    assert (await chiama())["errore"]["codice"] == "errore_interno"
    assert (await chiama())["errore"]["codice"] == "errore_interno"


def test_fermo_interrompe_i_tentativi(motore):
    crea = ClientIrraggiungibile(guasti=10**6)
    dip = dipendenze(None)
    dip.crea_client = crea
    dip.dormi = lambda s: dip.fermo.set()
    prepara(motore, "x", dip, attesa_massima=0)
    assert _stato(motore) == "errore"


def _stato(motore):
    try:
        return "pronto" if motore.pronto() else "non_pronto"
    except RuntimeError:
        return "errore"
