"""Oggetti finti per i test del back-end."""

import copy
import threading
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from backend.archivio import (
    TESTO_INTERROTTA,
    Chat,
    ChatOccupata,
    ErroreDatabase,
    MessaggioSalvato,
    TurnoIniziato,
    VoceElenco,
    coppie_completate,
)


@dataclass
class _Riga:
    id: int
    creata: datetime
    titolo: str | None = None
    in_corso_da: datetime | None = None
    turno_id: str | None = None
    messaggi: list[MessaggioSalvato] = field(default_factory=list)


class ArchivioMemoria:
    """Stessi metodi e stesso comportamento di ArchivioPostgres, senza database."""

    def __init__(self, scadenza_turno: int):
        self.scadenza_turno = scadenza_turno
        self._righe: dict[int, _Riga] = {}
        self._prossimo = 1
        self._blocco = threading.Lock()

    def prepara(self):
        pass

    def recupera_interrotte(self):
        with self._blocco:
            interrotte = [r for r in self._righe.values() if r.turno_id is not None]
            for riga in interrotte:
                self._chiudi(riga, MessaggioSalvato("errore", TESTO_INTERROTTA, [], [], False, datetime.now(UTC)))
            return len(interrotte)

    def crea(self):
        with self._blocco:
            riga = _Riga(id=self._prossimo, creata=datetime.now(UTC))
            self._righe[riga.id] = riga
            self._prossimo += 1
            return self._chat(riga)

    def elenca(self):
        with self._blocco:
            voci = [
                VoceElenco(r.id, r.titolo, r.creata, r.messaggi[-1].data if r.messaggi else None)
                for r in self._righe.values()
            ]
        return sorted(voci, key=lambda v: (v.ultimo_messaggio or v.creata, v.id), reverse=True)

    def leggi(self, chat_id):
        with self._blocco:
            riga = self._righe.get(chat_id)
            return None if riga is None else (self._chat(riga), copy.deepcopy(riga.messaggi))

    def rinomina(self, chat_id, titolo):
        with self._blocco:
            riga = self._righe.get(chat_id)
            if riga is None:
                return None
            riga.titolo = titolo
            return self._chat(riga)

    def elimina(self, chat_id):
        with self._blocco:
            riga = self._righe.get(chat_id)
            if riga is None:
                return False
            if self._in_corso(riga):
                raise ChatOccupata
            del self._righe[chat_id]
            return True

    def inizia_turno(self, chat_id, domanda, titolo_automatico):
        with self._blocco:
            riga = self._righe.get(chat_id)
            if riga is None:
                return None
            if self._in_corso(riga):
                raise ChatOccupata
            cronologia = coppie_completate(riga.messaggi)
            salvata = MessaggioSalvato("utente", domanda, [], [], False, datetime.now(UTC))
            riga.messaggi.append(salvata)
            riga.titolo = titolo_automatico if riga.titolo is None else riga.titolo
            riga.in_corso_da, riga.turno_id = datetime.now(UTC), str(uuid.uuid4())
            return TurnoIniziato(riga.turno_id, salvata, cronologia)

    def concludi(self, chat_id, turno_id, esito):
        return self._termina(chat_id, turno_id, "assistente", esito.risposta, esito.fonti, esito.strumenti,
                             esito.limite_raggiunto)

    def fallisci(self, chat_id, turno_id, testo):
        return self._termina(chat_id, turno_id, "errore", testo, [], [], False)

    def _termina(self, chat_id, turno_id, ruolo, testo, fonti, strumenti, limite):
        with self._blocco:
            riga = self._righe.get(chat_id)
            if riga is None or riga.turno_id != turno_id or not self._in_corso(riga):
                return None
            messaggio = MessaggioSalvato(ruolo, testo, copy.deepcopy(fonti), copy.deepcopy(strumenti), limite,
                                         datetime.now(UTC))
            self._chiudi(riga, messaggio)
            return messaggio

    def _chiudi(self, riga, messaggio):
        riga.messaggi.append(messaggio)
        riga.in_corso_da = riga.turno_id = None

    def _in_corso(self, riga):
        return riga.in_corso_da is not None and (
            datetime.now(UTC) < riga.in_corso_da + timedelta(seconds=self.scadenza_turno))

    def _chat(self, riga):
        return Chat(riga.id, riga.titolo, riga.creata, self._in_corso(riga))


class ArchivioGiu:
    """Ogni operazione fallisce come con PostgreSQL spento."""

    def _giu(self, *argomenti):
        raise ErroreDatabase("connessione rifiutata")

    prepara = recupera_interrotte = crea = elenca = leggi = rinomina = elimina = _giu
    inizia_turno = concludi = fallisci = _giu
