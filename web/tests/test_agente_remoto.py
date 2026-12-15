"""Client dell'agente: corpo inviato, flusso NDJSON, controllo del contratto e traduzione dei guasti.

L'agente è simulato con httpx.MockTransport: nessuna porta aperta, nessun modello.
"""

import copy
import json

import httpx
import pytest

from backend.agente_remoto import (FUORI_TEMPO, INTERROTTA, NON_CONFORME, AgenteRemoto, ErroreAgente,
                                   RispostaAgente)

CRONOLOGIA = [{"ruolo": "utente", "testo": "Ciao"}, {"ruolo": "assistente", "testo": "Ciao!"}]
FONTE = {"numero": 2, "documento": "Documento", "direttiva": "Direttiva", "sezione": "Sezione", "pagina": 78,
         "url": "https://esempio.it", "estratto": "Testo"}
STRUMENTO = {"nome": "cerca_linee_guida", "argomenti": {"query": "dolci"}, "esito": "ok", "codice": None,
             "durata_ms": 412, "risultato": {"esito": "ok", "dati": {}}}
VALIDA = {"risposta": "Testo [2]", "fonti": [FONTE], "strumenti": [STRUMENTO], "citazioni_scartate": [],
          "limite_raggiunto": True}
PASSO = {"tipo": "passo", "fase": "lettura", "testo": "Leggo la domanda"}
FINALE = {"tipo": "risposta", "risposta": VALIDA}


def agente(gestore) -> AgenteRemoto:
    client = httpx.Client(transport=httpx.MockTransport(gestore), base_url="http://agente")
    return AgenteRemoto("http://agente", 120, client=client)


def risponde(stato, corpo=None, testo=None):
    """Con 200 il corpo (o il testo) diventa la riga "risposta" del flusso; con altri stati resta il corpo intero."""
    def gestore(_richiesta):
        if stato == 200:
            if testo is not None:
                return httpx.Response(200, content=('{"tipo": "risposta", "risposta": ' + testo + "}\n").encode("utf-8"))
            riga = json.dumps({"tipo": "risposta", "risposta": corpo}) + "\n"
            return httpx.Response(200, content=riga.encode("ascii"))  # i surrogati restano \ud800
        if testo is not None:
            return httpx.Response(stato, content=testo.encode("utf-8"))
        return httpx.Response(stato, content=json.dumps(corpo).encode("ascii"))
    return gestore


def flusso(*righe, finale=True):
    """Risposta 200 in NDJSON: oggetti → json.dumps, stringhe e byte così come sono, ognuna seguita da "\\n".

    finale=False: l'ultima riga arriva senza "\\n" (lo stream si chiude a metà riga).
    """
    pezzi = []
    for riga in righe:
        if isinstance(riga, bytes):
            pezzi.append(riga)
        else:
            pezzi.append((riga if isinstance(riga, str) else json.dumps(riga)).encode("utf-8"))
    contenuto = b"\n".join(pezzi) + (b"\n" if pezzi and finale else b"")

    def gestore(_richiesta):
        return httpx.Response(200, content=contenuto)
    return gestore


def solleva(eccezione):
    def gestore(richiesta):
        raise eccezione("guasto", request=richiesta)
    return gestore


def fallisce(gestore) -> ErroreAgente:
    with pytest.raises(ErroreAgente) as e:
        agente(gestore).invia("Ciao", [])
    assert str(e.value).strip()
    return e.value


def con(percorso, valore):
    """VALIDA con un valore cambiato; percorso come ("fonti", 0, "numero")."""
    dati = copy.deepcopy(VALIDA)
    nodo = dati
    for passo in percorso[:-1]:
        nodo = nodo[passo]
    nodo[percorso[-1]] = valore
    return dati


def senza(percorso):
    dati = copy.deepcopy(VALIDA)
    nodo = dati
    for passo in percorso[:-1]:
        nodo = nodo[passo]
    del nodo[percorso[-1]]
    return dati


# ---------------- Richiesta e risposta valida ----------------


def test_corpo_inviato():
    ricevute = []

    def gestore(richiesta):
        ricevute.append(richiesta)
        return flusso(FINALE)(richiesta)

    agente(gestore).invia("Quale biscotto?", CRONOLOGIA)
    (richiesta,) = ricevute
    assert (richiesta.method, richiesta.url.path) == ("POST", "/messaggio/flusso")
    assert json.loads(richiesta.content) == {"messaggio": "Quale biscotto?", "cronologia": CRONOLOGIA}


def test_risposta_valida_con_tutti_i_campi():
    assert agente(risponde(200, VALIDA)).invia("x", []) == RispostaAgente("Testo [2]", [FONTE], [STRUMENTO], True)


def test_campi_in_piu_ignorati():
    dati = con(("altro",), 1)
    dati["fonti"][0]["altro"] = 1
    dati["strumenti"][0]["altro"] = 1
    assert agente(risponde(200, dati)).invia("x", []) == RispostaAgente("Testo [2]", [FONTE], [STRUMENTO], True)


@pytest.mark.parametrize("campo", ["direttiva", "pagina", "url", "estratto"])
def test_campo_facoltativo_della_fonte(campo):
    assert agente(risponde(200, senza(("fonti", 0, campo)))).invia("x", []).fonti == [{**FONTE, campo: None}]
    assert agente(risponde(200, con(("fonti", 0, campo), None))).invia("x", []).fonti == [{**FONTE, campo: None}]


@pytest.mark.parametrize("campo", ["codice", "risultato"])
def test_campo_facoltativo_dello_strumento(campo):
    assert agente(risponde(200, senza(("strumenti", 0, campo)))).invia("x", []).strumenti == [{**STRUMENTO, campo: None}]


@pytest.mark.parametrize("dati", [senza(("limite_raggiunto",)), con(("limite_raggiunto",), None)])
def test_limite_assente_vale_falso(dati):
    assert agente(risponde(200, dati)).invia("x", []).limite_raggiunto is False


def test_citazioni_scartate_assenti():
    assert agente(risponde(200, senza(("citazioni_scartate",)))).invia("x", []).risposta == "Testo [2]"


def test_citazioni_scartate_lette():
    # Issue #55: servono solo per una riga nel log del back-end, non si salvano.
    assert agente(risponde(200, con(("citazioni_scartate",), [4, 7]))).invia("x", []).citazioni_scartate == (4, 7)


@pytest.mark.parametrize("valore, attese", [
    (None, ()), ([], ()), ("4", ()), ({"n": 4}, ()), ([4, "5", True, None, 2.5, 6], (4, 6)),
])
def test_citazioni_scartate_non_valide_non_rompono_il_turno(valore, attese):
    # Campo solo informativo: un valore strano non deve far perdere una risposta altrimenti buona.
    esito = agente(risponde(200, con(("citazioni_scartate",), valore))).invia("x", [])
    assert esito.citazioni_scartate == attese and esito.risposta == "Testo [2]"


@pytest.mark.parametrize("risultato", ["testo", 3, [1, 2], True, {"a": None}])
def test_risultato_qualunque_json(risultato):
    (s,) = agente(risponde(200, con(("strumenti", 0, "risultato"), risultato))).invia("x", []).strumenti
    assert s["risultato"] == risultato


@pytest.mark.parametrize("esito,codice", [("vuoto", "nessun_prodotto"), ("errore", "codice_mai_visto")])
def test_esiti_accettati(esito, codice):
    dati = con(("strumenti", 0, "esito"), esito)
    dati["strumenti"][0]["codice"] = codice
    (s,) = agente(risponde(200, dati)).invia("x", []).strumenti
    assert (s["esito"], s["codice"]) == (esito, codice)


def test_client_predefinito():
    client = AgenteRemoto("http://localhost:8000/", 45).client
    assert (client.timeout.read, client.timeout.connect) == (45, 5)
    assert str(client.base_url) == "http://localhost:8000"


# ---------------- Guasti della chiamata ----------------


@pytest.mark.parametrize("eccezione,stato", [
    (httpx.ConnectError, 503), (httpx.ConnectTimeout, 503), (httpx.ReadTimeout, 504), (httpx.WriteTimeout, 504),
    (httpx.RemoteProtocolError, 502), (httpx.ReadError, 502), (httpx.DecodingError, 502),
    (httpx.TooManyRedirects, 502)])
def test_guasti_della_rete(eccezione, stato):
    assert fallisce(solleva(eccezione)).stato == stato


@pytest.mark.parametrize("stato_agente,codice,stato", [
    (503, "modello_non_raggiungibile", 503), (504, "tempo_scaduto", 504), (422, "richiesta_non_valida", 502),
    (500, "errore_interno", 502), (500, "codice_sconosciuto", 502), (418, "altro", 502)])
def test_errore_dell_agente(stato_agente, codice, stato):
    e = fallisce(risponde(stato_agente, {"errore": {"codice": codice, "messaggio": "Spiegazione leggibile."}}))
    assert e.stato == stato
    assert "Spiegazione leggibile." in str(e)


@pytest.mark.parametrize("corpo", [{"errore": "x"}, {"detail": []}, {"errore": {"messaggio": 3}}, ["a"], None,
                                   {"errore": {"codice": "c", "messaggio": "  "}}])
def test_errore_in_altra_forma(corpo):
    e = fallisce(risponde(500, corpo))
    assert e.stato == 502 and "codice 500" in str(e)


def test_errore_senza_json():
    e = fallisce(risponde(500, testo="Internal Server Error"))
    assert e.stato == 502 and "codice 500" in str(e)


def test_errore_503_senza_json():
    e = fallisce(risponde(503, testo="giù"))
    assert e.stato == 503 and "codice 503" in str(e)


@pytest.mark.parametrize("carattere", ["\u0000", "\ud800"])
def test_messaggio_di_errore_che_il_database_rifiuta(carattere):
    e = fallisce(risponde(500, {"errore": {"codice": "c", "messaggio": f"a{carattere}b"}}))
    assert e.stato == 502 and "codice 500" in str(e) and carattere not in str(e)


@pytest.mark.parametrize("stato", [201, 204, 302])
def test_altri_stati(stato):
    assert fallisce(risponde(stato, VALIDA)).stato == 502


# ---------------- Risposte non conformi ----------------

NON_CONFORMI = (
    [pytest.param(senza((c,)), id=f"manca {c}") for c in ("risposta", "fonti", "strumenti")]
    + [pytest.param(con((c,), v), id=f"{c}={v!r}") for c, v in (
        ("risposta", ""), ("risposta", "  \n"), ("risposta", 5), ("risposta", None), ("fonti", {}), ("fonti", None),
        ("fonti", ["x"]), ("strumenti", "x"), ("strumenti", None), ("strumenti", [1]), ("limite_raggiunto", "si"),
        ("limite_raggiunto", 1))]
    + [pytest.param(senza(("fonti", 0, c)), id=f"fonte senza {c}") for c in ("numero", "documento", "sezione")]
    + [pytest.param(con(("fonti", 0, c), v), id=f"fonte {c}={v!r}") for c, v in (
        ("numero", 0), ("numero", -1), ("numero", True), ("numero", "1"), ("numero", 1.0), ("documento", 1),
        ("documento", None), ("sezione", 1), ("direttiva", 1), ("pagina", "45"), ("pagina", True), ("pagina", 4.5),
        ("url", 1), ("estratto", []))]
    + [pytest.param(senza(("strumenti", 0, c)), id=f"strumento senza {c}")
       for c in ("nome", "argomenti", "esito", "durata_ms")]
    + [pytest.param(con(("strumenti", 0, c), v), id=f"strumento {c}={v!r}") for c, v in (
        ("nome", 1), ("argomenti", "x"), ("argomenti", None), ("argomenti", []), ("esito", "altro"), ("esito", None),
        ("codice", 1), ("durata_ms", -1), ("durata_ms", True), ("durata_ms", 1.5), ("durata_ms", "1"),
        ("durata_ms", None))]
)


@pytest.mark.parametrize("dati", NON_CONFORMI)
def test_risposta_non_conforme(dati):
    assert fallisce(risponde(200, dati)).stato == 502


@pytest.mark.parametrize("testo", ["non è JSON", "[]", "null", '"testo"', "", pytest.param("[" * 100000, id="annidato")])
def test_corpo_che_non_e_un_oggetto(testo):
    assert fallisce(risponde(200, testo=testo)).stato == 502


def test_corpo_non_utf8():
    def gestore(_richiesta):
        return httpx.Response(200, content=b'{"tipo": "risposta", "risposta": {"risposta": "\xff"}}\n')
    assert fallisce(gestore).stato == 502


# PostgreSQL rifiuta NUL, mezza emoji e numeri non finiti: vanno fermati prima di salvare.
@pytest.mark.parametrize("percorso", [("risposta",), ("fonti", 0, "estratto"), ("strumenti", 0, "risultato"),
                                      ("strumenti", 0, "nome"), ("strumenti", 0, "argomenti", "query"),
                                      ("campo_in_piu",)])
@pytest.mark.parametrize("carattere", ["\u0000", "\ud800"])
def test_caratteri_che_il_database_rifiuta(percorso, carattere):
    assert fallisce(risponde(200, con(percorso, f"a{carattere}b"))).stato == 502


def test_caratteri_vietati_anche_nelle_chiavi():
    assert fallisce(risponde(200, con(("strumenti", 0, "argomenti"), {"a\u0000b": 1}))).stato == 502


@pytest.mark.parametrize("numero", ["NaN", "Infinity", "-Infinity", "1e999"])
@pytest.mark.parametrize("percorso", [("risposta",), ("fonti", 0, "pagina"), ("strumenti", 0, "risultato")])
def test_numeri_non_finiti(percorso, numero):
    testo = json.dumps(con(percorso, "SEGNAPOSTO")).replace('"SEGNAPOSTO"', numero)
    assert fallisce(risponde(200, testo=testo)).stato == 502


def test_emoji_intera_accettata():
    assert agente(risponde(200, con(("risposta",), "bene 😀"))).invia("x", []).risposta == "bene 😀"


def annidato(livelli):
    valore = 1
    for _ in range(livelli):
        valore = [valore]
    return valore


def test_json_troppo_annidato_rifiutato():
    # Verrebbe salvato, ma l'API non riuscirebbe più a restituire la chat (limite interno di Pydantic).
    assert agente(risponde(200, con(("strumenti", 0, "risultato"), annidato(50)))).invia("x", [])
    assert fallisce(risponde(200, con(("strumenti", 0, "risultato"), annidato(300)))).stato == 502


# ---------------- Flusso NDJSON (POST /messaggio/flusso) ----------------


def test_flusso_passi_in_ordine_poi_risposta():
    visti = []
    esito = agente(flusso(PASSO, {"tipo": "passo", "fase": "strumento", "testo": "Cerco il prodotto «nutella»"},
                          FINALE)).invia("x", [], al_passo=visti.append)
    assert visti == ["Leggo la domanda", "Cerco il prodotto «nutella»"]
    assert esito == RispostaAgente("Testo [2]", [FONTE], [STRUMENTO], True)


def test_flusso_senza_al_passo():
    # al_passo è facoltativo: chi non vuole i passi riceve solo la risposta.
    assert agente(flusso(PASSO, FINALE)).invia("x", []).risposta == "Testo [2]"


def test_flusso_ultima_riga_senza_a_capo():
    # Un resto senza "\n" alla fine dello stream conta come ultima riga.
    assert agente(flusso(PASSO, FINALE, finale=False)).invia("x", []).risposta == "Testo [2]"


def test_flusso_si_ferma_alla_risposta():
    # Le righe dopo la risposta non si leggono: niente passi né errori dopo la fine del turno.
    visti = []
    esito = agente(flusso(FINALE, PASSO, "non è JSON")).invia("x", [], al_passo=visti.append)
    assert esito.risposta == "Testo [2]" and visti == []


@pytest.mark.parametrize("stato_riga, stato", [(503, 503), (504, 504), (500, 502), ("x", 502), (None, 502)])
def test_flusso_riga_errore(stato_riga, stato):
    e = fallisce(flusso(PASSO, {"tipo": "errore", "stato": stato_riga,
                                "errore": {"codice": "c", "messaggio": "Spiegazione leggibile."}}))
    assert e.stato == stato and "Spiegazione leggibile." in str(e)


def test_flusso_riga_errore_senza_messaggio():
    e = fallisce(flusso({"tipo": "errore", "stato": 503, "errore": {}}))
    assert e.stato == 503 and "codice 503" in str(e)


@pytest.mark.parametrize("righe", [[], [PASSO], [PASSO, "", "  "]])
def test_flusso_senza_riga_finale(righe):
    e = fallisce(flusso(*righe))
    assert (e.stato, str(e)) == (502, INTERROTTA)


@pytest.mark.parametrize("riga", ["non è JSON", "[]", "null", '{"tipo": "passo", "testo": "a\\u0000b"}'])
def test_flusso_riga_illeggibile(riga):
    e = fallisce(flusso(riga, FINALE))
    assert (e.stato, str(e)) == (502, NON_CONFORME)


def test_flusso_riga_non_utf8():
    assert fallisce(flusso(b'{"tipo": "passo", "testo": "\xff"}', FINALE)).stato == 502


@pytest.mark.parametrize("passo", [{"tipo": "passo"}, {"tipo": "passo", "testo": 3}, {"tipo": "passo", "testo": "  "},
                                   {"tipo": "sconosciuto", "testo": "x"}])
def test_flusso_righe_ignorate(passo):
    visti = []
    assert agente(flusso(passo, FINALE)).invia("x", [], al_passo=visti.append).risposta == "Testo [2]"
    assert visti == []


def test_flusso_testo_del_passo_senza_spazi_ai_bordi():
    visti = []
    agente(flusso({"tipo": "passo", "testo": "  Controllo la risposta \n"}, FINALE)).invia("x", [], al_passo=visti.append)
    assert visti == ["Controllo la risposta"]


def test_flusso_risposta_non_conforme():
    assert fallisce(flusso({"tipo": "risposta", "risposta": senza(("fonti",))})).stato == 502


def test_flusso_righe_spezzate_tra_i_pezzi():
    # La stessa riga può arrivare in più pezzi: il client la ricompone prima di leggerla.
    testo = (json.dumps(PASSO) + "\n" + json.dumps(FINALE) + "\n").encode("utf-8")

    def gestore(_richiesta):
        return httpx.Response(200, content=iter([testo[:10], testo[10:60], testo[60:]]))
    visti = []
    assert agente(gestore).invia("x", [], al_passo=visti.append).risposta == "Testo [2]"
    assert visti == ["Leggo la domanda"]


def test_flusso_oltre_il_tempo_totale():
    istanti = iter([0, 50, 121])  # timeout 120 nell'aiuto agente(): il terzo istante lo supera
    client = httpx.Client(transport=httpx.MockTransport(flusso(PASSO, PASSO, FINALE)), base_url="http://agente")
    e = pytest.raises(ErroreAgente, AgenteRemoto("http://agente", 120, client=client,
                                                  orologio=lambda: next(istanti)).invia, "x", [])
    assert (e.value.stato, str(e.value)) == (504, FUORI_TEMPO)


@pytest.mark.parametrize("eccezione, stato", [(httpx.ReadTimeout, 504), (httpx.RemoteProtocolError, 502)])
def test_errore_durante_la_lettura_del_flusso(eccezione, stato):
    # Il guasto arriva a metà flusso, dopo il primo passo: stessi esiti di un guasto della chiamata.
    def pezzi():
        yield (json.dumps(PASSO) + "\n").encode("utf-8")
        raise eccezione("guasto")

    visti = []
    with pytest.raises(ErroreAgente) as e:
        agente(lambda _richiesta: httpx.Response(200, content=pezzi())).invia("x", [], al_passo=visti.append)
    assert e.value.stato == stato and visti == ["Leggo la domanda"]


def test_flusso_che_tace_dopo_un_passo():
    # Revisione finale: il limite totale deve valere anche se, dopo un passo, l'agente non manda più nulla.
    # Prima il back-end aspettava altri AGENTE_TIMEOUT secondi, oltre l'attesa del proxy del front-end.
    import threading
    import time

    sblocca = threading.Event()

    def pezzi():
        yield (json.dumps(PASSO) + "\n").encode("utf-8")
        sblocca.wait(5)  # l'agente tace
        yield (json.dumps({"tipo": "passo", "testo": "Passo arrivato troppo tardi"}) + "\n").encode("utf-8")
        yield (json.dumps(FINALE) + "\n").encode("utf-8")

    client = httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=pezzi())),
                          base_url="http://agente")
    visti = []
    inizio = time.monotonic()
    with pytest.raises(ErroreAgente) as e:
        AgenteRemoto("http://agente", 0.3, client=client).invia("x", [], al_passo=visti.append)
    assert (e.value.stato, str(e.value)) == (504, FUORI_TEMPO)
    assert time.monotonic() - inizio < 2
    sblocca.set()
    threading.Event().wait(0.3)  # la lettura rimasta indietro riparte: non deve più passare nulla
    assert visti == ["Leggo la domanda"]
