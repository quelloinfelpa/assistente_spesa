"""Ultimo passo dell'agente per ogni chat, solo in memoria (Issue #68, decisione 0015).

Il back-end è un solo processo uvicorn: questa memoria è condivisa da tutte le richieste.
Le rotte girano in thread diversi, quindi ogni accesso passa da un lock.
I passi non si salvano nel database e non si scrivono nei log: possono ripetere ciò che l'utente ha chiesto.
"""

import threading


class UltimiPassi:
    def __init__(self):
        self._passi: dict[int, str] = {}
        self._lock = threading.Lock()

    def scrivi(self, chat_id: int, testo: str) -> None:
        """Il nuovo passo prende il posto del precedente."""
        with self._lock:
            self._passi[chat_id] = testo

    def leggi(self, chat_id: int) -> str | None:
        with self._lock:
            return self._passi.get(chat_id)

    def cancella(self, chat_id: int) -> None:
        with self._lock:
            self._passi.pop(chat_id, None)
