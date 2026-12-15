"""Testi dei passi del turno (docs/agente/specifica-avanzamento.md, punto 4)."""

from langchain_core.messages import AIMessage

# Importata con un altro nome: pytest raccoglierebbe come test una funzione che comincia per "test" (anche "testo...").
from agente.passi import Passo, passi_avvio_server, passi_dopo
from agente.passi import testo_strumento as frase_strumento
from finti import chiamata
from test_grafo import IMPOSTAZIONI


# --- Testi degli strumenti ---------------------------------------------------------------------

def test_testo_dei_quattro_strumenti():
    assert frase_strumento("cerca_prodotto", {"nome": "nutella"}) == "Cerco il prodotto «nutella»"
    assert frase_strumento("verifica_allergeni", {"codice_a_barre": "1", "allergeni": ["latte"]}) == "Verifico gli allergeni"
    assert frase_strumento("confronta_prodotti", {"codici_a_barre": ["1", "2"]}) == "Confronto tra i prodotti disponibili"
    assert frase_strumento("cerca_linee_guida", {"query": "zuccheri"}) == "Cerco nelle linee guida"


def test_cerca_prodotto_senza_nome_usa_il_codice():
    assert frase_strumento("cerca_prodotto", {"codice_a_barre": "8000500310427"}) == "Cerco il prodotto «8000500310427»"
    assert frase_strumento("cerca_prodotto", {}) == "Cerco il prodotto"
    assert frase_strumento("cerca_prodotto", {"nome": ""}) == "Cerco il prodotto"


def test_argomento_non_testo_non_fa_fallire():
    assert frase_strumento("cerca_prodotto", {"nome": 42}) == "Cerco il prodotto «42»"
    assert frase_strumento("cerca_prodotto", {"nome": None}) == "Cerco il prodotto"
    assert frase_strumento("cerca_prodotto", {"nome": ["a"]}) == "Cerco il prodotto"


def test_argomento_su_una_riga_e_tagliato():
    assert frase_strumento("cerca_prodotto", {"nome": "a\n  b"}) == "Cerco il prodotto «a b»"

    testo = frase_strumento("cerca_prodotto", {"nome": "x" * 80})
    argomento = testo.removeprefix("Cerco il prodotto «").removesuffix("»")
    assert len(argomento) == 60
    assert argomento == "x" * 59 + "…"


def test_argomento_di_60_caratteri_resta_intero():
    assert frase_strumento("cerca_prodotto", {"nome": "y" * 60}) == f"Cerco il prodotto «{'y' * 60}»"


def test_strumento_sconosciuto():
    assert frase_strumento("pesa", {}) == "Uso lo strumento «pesa»"


# --- Server non disponibili ---------------------------------------------------------------------

def test_passi_avvio_server():
    assert passi_avvio_server(["mcp_prodotti", "mcp_linee_guida", "altro"]) == [
        Passo("avvio", "Strumenti dei prodotti non disponibili: proseguo senza"),
        Passo("avvio", "Linee guida non disponibili: proseguo senza"),
        Passo("avvio", "Servizio «altro» non disponibile: proseguo senza"),
    ]
    assert passi_avvio_server([]) == []


# --- Passi dopo ogni nodo -----------------------------------------------------------------------

def test_passi_dopo_router():
    assert passi_dopo("router", {"ambito": "fuori_ambito"}, IMPOSTAZIONI) == [
        Passo("rifiuto", "La richiesta è fuori ambito: preparo la risposta")
    ]
    assert passi_dopo("router", {"ambito": "in_ambito"}, IMPOSTAZIONI) == [
        Passo("ragionamento", "Scelgo come rispondere")
    ]


def test_passi_dopo_agente_con_strumento():
    stato = {"messaggi": [chiamata("cerca_prodotto", {"nome": "nutella"})], "iterazioni": 1}
    assert passi_dopo("agente", stato, IMPOSTAZIONI) == [Passo("strumento", "Cerco il prodotto «nutella»")]


def test_passi_dopo_agente_con_due_strumenti_nell_ordine():
    messaggio = AIMessage(content="", tool_calls=[
        {"name": "cerca_prodotto", "args": {"nome": "nutella"}, "id": "c1", "type": "tool_call"},
        {"name": "cerca_linee_guida", "args": {"query": "zuccheri"}, "id": "c2", "type": "tool_call"},
    ])
    assert passi_dopo("agente", {"messaggi": [messaggio], "iterazioni": 1}, IMPOSTAZIONI) == [
        Passo("strumento", "Cerco il prodotto «nutella»"),
        Passo("strumento", "Cerco nelle linee guida"),
    ]


def test_passi_dopo_agente_all_ultima_iterazione_annunciano_il_limite():
    stato = {"messaggi": [chiamata("cerca_prodotto", {"nome": "nutella"})], "iterazioni": IMPOSTAZIONI.max_iterazioni}
    assert passi_dopo("agente", stato, IMPOSTAZIONI) == [Passo("limite", "Raggiunto il limite di iterazioni")]


def test_passi_dopo_agente_senza_strumenti():
    stato = {"messaggi": [AIMessage("Ecco la risposta.")], "iterazioni": 1}
    assert passi_dopo("agente", stato, IMPOSTAZIONI) == [Passo("revisione", "Controllo la risposta")]


def test_passi_dopo_strumenti_e_revisore():
    assert passi_dopo("strumenti", {}, IMPOSTAZIONI) == [
        Passo("ragionamento", "Leggo i risultati e preparo la risposta")
    ]
    assert passi_dopo("revisore", {"motivo_revisione": "manca la citazione"}, IMPOSTAZIONI) == [
        Passo("correzione", "Correggo la risposta")
    ]
    assert passi_dopo("revisore", {"motivo_revisione": None}, IMPOSTAZIONI) == []


def test_nessun_passo_dopo_riassunto_rifiuto_e_limite():
    for nodo in ("riassunto", "rifiuto", "limite"):
        assert passi_dopo(nodo, {}, IMPOSTAZIONI) == []
