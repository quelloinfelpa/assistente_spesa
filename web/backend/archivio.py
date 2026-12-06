"""Archivio delle conversazioni su PostgreSQL.

Due tabelle: `chat` (con l'occupazione: `in_corso_da` e `turno_id`, vuoti se la chat è libera) e
`messaggi`. La memoria per l'agente non si salva: si ricava dai messaggi (`coppie_completate`).

Un turno è fatto di due transazioni brevi, con la chiamata all'agente in mezzo e fuori:
`inizia_turno` salva la domanda e occupa la chat; `concludi` o `fallisci` salva la risposta o
l'errore e la libera. Se nessuna delle due arriva, l'occupazione scade dopo `scadenza_turno`
secondi; una risposta arrivata dopo viene scartata. Gli orari sono sempre quelli di PostgreSQL.

Il driver è pg8000, scritto solo in Python: Smart App Control di Windows blocca le DLL di psycopg.
Ogni operazione apre e chiude la sua connessione: poche richieste, un solo utente, niente pool.
"""

import json
import socket
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

import pg8000.dbapi

from backend.agente_remoto import RispostaAgente
from backend.configurazione import ParametriDatabase

# Secondi: oltre, il database è considerato giù. Le transazioni sono brevi, quindi un limite
# vale anche dopo il collegamento e nessuna richiesta resta appesa.
ATTESA_CONNESSIONE = 5
ATTESA_OPERAZIONE = 10

TESTO_INTERROTTA = "La risposta è stata interrotta da un riavvio. Ripeti la domanda."


class ErroreDatabase(Exception):
    """PostgreSQL non raggiungibile o connessione caduta."""


class ChatOccupata(Exception):
    """La chat aspetta già una risposta dell'agente."""


@dataclass(frozen=True)
class Chat:
    id: int
    titolo: str | None
    creata: datetime
    in_corso: bool


@dataclass(frozen=True)
class VoceElenco:
    id: int
    titolo: str | None
    creata: datetime
    ultimo_messaggio: datetime | None  # None se la chat non ha messaggi


@dataclass(frozen=True)
class MessaggioSalvato:
    ruolo: str  # "utente", "assistente" o "errore"
    testo: str
    fonti: list[dict]
    strumenti: list[dict]
    limite_raggiunto: bool
    data: datetime


@dataclass(frozen=True)
class TurnoIniziato:
    turno_id: str
    domanda: MessaggioSalvato
    cronologia: list[dict]  # solo testi, senza la domanda nuova


def coppie_completate(messaggi: list[MessaggioSalvato]) -> list[dict]:
    """La memoria per l'agente: solo ogni domanda seguita subito dalla sua risposta."""
    coppie = []
    for domanda, risposta in zip(messaggi, messaggi[1:]):
        if domanda.ruolo == "utente" and risposta.ruolo == "assistente":
            coppie.append({"ruolo": "utente", "testo": domanda.testo})
            coppie.append({"ruolo": "assistente", "testo": risposta.testo})
    return coppie


SCHEMA = """
CREATE TABLE IF NOT EXISTS chat (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    titolo      TEXT,
    creata      TIMESTAMPTZ NOT NULL DEFAULT now(),
    in_corso_da TIMESTAMPTZ,
    turno_id    TEXT,
    CHECK ((in_corso_da IS NULL) = (turno_id IS NULL))
);
CREATE TABLE IF NOT EXISTS messaggi (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chat_id          BIGINT NOT NULL REFERENCES chat(id) ON DELETE CASCADE,
    ruolo            TEXT NOT NULL CHECK (ruolo IN ('utente', 'assistente', 'errore')),
    testo            TEXT NOT NULL,
    fonti            JSONB NOT NULL DEFAULT '[]'::jsonb,
    strumenti        JSONB NOT NULL DEFAULT '[]'::jsonb,
    limite_raggiunto BOOLEAN NOT NULL DEFAULT false,
    data             TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS messaggi_chat_id ON messaggi (chat_id, id);
"""

# Vuole come parametro `scadenza_turno`. clock_timestamp() è l'ora vera; now() sarebbe quella di
# inizio della transazione, vecchia se si è aspettato il blocco sulla riga.
IN_CORSO = ("(in_corso_da IS NOT NULL AND "
            "clock_timestamp() < in_corso_da + %s * interval '1 second')")
MESSAGGIO = "ruolo, testo, fonti, strumenti, limite_raggiunto, data"


def connetti(parametri: ParametriDatabase) -> pg8000.dbapi.Connection:
    """Apre una connessione; ogni problema diventa ErroreDatabase, anche quando sulla porta
    risponde un programma che non è PostgreSQL. Niente SSL: il database è nella rete di Docker.
    """
    try:
        presa = socket.create_connection((parametri.host, parametri.porta), timeout=ATTESA_CONNESSIONE)
    except OSError as e:
        raise ErroreDatabase(f"connessione a {parametri.host}:{parametri.porta} non riuscita ({e})") from None
    try:
        conn = pg8000.dbapi.connect(user=parametri.utente, password=parametri.password,
                                    database=parametri.database, sock=presa, ssl_context=False)
    except Exception as e:  # anche errori interni del driver davanti a un servizio che non è PostgreSQL
        presa.close()
        raise ErroreDatabase(_testo_errore(e)) from None
    presa.settimeout(ATTESA_OPERAZIONE)
    return conn


def _testo_errore(e: Exception) -> str:
    # Gli errori del server arrivano come dizionario ({"M": messaggio, ...}).
    if e.args and isinstance(e.args[0], dict):
        return str(e.args[0].get("M", e.args[0]))
    return str(e).strip() or type(e).__name__


# Classi di errore del server che significano "database non disponibile": connessione (08),
# risorse esaurite (53), intervento dell'amministratore, per esempio spegnimento (57).
CLASSI_DI_CONNESSIONE = ("08", "53", "57")


def _di_connessione(e: Exception) -> bool:
    if isinstance(e, (pg8000.dbapi.InterfaceError, OSError)):
        return True
    dati = e.args[0] if e.args and isinstance(e.args[0], dict) else {}
    return str(dati.get("C", "")).startswith(CLASSI_DI_CONNESSIONE)


def _righe(cursore) -> list[dict]:
    nomi = [colonna[0] for colonna in cursore.description]
    return [dict(zip(nomi, riga)) for riga in cursore.fetchall()]


def _una(cursore) -> dict | None:
    righe = _righe(cursore)
    return righe[0] if righe else None


def _id(chat_id: int) -> int:
    """Un numero troppo grande per BIGINT sarebbe un errore SQL: diventa 0, che nessuna chat ha."""
    return chat_id if -(2**63) <= chat_id < 2**63 else 0


class ArchivioPostgres:
    def __init__(self, parametri: ParametriDatabase, scadenza_turno: int):
        self.parametri = parametri
        self.scadenza_turno = scadenza_turno

    @contextmanager
    def _cursore(self) -> Iterator:
        """Una connessione = una transazione, confermata solo se il blocco finisce bene.

        Con un'eccezione si chiude e basta: alla chiusura PostgreSQL annulla da solo. Un rollback
        esplicito, su un database che non risponde, farebbe aspettare una seconda volta.
        """
        conn = connetti(self.parametri)
        try:
            yield conn.cursor()
            conn.commit()
        except (pg8000.dbapi.Error, OSError) as e:
            if not _di_connessione(e):
                raise  # un errore SQL vero è un difetto del programma: non va nascosto
            raise ErroreDatabase(_testo_errore(e)) from None
        finally:
            try:
                conn.close()
            except (pg8000.dbapi.InterfaceError, OSError):
                pass

    def prepara(self) -> None:
        """Crea tabelle e indice se mancano."""
        with self._cursore() as c:
            c.execute(SCHEMA)

    def recupera_interrotte(self) -> int:
        """All'avvio: libera le chat rimaste occupate e vi scrive un errore. Restituisce quante."""
        with self._cursore() as c:
            c.execute(
                "WITH liberate AS (UPDATE chat SET in_corso_da = NULL, turno_id = NULL "
                "WHERE turno_id IS NOT NULL RETURNING id) "
                "INSERT INTO messaggi (chat_id, ruolo, testo) SELECT id, 'errore', %s FROM liberate "
                "RETURNING chat_id",
                (TESTO_INTERROTTA,),
            )
            return len(c.fetchall())

    def crea(self) -> Chat:
        with self._cursore() as c:
            c.execute("INSERT INTO chat DEFAULT VALUES RETURNING id, titolo, creata, false AS in_corso")
            return Chat(**_una(c))

    def elenca(self) -> list[VoceElenco]:
        with self._cursore() as c:
            c.execute(
                "SELECT c.id, c.titolo, c.creata, max(m.data) AS ultimo_messaggio "
                "FROM chat c LEFT JOIN messaggi m ON m.chat_id = c.id GROUP BY c.id "
                "ORDER BY COALESCE(max(m.data), c.creata) DESC, c.id DESC"
            )
            return [VoceElenco(**riga) for riga in _righe(c)]

    def leggi(self, chat_id: int) -> tuple[Chat, list[MessaggioSalvato]] | None:
        # Una sola interrogazione: stato e messaggi sono dello stesso istante, altrimenti la pagina
        # potrebbe vedere una domanda appena salvata in una chat che risulta ancora libera.
        with self._cursore() as c:
            c.execute(
                f"SELECT c.id AS chat_id, titolo, creata, {IN_CORSO} AS in_corso, m.id AS messaggio_id, {MESSAGGIO} "
                "FROM chat c LEFT JOIN messaggi m ON m.chat_id = c.id WHERE c.id = %s ORDER BY m.id",
                (self.scadenza_turno, _id(chat_id)),
            )
            righe = _righe(c)
        if not righe:
            return None
        chat = Chat(righe[0]["chat_id"], righe[0]["titolo"], righe[0]["creata"], righe[0]["in_corso"])
        campi = MESSAGGIO.split(", ")
        return chat, [MessaggioSalvato(**{k: r[k] for k in campi}) for r in righe if r["messaggio_id"] is not None]

    def rinomina(self, chat_id: int, titolo: str) -> Chat | None:
        with self._cursore() as c:
            c.execute(
                f"UPDATE chat SET titolo = %s WHERE id = %s RETURNING id, titolo, creata, {IN_CORSO} AS in_corso",
                (titolo, _id(chat_id), self.scadenza_turno),
            )
            riga = _una(c)
        return None if riga is None else Chat(**riga)

    def elimina(self, chat_id: int) -> bool:
        with self._cursore() as c:
            if not self._blocca_libera(c, chat_id):
                return False
            c.execute("DELETE FROM chat WHERE id = %s", (chat_id,))
        return True

    def inizia_turno(self, chat_id: int, domanda: str, titolo_automatico: str) -> TurnoIniziato | None:
        turno_id = str(uuid.uuid4())
        with self._cursore() as c:
            if not self._blocca_libera(c, chat_id):
                return None
            c.execute(f"SELECT {MESSAGGIO} FROM messaggi WHERE chat_id = %s ORDER BY id", (chat_id,))
            cronologia = coppie_completate([MessaggioSalvato(**r) for r in _righe(c)])
            salvata = self._inserisci(c, chat_id, "utente", domanda)
            c.execute(
                "UPDATE chat SET in_corso_da = clock_timestamp(), turno_id = %s, titolo = COALESCE(titolo, %s) "
                "WHERE id = %s",
                (turno_id, titolo_automatico, chat_id),
            )
        return TurnoIniziato(turno_id, salvata, cronologia)

    def concludi(self, chat_id: int, turno_id: str, esito: RispostaAgente) -> MessaggioSalvato | None:
        return self._termina(chat_id, turno_id, "assistente", esito.risposta, esito.fonti, esito.strumenti,
                             esito.limite_raggiunto)

    def fallisci(self, chat_id: int, turno_id: str, testo: str) -> MessaggioSalvato | None:
        return self._termina(chat_id, turno_id, "errore", testo)

    def _blocca_libera(self, c, chat_id: int) -> bool:
        """Blocca la riga della chat fino a fine transazione. False se non esiste, ChatOccupata se è in corso.

        L'occupazione si calcola con una seconda richiesta, a blocco ottenuto: così due richieste
        contemporanee passano una per volta e la seconda vede ciò che ha scritto la prima.
        """
        c.execute("SELECT id FROM chat WHERE id = %s FOR UPDATE", (_id(chat_id),))
        if _una(c) is None:
            return False
        c.execute(f"SELECT {IN_CORSO} AS in_corso FROM chat WHERE id = %s", (self.scadenza_turno, chat_id))
        if _una(c)["in_corso"]:
            raise ChatOccupata
        return True

    def _termina(self, chat_id: int, turno_id: str, ruolo: str, *contenuto) -> MessaggioSalvato | None:
        """Salva l'esito e libera la chat, solo se il turno è ancora quello in corso."""
        with self._cursore() as c:
            c.execute(
                "UPDATE chat SET in_corso_da = NULL, turno_id = NULL "
                f"WHERE id = %s AND turno_id = %s AND {IN_CORSO} RETURNING id",
                (_id(chat_id), turno_id, self.scadenza_turno),
            )
            return None if _una(c) is None else self._inserisci(c, chat_id, ruolo, *contenuto)

    def _inserisci(self, c, chat_id: int, ruolo: str, testo: str, fonti: list[dict] = (), strumenti: list[dict] = (),
                   limite_raggiunto: bool = False) -> MessaggioSalvato:
        # I JSON si mandano come testo e tornano già come liste e dizionari.
        c.execute(
            "INSERT INTO messaggi (chat_id, ruolo, testo, fonti, strumenti, limite_raggiunto) "
            f"VALUES (%s, %s, %s, %s::jsonb, %s::jsonb, %s) RETURNING {MESSAGGIO}",
            (chat_id, ruolo, testo, json.dumps(fonti, ensure_ascii=False), json.dumps(strumenti, ensure_ascii=False),
             limite_raggiunto),
        )
        return MessaggioSalvato(**_una(c))
