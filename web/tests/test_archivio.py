"""Archivio delle conversazioni: stesse prove in memoria e su PostgreSQL."""

import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest

from backend.agente_remoto import RispostaAgente
from backend.archivio import ArchivioPostgres, ChatOccupata, ErroreDatabase, MessaggioSalvato, connetti, coppie_completate
from backend.configurazione import ParametriDatabase

RISPOSTA = RispostaAgente(
    risposta="Il prodotto contiene latte. Verifica sempre l'etichetta 🥛 100%",
    fonti=[{"documento": "Linee guida CREA 2018", "sezione": "1.2", "pagina": 12, "punteggio": 0.83}],
    strumenti=[{"nome": "verifica_allergeni", "argomenti": {"codice": "800", "altri": [1, None, True]},
                "esito": "ok", "durata_ms": 15}],
    limite_raggiunto=True,
)
INESISTENTI = [999_999, 0, -1, 2**63, 10**30]


def turno_riuscito(archivio, chat_id, domanda="domanda", risposta=RISPOSTA):
    turno = archivio.inizia_turno(chat_id, domanda, "titolo auto")
    return archivio.concludi(chat_id, turno.turno_id, risposta)


def ruoli(archivio, chat_id):
    return [m.ruolo for m in archivio.leggi(chat_id)[1]]


# --- Memoria dell'agente ---


def messaggio(ruolo, testo):
    return MessaggioSalvato(ruolo, testo, [], [], False, datetime.now(UTC))


def test_coppie_completate():
    messaggi = [messaggio(r, t) for r, t in [
        ("utente", "d1"), ("assistente", "r1"),
        ("utente", "fallita"), ("errore", "no"),
        ("utente", "scaduta"),
        ("utente", "d2"), ("assistente", "r2"),
        ("utente", "in fondo"),
    ]]
    assert coppie_completate(messaggi) == [
        {"ruolo": "utente", "testo": "d1"}, {"ruolo": "assistente", "testo": "r1"},
        {"ruolo": "utente", "testo": "d2"}, {"ruolo": "assistente", "testo": "r2"},
    ]


def test_coppie_completate_senza_messaggi():
    assert coppie_completate([]) == []


def test_coppie_risposta_dopo_errore_esclusa():
    assert coppie_completate([messaggio("utente", "d"), messaggio("errore", "e"), messaggio("assistente", "r")]) == []


# --- Turni ---


def test_chat_nuova(archivio):
    chat = archivio.crea()
    assert chat.titolo is None and not chat.in_corso and chat.creata.tzinfo is not None
    assert archivio.leggi(chat.id) == (chat, [])


def test_turno_completo(archivio):
    chat = archivio.crea()
    t = archivio.inizia_turno(chat.id, "domanda", "titolo auto")
    assert t.cronologia == [] and archivio.leggi(chat.id)[0].in_corso
    archivio.concludi(chat.id, t.turno_id, RISPOSTA)
    letta, messaggi = archivio.leggi(chat.id)
    assert [m.ruolo for m in messaggi] == ["utente", "assistente"]
    assert messaggi[1].fonti == RISPOSTA.fonti and not letta.in_corso
    assert archivio.inizia_turno(chat.id, "altra", "x").cronologia == [
        {"ruolo": "utente", "testo": "domanda"},
        {"ruolo": "assistente", "testo": RISPOSTA.risposta}]


def test_messaggi_restituiti_uguali_a_quelli_salvati(archivio):
    chat = archivio.crea()
    t = archivio.inizia_turno(chat.id, "perché 🥛 100%?", "titolo auto")
    risposta = archivio.concludi(chat.id, t.turno_id, RISPOSTA)
    assert archivio.leggi(chat.id)[1] == [t.domanda, risposta]
    assert t.domanda.testo == "perché 🥛 100%?" and t.domanda.fonti == [] and t.domanda.strumenti == []
    assert (risposta.testo, risposta.fonti, risposta.strumenti, risposta.limite_raggiunto) == (
        RISPOSTA.risposta, RISPOSTA.fonti, RISPOSTA.strumenti, True)
    assert t.domanda.data.tzinfo is not None and t.domanda.data <= risposta.data


def test_errore_conserva_domanda_e_memoria(archivio):
    chat = archivio.crea()
    turno_riuscito(archivio, chat.id, "prima")
    t = archivio.inizia_turno(chat.id, "seconda", "x")
    errore = archivio.fallisci(chat.id, t.turno_id, "L'agente non risponde")
    assert (errore.ruolo, errore.testo, errore.fonti) == ("errore", "L'agente non risponde", [])
    letta, messaggi = archivio.leggi(chat.id)
    assert [m.ruolo for m in messaggi] == ["utente", "assistente", "utente", "errore"]
    assert messaggi[3] == errore and not letta.in_corso
    assert [m["testo"] for m in archivio.inizia_turno(chat.id, "terza", "x").cronologia] == [
        "prima", RISPOSTA.risposta]


def test_chat_separate(archivio):
    prima, seconda = archivio.crea(), archivio.crea()
    turno_riuscito(archivio, prima.id, "sono allergico al latte")
    t = archivio.inizia_turno(seconda.id, "domanda", "x")
    assert t.cronologia == [] and ruoli(archivio, seconda.id) == ["utente"]
    assert not archivio.leggi(prima.id)[0].in_corso


def test_secondo_turno_occupata(archivio):
    chat = archivio.crea()
    archivio.inizia_turno(chat.id, "prima", "x")
    with pytest.raises(ChatOccupata):
        archivio.inizia_turno(chat.id, "seconda", "x")
    assert [m.testo for m in archivio.leggi(chat.id)[1]] == ["prima"]


def test_turni_contemporanei_uno_solo_parte(archivio):
    chat = archivio.crea()
    insieme = threading.Barrier(6)

    def prova(numero):
        insieme.wait()
        try:
            return archivio.inizia_turno(chat.id, f"domanda {numero}", "x")
        except ChatOccupata:
            return None

    with ThreadPoolExecutor(6) as esecutore:
        partiti = [t for t in esecutore.map(prova, range(6)) if t is not None]
    assert len(partiti) == 1
    assert archivio.leggi(chat.id)[1] == [partiti[0].domanda]


def test_turno_di_un_altro_rifiutato(archivio):
    chat, altra = archivio.crea(), archivio.crea()
    t = archivio.inizia_turno(chat.id, "domanda", "x")
    u = archivio.inizia_turno(altra.id, "domanda", "x")
    assert archivio.concludi(chat.id, u.turno_id, RISPOSTA) is None
    assert archivio.fallisci(chat.id, u.turno_id, "errore") is None
    assert archivio.leggi(chat.id)[0].in_corso and ruoli(archivio, chat.id) == ["utente"]
    assert archivio.concludi(chat.id, t.turno_id, RISPOSTA) is not None


def test_turno_si_chiude_una_volta_sola(archivio):
    chat = archivio.crea()
    t = archivio.inizia_turno(chat.id, "domanda", "x")
    archivio.concludi(chat.id, t.turno_id, RISPOSTA)
    assert archivio.concludi(chat.id, t.turno_id, RISPOSTA) is None
    assert archivio.fallisci(chat.id, t.turno_id, "errore") is None
    assert ruoli(archivio, chat.id) == ["utente", "assistente"]


# --- Scadenza e ripartenza ---


def test_turno_scaduto_si_libera(archivio_scadenza_zero):
    archivio = archivio_scadenza_zero
    chat = archivio.crea()
    vecchio = archivio.inizia_turno(chat.id, "prima", "x")
    assert not archivio.leggi(chat.id)[0].in_corso
    nuovo = archivio.inizia_turno(chat.id, "seconda", "x")
    assert nuovo.turno_id != vecchio.turno_id and nuovo.cronologia == []
    assert archivio.concludi(chat.id, vecchio.turno_id, RISPOSTA) is None
    assert archivio.fallisci(chat.id, vecchio.turno_id, "errore") is None
    assert [m.testo for m in archivio.leggi(chat.id)[1]] == ["prima", "seconda"]


def test_risposta_dopo_la_scadenza_scartata(archivio_scadenza_zero):
    archivio = archivio_scadenza_zero
    chat = archivio.crea()
    t = archivio.inizia_turno(chat.id, "domanda", "x")
    assert archivio.concludi(chat.id, t.turno_id, RISPOSTA) is None
    assert archivio.fallisci(chat.id, t.turno_id, "errore") is None
    assert ruoli(archivio, chat.id) == ["utente"]


def test_turno_lento_ma_non_scaduto_resta_valido(archivio):
    chat = archivio.crea()
    t = archivio.inizia_turno(chat.id, "domanda", "x")
    time.sleep(1.1)
    assert archivio.concludi(chat.id, t.turno_id, RISPOSTA) is not None


def test_recupera_interrotte(archivio):
    occupata, libera = archivio.crea(), archivio.crea()
    turno_riuscito(archivio, libera.id)
    t = archivio.inizia_turno(occupata.id, "domanda", "x")
    assert archivio.recupera_interrotte() == 1
    chat, messaggi = archivio.leggi(occupata.id)
    assert not chat.in_corso
    assert messaggi[-1].ruolo == "errore" and "interrotta" in messaggi[-1].testo
    assert ruoli(archivio, libera.id) == ["utente", "assistente"]
    assert archivio.concludi(occupata.id, t.turno_id, RISPOSTA) is None
    assert archivio.recupera_interrotte() == 0


def test_recupera_anche_i_turni_scaduti(archivio_scadenza_zero):
    archivio = archivio_scadenza_zero
    chat = archivio.crea()
    archivio.inizia_turno(chat.id, "domanda", "x")
    assert archivio.recupera_interrotte() == 1
    assert ruoli(archivio, chat.id) == ["utente", "errore"]


# --- Titolo, elenco, eliminazione ---


def test_titolo(archivio):
    chat = archivio.crea()
    t = archivio.inizia_turno(chat.id, "prima", "automatico")
    assert archivio.leggi(chat.id)[0].titolo == "automatico"
    archivio.concludi(chat.id, t.turno_id, RISPOSTA)
    archivio.inizia_turno(chat.id, "seconda", "altro")
    assert archivio.leggi(chat.id)[0].titolo == "automatico"

    data_a_mano = archivio.crea()
    rinominata = archivio.rinomina(data_a_mano.id, "spesa di lunedì")
    assert rinominata.id == data_a_mano.id and rinominata.titolo == "spesa di lunedì" and not rinominata.in_corso
    archivio.inizia_turno(data_a_mano.id, "domanda", "automatico")
    assert archivio.leggi(data_a_mano.id)[0].titolo == "spesa di lunedì"


def test_rinomina_durante_un_turno(archivio):
    chat, altra = archivio.crea(), archivio.crea()
    t = archivio.inizia_turno(chat.id, "domanda", "automatico")
    assert archivio.rinomina(chat.id, "nuovo").in_corso
    assert archivio.leggi(altra.id)[0].titolo is None
    assert archivio.concludi(chat.id, t.turno_id, RISPOSTA) is not None
    assert archivio.leggi(chat.id)[0].titolo == "nuovo"


def test_elenco_vuoto(archivio):
    assert archivio.elenca() == []


def test_elenco_dalla_piu_recente(archivio):
    a, b, c = archivio.crea(), archivio.crea(), archivio.crea()
    assert [v.id for v in archivio.elenca()] == [c.id, b.id, a.id]
    ultimo = turno_riuscito(archivio, a.id)
    voci = archivio.elenca()
    assert [v.id for v in voci] == [a.id, c.id, b.id]
    assert (voci[0].titolo, voci[0].creata, voci[0].ultimo_messaggio) == ("titolo auto", a.creata, ultimo.data)
    assert voci[1].titolo is None and voci[1].ultimo_messaggio is None


def test_elimina_occupata(archivio):
    chat = archivio.crea()
    archivio.inizia_turno(chat.id, "domanda", "x")
    with pytest.raises(ChatOccupata):
        archivio.elimina(chat.id)
    assert ruoli(archivio, chat.id) == ["utente"]


def test_elimina_turno_scaduto(archivio_scadenza_zero):
    chat = archivio_scadenza_zero.crea()
    t = archivio_scadenza_zero.inizia_turno(chat.id, "domanda", "x")
    assert archivio_scadenza_zero.elimina(chat.id) is True
    assert archivio_scadenza_zero.concludi(chat.id, t.turno_id, RISPOSTA) is None


def test_elimina_cancella_i_messaggi(archivio):
    chat, altra = archivio.crea(), archivio.crea()
    turno_riuscito(archivio, chat.id)
    turno_riuscito(archivio, altra.id)
    assert archivio.elimina(chat.id) is True
    assert archivio.leggi(chat.id) is None and [v.id for v in archivio.elenca()] == [altra.id]
    assert ruoli(archivio, altra.id) == ["utente", "assistente"]
    if isinstance(archivio, ArchivioPostgres):
        assert esegui("SELECT count(*) FROM messaggi WHERE chat_id = %s", (chat.id,), archivio)[0][0] == 0


@pytest.mark.parametrize("chat_id", INESISTENTI)
def test_chat_inesistente(archivio, chat_id):
    esistente = archivio.crea()
    assert archivio.leggi(chat_id) is None
    assert archivio.rinomina(chat_id, "titolo") is None
    assert archivio.elimina(chat_id) is False
    assert archivio.inizia_turno(chat_id, "domanda", "x") is None
    assert archivio.concludi(chat_id, "turno", RISPOSTA) is None
    assert archivio.fallisci(chat_id, "turno", "errore") is None
    assert archivio.leggi(esistente.id) == (esistente, [])


# --- Solo PostgreSQL ---


def esegui(sql, valori, archivio):
    conn = connetti(archivio.parametri)
    try:
        c = conn.cursor()
        c.execute(sql, valori)
        return c.fetchall()
    finally:
        conn.close()


@pytest.mark.postgres
def test_dati_conservati_alla_ripartenza(archivio_postgres):
    chat = archivio_postgres.crea()
    turno_riuscito(archivio_postgres, chat.id)
    prima = archivio_postgres.leggi(chat.id)
    ripartito = ArchivioPostgres(archivio_postgres.parametri, 180)
    ripartito.prepara()
    assert ripartito.leggi(chat.id) == prima


@pytest.mark.postgres
def test_nessuna_transazione_aperta_durante_il_turno(archivio_postgres):
    chat = archivio_postgres.crea()
    archivio_postgres.inizia_turno(chat.id, "domanda", "x")
    # La riga è libera: un altro collegamento la blocca subito (NOWAIT fallirebbe).
    assert esegui("SELECT id FROM chat WHERE id = %s FOR UPDATE NOWAIT", (chat.id,), archivio_postgres)


@pytest.mark.postgres
def test_database_che_smette_di_rispondere(archivio_postgres, monkeypatch):
    chat = archivio_postgres.crea()
    monkeypatch.setattr("backend.archivio.ATTESA_OPERAZIONE", 0.5)
    blocco = connetti(archivio_postgres.parametri)
    try:
        blocco.cursor().execute("SELECT id FROM chat WHERE id = %s FOR UPDATE", (chat.id,))
        inizio = time.monotonic()
        with pytest.raises(ErroreDatabase):
            archivio_postgres.inizia_turno(chat.id, "domanda", "x")
        assert time.monotonic() - inizio < 3
    finally:
        blocco.close()
    assert archivio_postgres.leggi(chat.id)[1] == []


@pytest.mark.postgres
def test_password_sbagliata(archivio_postgres):
    p = archivio_postgres.parametri
    archivio = ArchivioPostgres(ParametriDatabase(p.utente, "segretissima", p.database, p.host, p.porta), 180)
    with pytest.raises(ErroreDatabase) as errore:
        archivio.elenca()
    assert "segretissima" not in str(errore.value)


# --- Database irraggiungibile: non serve un server ---


OPERAZIONI = {
    "prepara": (), "recupera_interrotte": (), "crea": (), "elenca": (), "leggi": (1,), "rinomina": (1, "t"),
    "elimina": (1,), "inizia_turno": (1, "d", "t"), "concludi": (1, "x", RISPOSTA), "fallisci": (1, "x", "e"),
}


@pytest.mark.parametrize("nome", OPERAZIONI)
def test_database_irraggiungibile(nome):
    archivio = ArchivioPostgres(ParametriDatabase("utente", "segreta", "chat", "127.0.0.1", 1), 180)
    with pytest.raises(ErroreDatabase):
        getattr(archivio, nome)(*OPERAZIONI[nome])


# Sulla porta c'è un programma che non è PostgreSQL: né errore interno del driver né attesa infinita.
@pytest.mark.parametrize("risposta", [b"HTTP/1.1 400 Bad Request\r\n\r\n", None], ids=["HTTP", "muto"])
def test_porta_di_un_altro_servizio(risposta, monkeypatch):
    monkeypatch.setattr("backend.archivio.ATTESA_CONNESSIONE", 0.5)
    server = socket.create_server(("127.0.0.1", 0))

    def servi():
        conn, _ = server.accept()
        with conn:
            conn.recv(1024)
            if risposta is None:
                time.sleep(3)
            else:
                conn.sendall(risposta)

    threading.Thread(target=servi, daemon=True).start()
    try:
        archivio = ArchivioPostgres(ParametriDatabase("utente", "segreta", "chat", "127.0.0.1",
                                                      server.getsockname()[1]), 180)
        inizio = time.monotonic()
        with pytest.raises(ErroreDatabase):
            archivio.elenca()
        assert time.monotonic() - inizio < 2.5
    finally:
        server.close()
