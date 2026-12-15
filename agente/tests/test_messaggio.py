"""POST /messaggio: formato della richiesta, della risposta e degli errori (contratto messaggi, decisione 0011)."""

import pytest
from pydantic import ValidationError

from agente.modelli import Fonte, Risposta
from agente.risposte_fisse import PAROLE_CHIAVE

RICHIESTA_VALIDA = {
    "messaggio": "Questi biscotti contengono latte?",
    "cronologia": [
        {"ruolo": "utente", "testo": "Sono allergico alla frutta a guscio. Cerca i biscotti frollini."},
        {"ruolo": "assistente", "testo": "Ho trovato **Biscotti frollini**..."},
    ],
}

CAMPI_RISPOSTA = {"risposta", "fonti", "strumenti", "citazioni_scartate", "limite_raggiunto"}


@pytest.fixture(autouse=True)
def agente_finto(monkeypatch):
    # Questi test provano il contratto con le risposte fisse; il grafo vero è in test_api_grafo.py.
    monkeypatch.setenv("AGENTE_FINTO", "1")


def _errore(risposta, stato_http: int, codice: str) -> None:
    assert risposta.status_code == stato_http
    corpo = risposta.json()
    assert set(corpo) == {"errore"}
    assert corpo["errore"]["codice"] == codice
    assert corpo["errore"]["messaggio"]


def test_risposta_ha_tutti_i_campi_del_contratto(client):
    risposta = client.post("/messaggio", json=RICHIESTA_VALIDA)
    assert risposta.status_code == 200
    corpo = risposta.json()
    assert set(corpo) == CAMPI_RISPOSTA
    Risposta.model_validate(corpo)


def test_fonti_citate_nel_testo(client):
    corpo = client.post("/messaggio", json=RICHIESTA_VALIDA).json()
    assert corpo["fonti"]
    for fonte in corpo["fonti"]:
        assert f"[{fonte['numero']}]" in corpo["risposta"]


def test_fonte_senza_direttiva_ammessa():
    # Passaggi delle parti introduttive: titolo_direttiva null in ricerca.md, quindi direttiva null nella fonte.
    fonte = Fonte(numero=1, documento="Linee guida", direttiva=None, sezione="Introduzione", pagina=9)
    assert fonte.model_dump()["direttiva"] is None


def test_fonte_richiede_il_campo_direttiva():
    # null è ammesso, ma il campo c'è sempre: l'interfaccia non deve gestire la sua assenza.
    with pytest.raises(ValidationError):
        Fonte(numero=1, documento="Linee guida", sezione="Introduzione")


def test_cronologia_vuota_accettata(client):
    risposta = client.post("/messaggio", json={"messaggio": "Ciao", "cronologia": []})
    assert risposta.status_code == 200


def test_campi_in_piu_ignorati(client):
    risposta = client.post("/messaggio", json={**RICHIESTA_VALIDA, "conversazione_id": 7})
    assert risposta.status_code == 200


@pytest.mark.parametrize(
    "corpo",
    [
        {"cronologia": []},  # messaggio mancante
        {"messaggio": "", "cronologia": []},  # messaggio vuoto
        {"messaggio": "   ", "cronologia": []},  # solo spazi
        {"messaggio": "Ciao"},  # cronologia mancante
        {"messaggio": "Ciao", "cronologia": [{"ruolo": "sistema", "testo": "x"}]},  # ruolo sconosciuto
        {"messaggio": "Ciao", "cronologia": [{"ruolo": "utente"}]},  # testo mancante
        {"messaggio": 3, "cronologia": []},  # tipo sbagliato
    ],
)
def test_richiesta_non_valida(client, corpo):
    _errore(client.post("/messaggio", json=corpo), 422, "richiesta_non_valida")


def test_json_malformato(client):
    risposta = client.post("/messaggio", content=b"{non json", headers={"Content-Type": "application/json"})
    _errore(risposta, 422, "richiesta_non_valida")


def test_messaggio_di_errore_indica_il_campo(client):
    risposta = client.post("/messaggio", json={"messaggio": "", "cronologia": []})
    assert "messaggio" in risposta.json()["errore"]["messaggio"]


# --- PROVVISORIO: casi provocati con le parole chiave (spariscono con il ciclo vero) ---


@pytest.mark.parametrize(
    ("parola", "stato_http", "codice"),
    [
        ("#errore-modello", 503, "modello_non_raggiungibile"),
        ("#tempo-scaduto", 504, "tempo_scaduto"),
        ("#errore-interno", 500, "errore_interno"),
    ],
)
def test_parole_chiave_errori(client, parola, stato_http, codice):
    _errore(client.post("/messaggio", json={"messaggio": f"prova {parola}", "cronologia": []}), stato_http, codice)


def test_parola_chiave_limite(client):
    corpo = client.post("/messaggio", json={"messaggio": "#limite", "cronologia": []}).json()
    assert corpo["limite_raggiunto"] is True


def test_parola_chiave_mcp_giu(client):
    corpo = client.post("/messaggio", json={"messaggio": "#mcp-giu", "cronologia": []}).json()
    guasti = [s for s in corpo["strumenti"] if s["esito"] == "errore"]
    assert guasti and guasti[0]["codice"] == "strumento_non_disponibile"
    assert guasti[0]["risultato"] is None


def test_parola_chiave_vuoto(client):
    corpo = client.post("/messaggio", json={"messaggio": "#vuoto", "cronologia": []}).json()
    assert corpo["strumenti"][0]["esito"] == "vuoto"
    assert corpo["strumenti"][0]["codice"] == "nessun_prodotto"


def test_parola_chiave_citazione_scartata(client):
    corpo = client.post("/messaggio", json={"messaggio": "#citazione-scartata", "cronologia": []}).json()
    assert corpo["citazioni_scartate"] == [4]


def test_tutte_le_parole_chiave_gestite(client):
    # Ogni parola chiave documentata produce una risposta diversa da quella d'esempio.
    esempio = client.post("/messaggio", json={"messaggio": "ciao", "cronologia": []})
    for parola in PAROLE_CHIAVE:
        risposta = client.post("/messaggio", json={"messaggio": parola, "cronologia": []})
        assert (risposta.status_code, risposta.json()) != (esempio.status_code, esempio.json()), parola
