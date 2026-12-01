"""Involucro degli strumenti: traccia, esito/codice, numerazione (specifica del grafo, punto 3)."""

import json

import pytest
from langchain_core.utils.function_calling import convert_to_openai_tool

from agente.registro import Registro
from agente.strumenti import STRUMENTI_PRODOTTI, ServerNonDisponibile, avvolgi, esito_e_codice

SCHEMA_NOME = {
    "type": "object",
    "properties": {"nome": {"type": "string", "description": "nome del prodotto"}},
    "required": ["nome"],
}
SCHEMA_QUERY = {
    "type": "object",
    "properties": {"query": {"type": "string"}, "k": {"type": "integer"}},
    "required": ["query"],
}

OK_PRODOTTO = {"esito": "ok", "dati": {"prodotti": [], "avviso": "Verificare l'etichetta."}}
OK_RICERCA = {
    "esito": "ok",
    "dati": {
        "direttiva": None,
        "passaggi": [
            {"id": "lg-1", "testo": "Meno zuccheri.", "documento": "LG", "direttiva": "zuccheri",
             "titolo_direttiva": "Zuccheri", "sezione": "S", "pagina": 1, "punteggio": 0.8, "url": None},
        ],
    },
}


def errore(codice):
    return {"esito": "errore", "errore": {"codice": codice, "messaggio": "x"}}


def finto(risultato=None, eccezione=None):
    """Chiamata finta verso il server: restituisce `risultato` o solleva `eccezione`."""
    ricevuti = []

    async def chiama(argomenti):
        ricevuti.append(argomenti)
        if eccezione is not None:
            raise eccezione
        return risultato

    chiama.ricevuti = ricevuti
    return chiama


@pytest.mark.parametrize("risultato,atteso", [
    (OK_PRODOTTO, ("ok", None)),
    (errore("nessun_prodotto"), ("vuoto", "nessun_prodotto")),
    (errore("nessun_risultato"), ("vuoto", "nessun_risultato")),
    (errore("troppe_corrispondenze"), ("errore", "troppe_corrispondenze")),
    (errore("indice_non_pronto"), ("errore", "indice_non_pronto")),
    (None, ("errore", "strumento_non_disponibile")),
    (["non", "un", "oggetto"], ("errore", "errore_interno")),
    ({"dati": {}}, ("errore", "errore_interno")),
    ({"esito": "errore"}, ("errore", "errore_interno")),
    ("testo non JSON", ("errore", "errore_interno")),
])
def test_esito_e_codice(risultato, atteso):
    assert esito_e_codice(risultato) == atteso


@pytest.mark.anyio
async def test_registra_nome_argomenti_esito_durata_e_risultato():
    registro = Registro()
    chiama = finto(OK_PRODOTTO)
    strumento = avvolgi("cerca_prodotto", "Cerca un prodotto.", SCHEMA_NOME, chiama, registro)

    testo = await strumento.ainvoke({"nome": "frollini"})

    assert chiama.ricevuti == [{"nome": "frollini"}]
    assert json.loads(testo) == OK_PRODOTTO
    [voce] = registro.traccia
    assert (voce.nome, voce.argomenti, voce.esito, voce.codice) == ("cerca_prodotto", {"nome": "frollini"}, "ok", None)
    assert voce.durata_ms >= 0
    assert voce.risultato == OK_PRODOTTO


@pytest.mark.anyio
async def test_risultato_vuoto_registrato_come_vuoto():
    registro = Registro()
    strumento = avvolgi("cerca_prodotto", "Cerca.", SCHEMA_NOME, finto(errore("nessun_prodotto")), registro)

    await strumento.ainvoke({"nome": "xyz"})

    assert (registro.traccia[0].esito, registro.traccia[0].codice) == ("vuoto", "nessun_prodotto")


@pytest.mark.anyio
async def test_server_non_disponibile_restituisce_errore_al_modello_e_risultato_null():
    registro = Registro()
    chiama = finto(eccezione=ServerNonDisponibile("connessione rifiutata"))
    strumento = avvolgi("cerca_linee_guida", "Cerca.", SCHEMA_QUERY, chiama, registro)

    testo = await strumento.ainvoke({"query": "zuccheri"})

    per_il_modello = json.loads(testo)
    assert per_il_modello["esito"] == "errore"
    assert per_il_modello["errore"]["codice"] == "strumento_non_disponibile"
    assert per_il_modello["errore"]["messaggio"]
    [voce] = registro.traccia
    assert (voce.esito, voce.codice, voce.risultato) == ("errore", "strumento_non_disponibile", None)


@pytest.mark.anyio
async def test_cerca_linee_guida_passa_al_modello_i_passaggi_numerati_ma_traccia_originale():
    registro = Registro()
    strumento = avvolgi("cerca_linee_guida", "Cerca.", SCHEMA_QUERY, finto(OK_RICERCA), registro)

    testo = await strumento.ainvoke({"query": "zuccheri"})

    assert json.loads(testo)["dati"]["passaggi"][0]["numero"] == 1
    assert "numero" not in registro.traccia[0].risultato["dati"]["passaggi"][0]
    assert registro.numeri_per_id == {"lg-1": 1}


@pytest.mark.anyio
async def test_altri_strumenti_non_vengono_numerati():
    registro = Registro()
    strumento = avvolgi("cerca_prodotto", "Cerca.", SCHEMA_NOME, finto(OK_RICERCA), registro)

    testo = await strumento.ainvoke({"nome": "x"})

    assert "numero" not in json.loads(testo)["dati"]["passaggi"][0]
    assert registro.passaggi == {}


@pytest.mark.anyio
async def test_json_malformato_non_interrompe():
    registro = Registro()
    strumento = avvolgi("cerca_prodotto", "Cerca.", SCHEMA_NOME, finto("<html>errore</html>"), registro)

    testo = await strumento.ainvoke({"nome": "x"})

    assert json.loads(testo)["errore"]["codice"] == "errore_interno"
    [voce] = registro.traccia
    assert (voce.esito, voce.codice, voce.risultato) == ("errore", "errore_interno", None)


@pytest.mark.anyio
async def test_errore_interno_dichiarato_dal_server_arriva_intatto_al_modello():
    dal_server = {"esito": "errore", "errore": {"codice": "errore_interno", "messaggio": "Qdrant non raggiungibile"}}
    registro = Registro()
    strumento = avvolgi("cerca_linee_guida", "Cerca.", SCHEMA_QUERY, finto(dal_server), registro)

    testo = await strumento.ainvoke({"query": "sale"})

    assert json.loads(testo) == dal_server
    assert registro.traccia[0].risultato == dal_server


def test_schema_json_arriva_al_formato_openai():
    # Verifica della decisione 0014: lo schema dichiarato dal server MCP arriva così com'è al modello.
    strumento = avvolgi("cerca_prodotto", "Cerca un prodotto.", SCHEMA_NOME, finto(OK_PRODOTTO), Registro())

    funzione = convert_to_openai_tool(strumento)["function"]

    assert funzione["name"] == "cerca_prodotto"
    assert funzione["description"] == "Cerca un prodotto."
    assert funzione["parameters"]["properties"] == SCHEMA_NOME["properties"]
    assert funzione["parameters"]["required"] == ["nome"]


def test_strumenti_prodotti():
    assert STRUMENTI_PRODOTTI == {"cerca_prodotto", "verifica_allergeni", "confronta_prodotti"}
