"""API del back-end, con agente simulato e archivio in memoria o su PostgreSQL di prova."""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from backend.agente_remoto import FUORI_TEMPO, NON_CONFORME, NON_RAGGIUNGIBILE, ErroreAgente, RispostaAgente
from backend.app import (
    CHAT_NON_TROVATA,
    CHAT_OCCUPATA,
    DATABASE_GIU,
    ERRORE_INTERNO,
    TITOLO_PREDEFINITO,
    TURNO_SCADUTO,
    crea_app,
    titolo_da_domanda,
)
from backend.archivio import ErroreDatabase
from finti import ArchivioGiu, ArchivioMemoria

FONTE = {"numero": 1, "documento": "Linee guida CREA 2018", "direttiva": "2", "sezione": "2.1", "pagina": 40,
         "url": None, "estratto": "Più frutta e verdura 🍎"}
STRUMENTO = {"nome": "cerca_linee_guida", "argomenti": {"testo": "frutta", "limite": 3}, "esito": "ok",
             "codice": None, "durata_ms": 12, "risultato": {"passaggi": [1, None, True]}}
RISPOSTA = RispostaAgente("Secondo le linee guida [1] è consigliata.", [FONTE], [STRUMENTO], True)
MANCANTI = ["999999", "0", "-1", str(2**63), "1" + "0" * 30]


def semplice(testo):
    return RispostaAgente(testo, [], [], False)


class AgenteProgrammato:
    """Restituisce gli esiti in ordine (o solleva l'eccezione) e registra le chiamate.

    passi: testi passati ad al_passo prima di ogni esito, come fa l'agente vero con le righe "passo".
    """

    def __init__(self, *esiti, passi=()):
        self.esiti = list(esiti)
        self.passi = list(passi)
        self.chiamate = []

    def invia(self, messaggio, cronologia, al_passo=lambda _testo: None):
        self.chiamate.append((messaggio, cronologia))
        for testo in self.passi:
            al_passo(testo)
        esito = self.esiti.pop(0)
        if isinstance(esito, Exception):
            raise esito
        return esito


class AgenteBloccato:
    """Non risponde finché il test non dà il via; prima passa ad al_passo i passi dati."""

    def __init__(self, passi=()):
        self.chiamate = 0
        self.passi = list(passi)
        self.arrivata = threading.Event()
        self.via = threading.Event()

    def invia(self, messaggio, cronologia, al_passo=lambda _testo: None):
        self.chiamate += 1
        for testo in self.passi:
            al_passo(testo)
        self.arrivata.set()
        assert self.via.wait(10)
        return semplice("fatto")


def cliente_con(archivio, agente):
    # Senza raise_server_exceptions=False gli errori imprevisti arriverebbero al test, non come risposta 500.
    return TestClient(crea_app(archivio, agente), raise_server_exceptions=False)


def nuova(cliente):
    return cliente.post("/chat").json()["id"]


def invia(cliente, chat_id, testo="domanda"):
    return cliente.post(f"/chat/{chat_id}/messaggi", json={"messaggio": testo})


def leggi(cliente, chat_id):
    return cliente.get(f"/chat/{chat_id}").json()


def ruoli_e_testi(cliente, chat_id):
    return [(m["ruolo"], m["testo"]) for m in leggi(cliente, chat_id)["messaggi"]]


@pytest.fixture
def cliente():
    return cliente_con(ArchivioMemoria(180), AgenteProgrammato(RISPOSTA))


# ---------------- Conversazioni ----------------


def test_crea_elenca_e_legge(archivio):
    cliente = cliente_con(archivio, AgenteProgrammato(RISPOSTA))
    r = cliente.post("/chat")
    assert r.status_code == 201
    assert set(r.json()) == {"id", "titolo", "creata"}
    assert r.json()["titolo"] == TITOLO_PREDEFINITO
    prima, seconda = r.json()["id"], nuova(cliente)
    invia(cliente, prima)

    r = cliente.get("/chat")
    assert r.status_code == 200
    assert [v["id"] for v in r.json()] == [prima, seconda]
    assert [v["ultimo_messaggio"] is None for v in r.json()] == [False, True]
    assert set(r.json()[0]) == {"id", "titolo", "creata", "ultimo_messaggio"}

    r = cliente.get(f"/chat/{seconda}")
    assert r.status_code == 200
    assert set(r.json()) == {"id", "titolo", "creata", "in_corso", "messaggi"}
    assert (r.json()["in_corso"], r.json()["messaggi"]) == (False, [])


def test_rinomina_e_il_titolo_resta_dopo_un_messaggio(archivio):
    cliente = cliente_con(archivio, AgenteProgrammato(RISPOSTA))
    chat = nuova(cliente)
    r = cliente.patch(f"/chat/{chat}", json={"titolo": "  Colazione 🥛  "})
    assert r.status_code == 200
    assert (r.json()["id"], r.json()["titolo"]) == (chat, "Colazione 🥛")
    invia(cliente, chat)
    assert leggi(cliente, chat)["titolo"] == "Colazione 🥛"


@pytest.mark.parametrize("titolo, atteso", [("a", 200), ("a" * 100, 200), (" " + "a" * 100 + "\n", 200), ("a" * 101, 422),
                                            ("", 422), ("   ", 422), ("\x1c", 422), ("a\x00b", 422)])
def test_limiti_del_titolo(cliente, titolo, atteso):
    r = cliente.patch(f"/chat/{nuova(cliente)}", json={"titolo": titolo})
    assert r.status_code == atteso
    if atteso == 422:
        assert set(r.json()) == {"errore"}


def test_elimina(archivio):
    cliente = cliente_con(archivio, AgenteProgrammato(RISPOSTA))
    chat = nuova(cliente)
    invia(cliente, chat)
    r = cliente.delete(f"/chat/{chat}")
    assert (r.status_code, r.content) == (204, b"")
    assert cliente.get(f"/chat/{chat}").status_code == 404
    assert cliente.get("/chat").json() == []


@pytest.mark.parametrize("chat_id", MANCANTI)
@pytest.mark.parametrize("metodo, coda, corpo", [("GET", "", None), ("PATCH", "", {"titolo": "x"}), ("DELETE", "", None),
                                                 ("POST", "/messaggi", {"messaggio": "x"})])
def test_chat_inesistente(archivio, metodo, coda, corpo, chat_id):
    agente = AgenteProgrammato()
    r = cliente_con(archivio, agente).request(metodo, f"/chat/{chat_id}{coda}", json=corpo)
    assert (r.status_code, r.json()) == (404, {"errore": CHAT_NON_TROVATA})
    assert agente.chiamate == []


# ---------------- Invio riuscito ----------------


def test_invio_riuscito(archivio):
    cliente = cliente_con(archivio, AgenteProgrammato(RISPOSTA))
    chat = nuova(cliente)
    r = invia(cliente, chat, "  Quanta frutta? 🍎 ")
    assert r.status_code == 200
    domanda, risposta = r.json()["domanda"], r.json()["risposta"]
    assert domanda.pop("data") <= risposta.pop("data")
    assert domanda == {"ruolo": "utente", "testo": "Quanta frutta? 🍎", "fonti": [], "strumenti": [],
                       "limite_raggiunto": False}
    assert risposta == {"ruolo": "assistente", "testo": RISPOSTA.risposta, "fonti": [FONTE], "strumenti": [STRUMENTO],
                        "limite_raggiunto": True}
    # La rilettura dà le stesse cose: è quello che vede la pagina dopo un riavvio.
    riletta = leggi(cliente, chat)
    assert riletta["messaggi"] == [r.json()["domanda"], r.json()["risposta"]]
    assert (riletta["titolo"], riletta["in_corso"]) == ("Quanta frutta? 🍎", False)


def test_agente_riceve_solo_la_chat_scelta(archivio):
    agente = AgenteProgrammato(*[semplice(f"r{i}") for i in range(1, 5)])
    cliente = cliente_con(archivio, agente)
    a, b = nuova(cliente), nuova(cliente)
    for chat, testo in [(a, "a1"), (b, "b1"), (a, "a2"), (b, "b2")]:
        assert invia(cliente, chat, testo).status_code == 200

    def coppia(domanda, risposta):
        return [{"ruolo": "utente", "testo": domanda}, {"ruolo": "assistente", "testo": risposta}]

    assert agente.chiamate == [("a1", []), ("b1", []), ("a2", coppia("a1", "r1")), ("b2", coppia("b1", "r2"))]


@pytest.mark.parametrize("domanda, titolo", [
    ("Corta", "Corta"),
    ("  Su   più\nrighe ", "Su più righe"),
    ("a" * 50, "a" * 50),
    ("a" * 51, "a" * 50 + "…"),
    ("a" * 49 + " bcd", "a" * 49 + "…"),
])
def test_titolo_da_domanda(domanda, titolo):
    assert titolo_da_domanda(domanda) == titolo


# ---------------- Invio fallito ----------------


@pytest.mark.parametrize("errore", [ErroreAgente(503, NON_RAGGIUNGIBILE), ErroreAgente(504, FUORI_TEMPO),
                                    ErroreAgente(502, NON_CONFORME)])
def test_errore_dell_agente(archivio, errore):
    agente = AgenteProgrammato(errore, semplice("eccomi"))
    cliente = cliente_con(archivio, agente)
    chat = nuova(cliente)
    r = invia(cliente, chat, "prima")
    assert (r.status_code, r.json()) == (errore.stato, {"errore": str(errore)})
    assert ruoli_e_testi(cliente, chat) == [("utente", "prima"), ("errore", str(errore))]
    assert leggi(cliente, chat)["in_corso"] is False

    assert invia(cliente, chat, "seconda").status_code == 200
    # La domanda fallita non ha risposta: non arriva all'agente.
    assert agente.chiamate[-1] == ("seconda", [])


def test_eccezione_imprevista(archivio, caplog):
    agente = AgenteProgrammato(RuntimeError("segreto interno"), semplice("eccomi"))
    cliente = cliente_con(archivio, agente)
    chat = nuova(cliente)
    r = invia(cliente, chat, "prima")
    assert (r.status_code, r.json()) == (500, {"errore": ERRORE_INTERNO})
    assert "segreto interno" not in r.text
    assert "segreto interno" in caplog.text  # nei log sì, serve a chi sviluppa
    assert ruoli_e_testi(cliente, chat) == [("utente", "prima"), ("errore", ERRORE_INTERNO)]
    assert leggi(cliente, chat)["in_corso"] is False
    assert invia(cliente, chat).status_code == 200


def test_risposta_che_il_database_rifiuta_libera_la_chat(archivio_postgres):
    # AgenteRemoto la scarterebbe prima: qui si prova che un errore SQL non lascia la chat occupata.
    cliente = cliente_con(archivio_postgres, AgenteProgrammato(semplice("a\x00b"), semplice("eccomi")))
    chat = nuova(cliente)
    assert invia(cliente, chat, "prima").json() == {"errore": ERRORE_INTERNO}
    assert ruoli_e_testi(cliente, chat) == [("utente", "prima"), ("errore", ERRORE_INTERNO)]
    assert invia(cliente, chat).status_code == 200


def test_errore_imprevisto_fuori_dall_invio():
    class Rotto(ArchivioMemoria):
        def elenca(self):
            raise RuntimeError("segreto interno")

    r = cliente_con(Rotto(180), AgenteProgrammato()).get("/chat")
    assert (r.status_code, r.json()) == (500, {"errore": ERRORE_INTERNO})


@pytest.mark.parametrize("esito", [RISPOSTA, ErroreAgente(504, FUORI_TEMPO), RuntimeError("boh")])
def test_turno_scaduto(archivio_scadenza_zero, esito):
    cliente = cliente_con(archivio_scadenza_zero, AgenteProgrammato(esito))
    chat = nuova(cliente)
    r = invia(cliente, chat, "prima")
    assert (r.status_code, r.json()) == (409, {"errore": TURNO_SCADUTO})
    assert ruoli_e_testi(cliente, chat) == [("utente", "prima")]


# ---------------- Due richieste insieme ----------------


def test_turno_aperto(archivio):
    agente = AgenteBloccato()
    cliente = cliente_con(archivio, agente)
    chat, altra = nuova(cliente), nuova(cliente)
    with ThreadPoolExecutor() as fili:
        primo = fili.submit(invia, cliente, chat, "prima")
        try:
            assert agente.arrivata.wait(10)
            assert leggi(cliente, chat)["in_corso"] is True
            for r in (invia(cliente, chat, "seconda"), cliente.delete(f"/chat/{chat}")):
                assert (r.status_code, r.json()) == (409, {"errore": CHAT_OCCUPATA})
            # Durante l'attesa il resto funziona.
            assert cliente.patch(f"/chat/{chat}", json={"titolo": "nuovo"}).status_code == 200
            assert cliente.delete(f"/chat/{altra}").status_code == 204
            assert agente.chiamate == 1
        finally:
            agente.via.set()
        assert primo.result(10).status_code == 200
    assert ruoli_e_testi(cliente, chat) == [("utente", "prima"), ("assistente", "fatto")]


def test_invii_simultanei_una_sola_domanda(archivio):
    agente = AgenteBloccato()
    cliente = cliente_con(archivio, agente)
    chat = nuova(cliente)
    with ThreadPoolExecutor(4) as fili:
        invii = [fili.submit(invia, cliente, chat, f"d{i}") for i in range(4)]
        try:
            assert agente.arrivata.wait(10)
            # Le altre tre finiscono mentre l'agente è ancora fermo.
            while sum(f.done() for f in invii) < 3:
                threading.Event().wait(0.01)
        finally:
            agente.via.set()
        assert sorted(f.result(10).status_code for f in invii) == [200, 409, 409, 409]
    assert agente.chiamate == 1
    assert [ruolo for ruolo, _ in ruoli_e_testi(cliente, chat)] == ["utente", "assistente"]


# ---------------- Database giù ----------------


@pytest.mark.parametrize("metodo, percorso, corpo", [
    ("POST", "/chat", None), ("GET", "/chat", None), ("GET", "/chat/1", None), ("PATCH", "/chat/1", {"titolo": "x"}),
    ("DELETE", "/chat/1", None), ("POST", "/chat/1/messaggi", {"messaggio": "x"}),
])
def test_database_giu(metodo, percorso, corpo):
    agente = AgenteProgrammato()
    r = cliente_con(ArchivioGiu(), agente).request(metodo, percorso, json=corpo)
    assert (r.status_code, r.json()) == (503, {"errore": DATABASE_GIU})
    assert agente.chiamate == []


@pytest.mark.parametrize("esito", [RISPOSTA, ErroreAgente(504, FUORI_TEMPO), RuntimeError("boh")])
def test_database_che_cade_durante_il_turno(esito):
    class CadeAMeta(ArchivioMemoria):
        def _termina(self, *argomenti):
            raise ErroreDatabase("connessione persa")

    cliente = cliente_con(CadeAMeta(180), AgenteProgrammato(esito))
    chat = nuova(cliente)
    r = invia(cliente, chat)
    assert (r.status_code, r.json()) == (503, {"errore": DATABASE_GIU})


# ---------------- Dati non validi ----------------


@pytest.mark.parametrize("messaggio, atteso", [
    ("x", 200), ("a" * 4000, 200), ("🍎" * 4000, 200), (" " + "a" * 4000 + "\n", 200),
    ("a" * 4001, 422), ("", 422), (" \n\t ", 422), ("\x1c", 422), ("a\x00b", 422),
], ids=lambda v: ascii(v)[:20])
def test_limiti_del_messaggio(archivio, messaggio, atteso):
    agente = AgenteProgrammato(RISPOSTA)
    cliente = cliente_con(archivio, agente)
    chat = nuova(cliente)
    r = invia(cliente, chat, messaggio)
    assert r.status_code == atteso
    if atteso == 422:
        assert set(r.json()) == {"errore"}
        assert agente.chiamate == []
        assert ruoli_e_testi(cliente, chat) == []


@pytest.mark.parametrize("testo", [r"mezza \ud83d emoji", r"\udc4d", r"nul \u0000 qui"])
@pytest.mark.parametrize("metodo, coda, campo", [("POST", "/messaggi", "messaggio"), ("PATCH", "", "titolo")])
def test_caratteri_che_postgres_rifiuta(archivio, metodo, coda, campo, testo):
    cliente = cliente_con(archivio, AgenteProgrammato())
    chat = nuova(cliente)
    r = cliente.request(metodo, f"/chat/{chat}{coda}", content=f'{{"{campo}": "{testo}"}}',
                        headers={"Content-Type": "application/json"})
    assert r.status_code == 422
    assert "caratteri non validi" in r.json()["errore"]
    assert ruoli_e_testi(cliente, chat) == []


@pytest.mark.parametrize("corpo, atteso, motivo", [
    (b"", 422, "manca il corpo"),
    (b"{", 422, "JSON"),
    (b"[]", 422, "oggetto JSON"),
    (b'"ciao"', 422, "oggetto JSON"),
    (b"null", 422, "oggetto JSON"),
    (b"{}", 422, "manca il campo «messaggio»"),
    (b'{"messaggio": null}', 422, "deve essere un testo"),
    (b'{"messaggio": 5}', 422, "deve essere un testo"),
    (b'{"messaggio": " "}', 422, "non può essere vuoto"),
    (b'{"messaggio": "' + b"a" * 4001 + b'"}', 422, "4000"),
    (b'{"messaggio": "\xff"}', 400, "non leggibile"),
    (b"[" * 100_000, 400, "non leggibile"),
], ids=lambda v: ascii(v)[:20])  # id corti: Windows limita la variabile d'ambiente usata da pytest
def test_corpo_non_valido(cliente, corpo, atteso, motivo):
    r = cliente.post(f"/chat/{nuova(cliente)}/messaggi", content=corpo, headers={"Content-Type": "application/json"})
    assert r.status_code == atteso
    assert set(r.json()) == {"errore"}
    assert motivo in r.json()["errore"]


@pytest.mark.parametrize("chat_id", ["abc", "1.5", "9" * 5000])
def test_id_non_numerico(cliente, chat_id):
    r = cliente.get(f"/chat/{chat_id}")
    assert r.status_code == 422
    assert "numero intero" in r.json()["errore"]


@pytest.mark.parametrize("metodo, percorso, atteso", [("GET", "/inventata", 404), ("PUT", "/chat", 405)])
def test_percorso_o_metodo_sbagliato(cliente, metodo, percorso, atteso):
    r = cliente.request(metodo, percorso)
    assert r.status_code == atteso
    assert set(r.json()) == {"errore"}
    if atteso == 405:
        assert "allow" in r.headers


# ---------------- Salute, documentazione, formato ----------------


def test_salute_anche_con_database_giu():
    r = cliente_con(ArchivioGiu(), AgenteProgrammato()).get("/salute")
    assert (r.status_code, r.json()) == (200, {"stato": "ok"})


def test_documentazione(cliente):
    assert cliente.get("/docs").status_code == 200
    assert cliente.get("/openapi.json").status_code == 200


def test_openapi_descrive_rotte_errori_e_campi(cliente):
    schema = cliente.get("/openapi.json").json()
    rotte = {(metodo.upper(), p): set(o["responses"]) for p, v in schema["paths"].items() for metodo, o in v.items()}
    assert rotte == {
        ("POST", "/chat"): {"201", "503"},
        ("GET", "/chat"): {"200", "503"},
        ("GET", "/chat/{chat_id}"): {"200", "404", "422", "503"},
        ("PATCH", "/chat/{chat_id}"): {"200", "400", "404", "422", "503"},
        ("DELETE", "/chat/{chat_id}"): {"204", "404", "409", "422", "503"},
        ("POST", "/chat/{chat_id}/messaggi"): {"200", "400", "404", "409", "422", "500", "502", "503", "504"},
        ("GET", "/chat/{chat_id}/avanzamento"): {"200", "422"},
        ("GET", "/salute"): {"200"},
    }
    schemi = schema["components"]["schemas"]
    assert set(schemi["Fonte"]["properties"]) == set(FONTE)
    assert set(schemi["StrumentoUsato"]["properties"]) == set(STRUMENTO)
    assert schemi["StrumentoUsato"]["properties"]["esito"]["enum"] == ["ok", "vuoto", "errore"]
    assert schemi["Messaggio"]["properties"]["ruolo"]["enum"] == ["utente", "assistente", "errore"]
    testo = schemi["RichiestaMessaggio"]["properties"]["messaggio"]
    assert (testo["minLength"], testo["maxLength"]) == (1, 4000)
    # Gli errori hanno la nostra forma, non quella predefinita di FastAPI.
    assert "HTTPValidationError" not in schemi


def test_utf8_dichiarato(cliente):
    # Senza charset, Invoke-RestMethod di PowerShell 5.1 legge male le lettere accentate.
    assert cliente.get("/chat").headers["content-type"] == "application/json; charset=utf-8"
    assert cliente.get("/chat/999").headers["content-type"] == "application/json; charset=utf-8"


def test_citazioni_scartate_nel_log(caplog):
    # Issue #55: si vede che l'agente ha tolto citazioni non verificate (utile per il rapporto).
    esito = RispostaAgente("Testo [1].", [FONTE], [STRUMENTO], False, citazioni_scartate=(4, 7))
    cliente = cliente_con(ArchivioMemoria(180), AgenteProgrammato(esito))
    with caplog.at_level(logging.INFO, logger="backend"):
        assert invia(cliente, nuova(cliente)).status_code == 200
    assert "citazioni scartate dall'agente: [4, 7]" in caplog.text


def test_nessuna_riga_senza_citazioni_scartate(cliente, caplog):
    with caplog.at_level(logging.INFO, logger="backend"):
        assert invia(cliente, nuova(cliente)).status_code == 200
    assert "citazioni scartate" not in caplog.text


def test_i_log_non_contengono_le_domande(cliente, caplog):
    with caplog.at_level(logging.DEBUG, logger="backend"):
        invia(cliente, nuova(cliente), "sono celiaco")
    assert "richiesta" in caplog.text
    assert "celiaco" not in caplog.text


# ---------------- Avanzamento: ultimo passo dell'agente (Issue #68) ----------------


def avanzamento(cliente, chat_id):
    r = cliente.get(f"/chat/{chat_id}/avanzamento")
    assert r.status_code == 200
    return r.json()


def test_avanzamento_durante_il_turno(archivio):
    agente = AgenteBloccato(passi=["Leggo la domanda", "Cerco nelle linee guida"])
    cliente = cliente_con(archivio, agente)
    chat, altra = nuova(cliente), nuova(cliente)
    with ThreadPoolExecutor(1) as fili:
        invio = fili.submit(invia, cliente, chat)
        try:
            assert agente.arrivata.wait(10)
            # Un passo alla volta: l'ultimo ha preso il posto del primo. Le altre chat non lo vedono.
            assert avanzamento(cliente, chat) == {"passo": "Cerco nelle linee guida"}
            assert avanzamento(cliente, altra) == {"passo": None}
        finally:
            agente.via.set()
        assert invio.result(10).status_code == 200
    assert avanzamento(cliente, chat) == {"passo": None}


@pytest.mark.parametrize("esito", [ErroreAgente(503, NON_RAGGIUNGIBILE), RuntimeError("boh")])
def test_avanzamento_cancellato_anche_dopo_un_errore(archivio, esito):
    cliente = cliente_con(archivio, AgenteProgrammato(esito, passi=["Leggo la domanda"]))
    chat = nuova(cliente)
    assert invia(cliente, chat).status_code in (500, 503)
    assert avanzamento(cliente, chat) == {"passo": None}


@pytest.mark.parametrize("esito", [RISPOSTA, ErroreAgente(504, FUORI_TEMPO)])
def test_avanzamento_cancellato_se_il_database_cade(esito):
    class CadeAMeta(ArchivioMemoria):
        def _termina(self, *argomenti):
            raise ErroreDatabase("connessione persa")

    cliente = cliente_con(CadeAMeta(180), AgenteProgrammato(esito, passi=["Controllo la risposta"]))
    chat = nuova(cliente)
    assert invia(cliente, chat).status_code == 503
    assert avanzamento(cliente, chat) == {"passo": None}


def test_avanzamento_cancellato_se_il_turno_e_scaduto(archivio_scadenza_zero):
    cliente = cliente_con(archivio_scadenza_zero, AgenteProgrammato(RISPOSTA, passi=["Controllo la risposta"]))
    chat = nuova(cliente)
    assert invia(cliente, chat).status_code == 409
    assert avanzamento(cliente, chat) == {"passo": None}


def test_avanzamento_di_chat_sconosciuta_senza_database():
    # Legge solo la memoria: una domanda al secondo non pesa sul database e non fallisce se è giù.
    cliente = cliente_con(ArchivioGiu(), AgenteProgrammato())
    assert avanzamento(cliente, 999999) == {"passo": None}


def test_avanzamento_id_non_numerico(cliente):
    r = cliente.get("/chat/abc/avanzamento")
    assert r.status_code == 422 and "numero intero" in r.json()["errore"]


def test_i_log_non_contengono_i_passi(caplog):
    # I passi possono ripetere ciò che l'utente ha chiesto: come le domande, non vanno nei log.
    cliente = cliente_con(ArchivioMemoria(180), AgenteProgrammato(RISPOSTA, passi=["Cerco il prodotto «nutella»"]))
    chat = nuova(cliente)
    with caplog.at_level(logging.DEBUG, logger="backend"):
        assert invia(cliente, chat, "x").status_code == 200
        avanzamento(cliente, chat)
    assert "nutella" not in caplog.text
