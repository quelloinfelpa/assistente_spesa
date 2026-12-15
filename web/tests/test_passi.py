"""Ultimo passo dell'agente per ogni chat, tenuto in memoria dal back-end (Issue #68)."""

import threading

from backend.passi import UltimiPassi


def test_scrivi_poi_leggi():
    passi = UltimiPassi()
    passi.scrivi(1, "Leggo la domanda")
    assert passi.leggi(1) == "Leggo la domanda"


def test_il_nuovo_passo_sostituisce_il_precedente():
    passi = UltimiPassi()
    passi.scrivi(1, "Leggo la domanda")
    passi.scrivi(1, "Cerco nelle linee guida")
    assert passi.leggi(1) == "Cerco nelle linee guida"


def test_cancella():
    passi = UltimiPassi()
    passi.scrivi(1, "Leggo la domanda")
    passi.cancella(1)
    assert passi.leggi(1) is None


def test_chat_diverse_non_si_mescolano():
    passi = UltimiPassi()
    passi.scrivi(1, "Leggo la domanda")
    passi.scrivi(2, "Controllo la risposta")
    passi.cancella(2)
    assert (passi.leggi(1), passi.leggi(2)) == ("Leggo la domanda", None)


def test_chat_mai_vista():
    assert UltimiPassi().leggi(999) is None


def test_cancella_una_chat_mai_vista():
    UltimiPassi().cancella(999)  # non solleva eccezioni


def test_scritture_da_piu_thread():
    # Le rotte girano in thread diversi: ogni chat tiene il suo ultimo passo.
    passi = UltimiPassi()

    def lavora(chat_id):
        for i in range(500):
            passi.scrivi(chat_id, f"passo {i}")

    fili = [threading.Thread(target=lavora, args=(n,)) for n in range(8)]
    for f in fili:
        f.start()
    for f in fili:
        f.join()
    assert [passi.leggi(n) for n in range(8)] == ["passo 499"] * 8
