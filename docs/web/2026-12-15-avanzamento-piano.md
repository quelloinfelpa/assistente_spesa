# Passi dell'agente nella pagina — piano di lavoro

> **Per chi esegue con un agente:** SKILL RICHIESTA: superpowers:subagent-driven-development (consigliata) oppure superpowers:executing-plans, un compito alla volta. I passi usano le caselle (`- [ ]`).

**Obiettivo:** mentre l'agente lavora, la pagina mostra l'ultimo passo ricevuto da `POST /messaggio/flusso` al posto della frase fissa.

**Architettura:** il back-end chiama `POST /messaggio/flusso`, legge le righe NDJSON e tiene in memoria l'ultimo passo di ogni chat; una nuova rotta `GET /chat/{id}/avanzamento` lo restituisce; la pagina la interroga ogni secondo mentre la chat aperta è in attesa. `POST /chat/{id}/messaggi`, il salvataggio e il proxy del front-end non cambiano.

**Tecnologie:** Python 3.13, FastAPI, httpx (back-end e agente finto); JavaScript nel browser, prove con `node --test` e jsdom.

**Progetto:** [`2026-12-15-avanzamento-design.md`](2026-12-15-avanzamento-design.md). Contratto: [`messaggi.md`](../contratti/messaggi.md), sezione `POST /messaggio/flusso`.

Comandi, da `web/`: Python `.venv/Scripts/python -m pytest <file> -q`; JavaScript `cd tests/js && npm test`.

## Vincoli globali

- Testi dei passi: solo quelli inviati dall'agente, mostrati così come arrivano, come testo semplice (mai Markdown né HTML).
- Un passo alla volta: il nuovo sostituisce il precedente. Nessun elenco e nessun salvataggio nel database.
- Al termine del turno, con qualunque esito, il passo sparisce: back-end (`finally`) e pagina.
- `POST /messaggio/flusso` ha lo stesso corpo di `POST /messaggio`: `{"messaggio": ..., "cronologia": [...]}`.
- Gli esiti verso la pagina restano quelli di oggi: 503 `NON_RAGGIUNGIBILE`, 504 `FUORI_TEMPO`, 502 `INTERROTTA` o `NON_CONFORME`, oppure il messaggio dell'agente con 503/504/502.
- Frase quando non c'è un passo: `Elaborazione in corso: può richiedere alcuni minuti.` (quella di oggi in `index.html`).
- Intervallo di interrogazione della pagina: 1000 ms.
- I testi dei passi non vanno nei log del back-end: possono contenere ciò che l'utente ha chiesto ("Cerco il prodotto «nutella»"), e `test_i_log_non_contengono_le_domande` vieta già di registrare le domande.
- Commit in Conventional Commits con ambito `web`, che finiscono con `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Autore e committer: `Carlo Giacomini <242019687+Giacooo@users.noreply.github.com>`, passati al singolo commit con `GIT_AUTHOR_NAME/EMAIL` e `GIT_COMMITTER_NAME/EMAIL`, perché la configurazione generale usa l'indirizzo della scuola e il repo è pubblico. `git add` per nome. Niente push né PR senza il sì di Carlo.

## Punti da controllare in revisione

1. **UTF-8 non valido in una riga:** `iter_lines()` di httpx sostituisce i byte sbagliati con "�" invece di rifiutarli. Il client deve dividere i byte da sé (`iter_bytes()`) e passare ogni riga in byte a `_leggi`, che rifiuta l'UTF-8 non valido. Test `test_flusso_riga_non_utf8` nel Compito 1.
2. **Risposta in ritardo dopo la fine dell'attesa:** una `leggiAvanzamento` partita prima della risposta e arrivata dopo non deve rimettere un passo sulla pagina. Test "un passo arrivato dopo la risposta non si mostra" nel Compito 4.
3. **Cambio di chat durante l'attesa:** il passo della chat A non deve comparire aprendo la chat B. Test "il passo appartiene alla chat aperta" nel Compito 4.
4. **Errore durante il turno:** dopo un errore dell'agente, `GET /chat/{id}/avanzamento` torna `null`. Test `test_avanzamento_cancellato_anche_dopo_un_errore` nel Compito 2.
5. **Coda dei timer nei test della pagina:** `p.scatta()` fa scattare il primo timer in coda. Il timer dell'avanzamento va annullato in `fineAttesa`, così non resta davanti al ricontrollo nelle prove esistenti. Una sola asserzione esistente cambia: in "tornando nella chat che aspetta, la domanda non è mostrata due volte" (`app.test.mjs`, circa riga 447) `p.timer.length === 0` diventa "nessun timer da 3000 ms", perché il suo scopo è "non serve ricontrollare" e ora c'è il timer dell'avanzamento. Tutte le altre prove passano senza modifiche.

---

### Compito 1: il client legge il flusso NDJSON

**File:**
- Modifica: `web/backend/agente_remoto.py` (classe `AgenteRemoto`, più funzioni di supporto)
- Test: `web/tests/test_agente_remoto.py`

**Interfacce:**
- Produce: `AgenteRemoto(url: str, timeout: int, client: httpx.Client | None = None, orologio: Callable[[], float] = time.monotonic)`
- Produce: `AgenteRemoto.invia(messaggio: str, cronologia: list[dict], al_passo: Callable[[str], None] = lambda _testo: None) -> RispostaAgente`

- [ ] **Passo 1: adattare gli aiuti dei test al flusso**

In `test_agente_remoto.py`, `risponde(stato, corpo=None, testo=None)` resta il modo di dire "il corpo della risposta finale". Con `stato == 200` il gestore restituisce NDJSON:
- con `corpo`: la riga `json.dumps({"tipo": "risposta", "risposta": corpo})` + `"\n"`, codificata come oggi (`ascii`, così i surrogati restano `\ud800`);
- con `testo`: la riga `'{"tipo": "risposta", "risposta": ' + testo + '}\n'`.

Con stato diverso da 200 il comportamento resta quello di oggi. Aggiungere un aiuto `flusso(*righe, finale=True)`: un gestore che risponde 200 con le righe date (oggetti → `json.dumps`, stringhe e byte così come sono), ciascuna seguita da `\n`.

In `test_corpo_inviato` il percorso atteso diventa `("POST", "/messaggio/flusso")`. `test_corpo_non_utf8` va riscritto con una riga `b'{"tipo": "risposta", "risposta": {"risposta": "\xff"}}\n'`. Tutti gli altri test esistenti restano come sono e devono passare.

- [ ] **Passo 2: scrivere i test nuovi (sezione "Flusso")**

```python
PASSO = {"tipo": "passo", "fase": "lettura", "testo": "Leggo la domanda"}
FINALE = {"tipo": "risposta", "risposta": VALIDA}

def test_flusso_passi_in_ordine_poi_risposta():
    visti = []
    esito = agente(flusso(PASSO, {"tipo": "passo", "fase": "strumento", "testo": "Cerco il prodotto «nutella»"},
                          FINALE)).invia("x", [], al_passo=visti.append)
    assert visti == ["Leggo la domanda", "Cerco il prodotto «nutella»"]
    assert esito == RispostaAgente("Testo [2]", [FONTE], [STRUMENTO], True)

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

def test_errore_durante_la_lettura_del_flusso():
    # ReadTimeout a metà flusso: 504 come oggi; RemoteProtocolError: 502.
    ...  # gestore con uno stream che, dopo PASSO, solleva httpx.ReadTimeout (poi RemoteProtocolError)
```

In `test_errore_durante_la_lettura_del_flusso` l'iteratore produce la prima riga e poi solleva l'eccezione: parametrizzare `(httpx.ReadTimeout, 504), (httpx.RemoteProtocolError, 502)`.

- [ ] **Passo 3: eseguire i test e verificare che falliscano**

Comando: `.venv/Scripts/python -m pytest tests/test_agente_remoto.py -q`
Atteso: falliscono i nuovi test e quelli con `stato == 200`, perché il client chiama ancora `/messaggio`.

- [ ] **Passo 4: scrivere il codice in `agente_remoto.py`**

- `invia` apre `self.client.stream("POST", "/messaggio/flusso", json=...)` con lo stesso corpo di oggi. Lo stesso blocco `try`/`except` di oggi (rete → 503/504/502) avvolge **sia l'apertura sia la lettura** delle righe.
- Stato diverso da 200: `r.read()`, poi `raise _errore_http(r.status_code, _leggi(r.content))`, come oggi.
- Stato 200: le righe si ricavano da `r.iter_bytes()` con un buffer, dividendo su `b"\n"`. Ogni riga, senza spazi ai bordi, va a una funzione nuova `_riga(contenuto: bytes, al_passo) -> RispostaAgente | None`; alla prima riga che restituisce una risposta, `invia` la restituisce e smette di leggere. Un resto senza `\n` alla fine dello stream conta come ultima riga.
- Dopo ogni riga: se `self.orologio() - inizio > self.timeout` → `ErroreAgente(504, FUORI_TEMPO)`. `inizio` si legge prima di aprire lo stream.
- Fine dello stream senza riga finale → `ErroreAgente(502, INTERROTTA)`.
- Regole di `_riga`:
  - riga vuota → `None`;
  - `_leggi` restituisce `None`, oppure il risultato non è un `dict` → `ErroreAgente(502, NON_CONFORME)`;
  - `tipo == "passo"` con `testo` stringa non vuota dopo `strip()` → `al_passo(testo.strip())`; altrimenti si ignora;
  - `tipo == "risposta"` → `_traduci(dati.get("risposta"))`; `_NonConforme` → 502 `NON_CONFORME`;
  - `tipo == "errore"` → `raise _errore_http(stato, dati)`, con `stato = dati["stato"]` se `_intero(..., 0)`, altrimenti 500;
  - qualunque altro `tipo` → `None`.
- Aggiornare la docstring del modulo: ora conosce anche `POST /messaggio/flusso`.

- [ ] **Passo 5: eseguire i test e verificare che passino**

Comando: `.venv/Scripts/python -m pytest tests/test_agente_remoto.py -q`
Atteso: tutti passati.

- [ ] **Passo 6: commit**

`feat(web): il back-end legge i passi da POST /messaggio/flusso`

---

### Compito 2: ultimo passo in memoria e `GET /chat/{id}/avanzamento`

**File:**
- Crea: `web/backend/passi.py`
- Modifica: `web/backend/app.py` (modello `Avanzamento`, rotta nuova, rotta `invia`)
- Modifica: `web/frontend/contratto/openapi-backend.json` (rigenerato)
- Test: `web/tests/test_passi.py` (nuovo), `web/tests/test_backend_app.py`, `web/tests/test_frontend_contratto.py`

**Interfacce:**
- Consuma: `agente.invia(messaggio, cronologia, al_passo=...)` (Compito 1)
- Produce: classe `UltimiPassi` in `backend/passi.py`, con `scrivi(chat_id: int, testo: str) -> None`, `leggi(chat_id: int) -> str | None` e `cancella(chat_id: int) -> None`, protetta da `threading.Lock`
- Produce: `GET /chat/{chat_id}/avanzamento` → `200 {"passo": str | null}`; `422` se l'id non è un intero. Nessun accesso all'archivio.

- [ ] **Passo 1: scrivere i test**

`test_passi.py`:
- `scrivi` poi `leggi` → testo;
- un secondo `scrivi` sostituisce il primo;
- `cancella` → `None`;
- chat diverse non si mescolano;
- `leggi` di una chat mai vista → `None`;
- `cancella` di una chat mai vista non solleva eccezioni.

`test_backend_app.py`:
- `AgenteProgrammato.invia` e `AgenteBloccato.invia` accettano `al_passo=lambda _t: None` come parametro con nome.
- `AgenteBloccato` riceve un elenco facoltativo di passi da chiamare con `al_passo` prima di `self.arrivata.set()`.
- Test nuovi:

```python
def test_avanzamento_durante_il_turno(archivio):
    agente = AgenteBloccato(passi=["Leggo la domanda", "Cerco nelle linee guida"])
    cliente = cliente_con(archivio, agente)
    chat = nuova(cliente)
    with ThreadPoolExecutor(1) as fili:
        invio = fili.submit(invia, cliente, chat)
        assert agente.arrivata.wait(10)
        assert cliente.get(f"/chat/{chat}/avanzamento").json() == {"passo": "Cerco nelle linee guida"}
        agente.via.set()
        assert invio.result().status_code == 200
    assert cliente.get(f"/chat/{chat}/avanzamento").json() == {"passo": None}

def test_avanzamento_cancellato_anche_dopo_un_errore(archivio):
    # AgenteProgrammato che chiama al_passo("Leggo la domanda") e poi solleva ErroreAgente(503, NON_RAGGIUNGIBILE)
    ...
    assert cliente.get(f"/chat/{chat}/avanzamento").json() == {"passo": None}

def test_avanzamento_di_chat_sconosciuta_senza_database():
    cliente = cliente_con(ArchivioGiu(), AgenteProgrammato())
    assert cliente.get("/chat/999999/avanzamento").json() == {"passo": None}

def test_avanzamento_id_non_numerico(cliente):
    assert cliente.get("/chat/abc/avanzamento").status_code == 422

def test_i_log_non_contengono_i_passi(caplog):
    # agente che chiama al_passo("Cerco il prodotto «nutella»"): "nutella" non compare in caplog.text
```

In `test_openapi_descrive_rotte_errori_e_campi` aggiungere `("GET", "/chat/{chat_id}/avanzamento"): {"200", "422"}`. In `test_frontend_contratto.py` aggiungere `("GET", "/chat/7/avanzamento")` a `OPERAZIONI`.

- [ ] **Passo 2: eseguire i test e verificare che falliscano**

Comando: `.venv/Scripts/python -m pytest tests/test_passi.py tests/test_backend_app.py tests/test_frontend_contratto.py -q`
Atteso: falliscono i test nuovi, `test_openapi_…` e `test_contratto_uguale_al_backend` / `test_operazioni_del_contratto`.

- [ ] **Passo 3: scrivere `UltimiPassi` e la rotta**

- `crea_app` crea un `UltimiPassi` interno. Il modello Pydantic `Avanzamento` ha `passo: str | None = Field(description="ultimo passo dell'agente, null se non c'è un turno in corso")`.
- La rotta usa `response_model=Avanzamento`, `responses=_errori(422)` e `summary="Ultimo passo dell'agente nella conversazione"`, e non scrive nel log.
- In `invia`, la chiamata diventa `agente.invia(richiesta.messaggio, turno.cronologia, al_passo=lambda testo: passi.scrivi(chat_id, testo))`. Il blocco `try` esistente va dentro un `try`/`finally` esterno che chiama `passi.cancella(chat_id)`. Il `finally` deve coprire anche `archivio.concludi` e `fallisci`.

- [ ] **Passo 4: rigenerare la copia del contratto**

Senza back-end acceso, scrivere `crea_app(ArchivioMemoria(180), object()).openapi()` in `frontend/contratto/openapi-backend.json` nello stesso formato usato da `frontend.contratto`: `json.dumps(..., ensure_ascii=False, indent=2) + "\n"`, UTF-8. Si può anche usare `python -m frontend.contratto` con il back-end acceso.

- [ ] **Passo 5: eseguire i test e verificare che passino**

Comando: `.venv/Scripts/python -m pytest -q`
Atteso: tutti passati, con i test `postgres` saltati se `PROVE_POSTGRES` non è impostata.

- [ ] **Passo 6: commit**

`feat(web): ultimo passo dell'agente con GET /chat/{id}/avanzamento`

---

### Compito 3: l'agente finto di `web/` risponde anche a `POST /messaggio/flusso`

**File:**
- Modifica: `web/agente_finto/app.py`
- Test: `web/tests/test_agente_finto.py`, `web/tests/test_conformita_agente.py`

**Interfacce:**
- Produce: `crea_app(attesa_lenta: float = 20, attesa_passo: float = 1.0) -> FastAPI` e `POST /messaggio/flusso` (`application/x-ndjson`) secondo `messaggi.md`

- [ ] **Passo 1: scrivere i test**

`test_agente_finto.py`. Il client di prova usa `crea_app(attesa_lenta=0, attesa_passo=0)`; un aiuto `righe(r)` restituisce `[json.loads(x) for x in r.text.splitlines() if x.strip()]`.
- **Messaggio semplice:** i testi dei passi sono `["Collego gli strumenti", "Leggo la domanda", "Scelgo come rispondere", "Controllo la risposta"]`, l'ultima riga è `{"tipo": "risposta", "risposta": <lo stesso corpo di POST /messaggio con lo stesso messaggio>}` e il `content-type` inizia con `application/x-ndjson`.
- **"allergie":** tra "Scelgo come rispondere" e "Controllo la risposta" ci sono `"Cerco il prodotto «prodotto»"`, `"Verifico gli allergeni"` e `"Leggo i risultati e preparo la risposta"`.
- **"linee guida":** compare `"Cerco nelle linee guida"`.
- **"errore modello":** due passi (avvio, lettura) e poi `{"tipo": "errore", "stato": 503, "errore": {"codice": "modello_non_raggiungibile", ...}}`, con HTTP 200.
- **"interrotto":** solo righe `passo`, nessuna riga finale.
- **"rotto":** l'ultima riga è `risposta` con il corpo non conforme di oggi.
- **Corpo non valido:** 422 `richiesta_non_valida` come `POST /messaggio`.

`test_conformita_agente.py`, nuovo `test_flusso_conforme(client, domanda)` parametrizzato su `DOMANDE[:1]`, valido anche con `AGENTE_PROVA_URL`:
- HTTP 200 e `application/x-ndjson`;
- ogni riga non vuota è JSON standard (`leggi` su una risposta finta, o la stessa logica) con `tipo` tra `passo`, `risposta` ed `errore`;
- le righe `passo` hanno `fase` stringa e `_testo(testo)`;
- c'è esattamente una riga finale ed è l'ultima;
- se è `risposta` → `controlla(riga["risposta"])`;
- se è `errore` → `stato` tra 500 e 599 e `errore.messaggio` testo.

Aggiungere anche `test_flusso_richiesta_non_valida`: `{}` → 422.

- [ ] **Passo 2: eseguire i test e verificare che falliscano**

Comando: `.venv/Scripts/python -m pytest tests/test_agente_finto.py tests/test_conformita_agente.py -q`
Atteso: falliscono i test nuovi, perché la rotta non esiste (404).

- [ ] **Passo 3: scrivere il codice**

- Spostare la scelta dello scenario di `messaggio()` in `_esito(richiesta) -> tuple[int, dict]`: stato HTTP e corpo, le stesse parole chiave di oggi. `/messaggio` restituisce `JSONResponse(corpo, status_code=stato)` e non cambia comportamento; "lento" attende `attesa_lenta` come oggi.
- `/messaggio/flusso` restituisce una `StreamingResponse` con un generatore che emette una riga ogni `attesa_passo` secondi:
  - **"interrotto":** i passi e poi si ferma, senza riga finale;
  - **errori (stato ≠ 200):** "Collego gli strumenti", "Leggo la domanda", poi la riga `errore` con quello `stato` e il corpo `errore`;
  - **altrimenti:** "Collego gli strumenti", "Leggo la domanda", "Scelgo come rispondere", un passo per strumento del corpo, "Leggo i risultati e preparo la risposta" se c'è almeno uno strumento, "Controllo la risposta", poi la riga `risposta`.
- Testi degli strumenti (copia esatta dalla tabella "Fasi" di `messaggi.md`):
  - `cerca_prodotto` → `Cerco il prodotto «<argomenti nome o codice_a_barre>»`, oppure `Cerco il prodotto` se non c'è nessuno dei due;
  - `verifica_allergeni` → `Verifico gli allergeni`;
  - `confronta_prodotti` → `Confronto tra i prodotti disponibili`;
  - `cerca_linee_guida` → `Cerco nelle linee guida`;
  - altri → `Uso lo strumento «<nome>»`.
- Ogni riga: `{"tipo": "passo", "fase": <avvio|lettura|ragionamento|strumento|revisione>, "testo": ...}`, cioè `json.dumps(..., ensure_ascii=False) + "\n"` in UTF-8.
- Aggiornare la docstring con lo scenario "interrotto".

- [ ] **Passo 4: eseguire i test e verificare che passino**

Comando: `.venv/Scripts/python -m pytest -q`
Atteso: tutti passati.

- [ ] **Passo 5: commit**

`feat(web): l'agente finto invia i passi su POST /messaggio/flusso`

---

### Compito 4: la pagina mostra l'ultimo passo

**File:**
- Modifica: `web/frontend/statico/api.js`, `web/frontend/statico/index.html` (riga 53), `web/frontend/statico/app.js`
- Test: `web/tests/js/api.test.mjs`, `web/tests/js/app.test.mjs`

**Interfacce:**
- Consuma: `GET /chat/{chat_id}/avanzamento` (Compito 2)
- Produce: in `api.js`, `OPERAZIONI.leggiAvanzamento = ["GET", "/chat/{chat_id}/avanzamento"]` ed `export const leggiAvanzamento = (id) => chiama("leggiAvanzamento", id);`

- [ ] **Passo 1: scrivere i test**

`api.test.mjs`: il test "le operazioni sono quelle del contratto" passa da solo quando `OPERAZIONI` e la copia del contratto coincidono; aggiungere solo, se serve, il caso `leggiAvanzamento` alle prove sul percorso.

`app.test.mjs`. In `creaApi`:
- aggiungere `stato.passi = {}` e l'operazione `leggiAvanzamento: (id) => ({ passo: stato.passi[id] ?? null })`;
- aggiungere al `p` di `apriPagina` l'aiuto `passo: () => $("passo").textContent`.

Nella prova esistente "tornando nella chat che aspetta, la domanda non è mostrata due volte", l'asserzione diventa `assert.equal(p.timer.filter((t) => t.ms === 3000).length, 0, ...)`.

Test nuovi:
- **"durante l'attesa si mostra l'ultimo passo":**
  1. l'invio resta in sospeso con `guasti.inviaMessaggio = [promessa()]`;
  2. `p.passo()` è la frase fissa;
  3. `stato.passi[id] = "Leggo la domanda"`, `await p.scatta()` → `p.passo() === "Leggo la domanda"`;
  4. `stato.passi[id] = "Cerco nelle linee guida"`, `scatta` → sostituito;
  5. il timer ha `ms === 1000`.
- **"passo null: resta la frase fissa".**
- **"a fine turno la frase torna quella fissa e non restano timer dell'avanzamento":** dopo la risposta, `p.timer` non contiene timer da 1000 ms e, alla prossima attesa, `p.passo()` è la frase fissa.
- **"un passo arrivato dopo la risposta non si mostra":** `guasti.leggiAvanzamento = [{ poi: promessa() }]`; si risolve la risposta e poi la `poi`; la pagina non è in attesa e `p.passo()` è la frase fissa.
- **"il passo appartiene alla chat aperta":** attesa sulla chat 1 con passo; si apre la chat 2 (non in attesa); tornando alla 1 il passo si rilegge e non resta quello della 2. Nessuna chiamata `leggiAvanzamento` per la chat 2.
- **"errore di leggiAvanzamento: nessun avviso, si riprova":** `guasti.leggiAvanzamento = [errore(503)]` → `p.avviso() === null`, resta la frase fissa e c'è di nuovo un timer da 1000 ms.
- **"chat in attesa altrove: il ricontrollo mostra il passo":** chat iniziale con `in_corso: true` e `stato.passi[id]` impostato; dopo `scatta` del ricontrollo (3000 ms) `p.passo()` è il passo.
- **"il testo del passo è testo semplice":** `stato.passi[id] = "<b>x</b>"` → `$("passo").querySelector("b") === null` e `textContent === "<b>x</b>"`.

- [ ] **Passo 2: eseguire le prove e verificare che falliscano**

Comando: `cd tests/js && npm test`
Atteso: falliscono le prove nuove (`$("passo")` è null o `leggiAvanzamento` non è mai chiamata).

- [ ] **Passo 3: scrivere il codice**

- **`index.html`, riga 53:** il testo della frase va in `<span id="passo">Elaborazione in corso: può richiedere alcuni minuti.</span>` dentro il `<p class="elaborazione" role="status">` esistente, dopo i puntini.
- **`app.js`:**
  - `const AVANZAMENTO_MS = 1000;`;
  - nello `stato`, `passo: null` (`{id, testo}` dell'ultimo passo letto);
  - la frase fissa si legge da `#passo` all'avvio, così il testo resta solo in `index.html`;
  - `disegnaChat` scrive `$("passo").textContent` (solo se cambia, come `scriviAvviso`): `stato.passo.testo` se `stato.passo?.id === stato.aperta` e `occupata()`, altrimenti la frase fissa.
- **Attesa in questa pagina:**
  - `invia()`, subito dopo aver impostato `stato.attesa`, chiama `programmaAvanzamento(id)`, che usa `programma(..., AVANZAMENTO_MS)`;
  - allo scatto: `api.leggiAvanzamento(id)`. Se la risposta arriva quando `stato.attesa?.id === id` (attesa non ancora finita), si aggiorna `stato.passo = { id, testo: passo }` (con `passo` null → `stato.passo = null`); altrimenti si ignora e non si riprogramma, poi `disegnaChat()` e una nuova programmazione;
  - un errore si ignora e si riprogramma;
  - `fineAttesa()` annulla il timer e azzera `stato.passo`.
- **Attesa altrove:** in `ricontrolla(id)`, se `dati.in_corso` e la chat è ancora aperta, `api.leggiAvanzamento(id)` aggiorna `stato.passo` e la pagina; gli errori si ignorano.
- **Cambio di chat:** il timer dell'avanzamento segue la chat in attesa (`stato.attesa.id`), non quella aperta. Continua anche se si apre un'altra chat e si ferma solo in `fineAttesa`. Il passo si mostra solo se `stato.passo.id === stato.aperta` (vedi `disegnaChat`). In `mostraAperta`, `stato.passo` si azzera se non appartiene alla chat in attesa in questa pagina, cioè se è un passo letto dal ricontrollo.

- [ ] **Passo 4: eseguire tutte le prove e verificare che passino**

Comando: `cd tests/js && npm test`, poi da `web/` `.venv/Scripts/python -m pytest -q`.
Atteso: tutte passate, comprese le prove esistenti di `app.test.mjs` (con la sola asserzione adattata, vedi "Punti da controllare in revisione", punto 5) e `test_frontend_contratto.py` (operazioni di `api.js` uguali alla copia del contratto).

- [ ] **Passo 5: commit**

`feat(web): la pagina mostra l'ultimo passo dell'agente`

---

### Compito 5: documentazione e prova con l'agente vero

**File:**
- Modifica: `README.md`, citazione "Stato" in cima e sezione "Interfaccia web (`web/`)"
- Modifica: `CLAUDE.md`, solo la riga "Stato attuale"
- Modifica: `docs/web/resoconto-applicazione.md` (breve paragrafo sui passi), `docs/web/prove-agente.md` (esito della prova)

La decisione 0015 è già `accettata` (PR #70): non si tocca.

- [ ] **Passo 1: aggiornare la documentazione**

- **README, "Stato":** la frase "la pagina li mostrerà quando l'interfaccia lo userà ([Issue #68]…): fino ad allora usa `POST /messaggio` e mostra "Elaborazione in corso"" diventa: la pagina mostra l'ultimo passo durante l'elaborazione (Issue #68).
- **`CLAUDE.md`, "Stato attuale":** "l'interfaccia lo userà con la Issue #68, finora usa `POST /messaggio`" diventa: l'interfaccia lo usa e mostra l'ultimo passo (Issue #68).
- **README, sezione "Interfaccia web":**
  - la pagina mostra l'ultimo passo dell'agente durante l'elaborazione (decisione 0015);
  - il back-end chiama `POST /messaggio/flusso`;
  - nuova rotta `GET /chat/{id}/avanzamento`;
  - con l'agente finto di `web/`, la parola chiave "interrotto".
- **Resoconto:** stesso contenuto in un paragrafo, con il rinvio al progetto e al piano di oggi.

- [ ] **Passo 2: prova con l'agente vero e `AGENTE_FINTO=1`**

1. Il `.env` è di Carlo e **non si modifica**: `AGENTE_FINTO=1` si passa solo al comando, perché una variabile della shell prevale su `.env` in Compose.
2. Dalla radice (Bash): `AGENTE_FINTO=1 docker compose up -d --build`. Con `docker compose config` verificare che l'agente riceva `AGENTE_FINTO: "1"`.
3. Su <http://localhost:8080> inviare un messaggio semplice e verificare che i passi compaiano uno alla volta, circa uno al secondo, e che poi arrivi la risposta.
4. Ripetere con `#tempo-scaduto`: l'errore resta nella conversazione e il passo sparisce.
5. Riportare l'esito in `docs/web/prove-agente.md`.
6. Riavviare senza la variabile (`docker compose up -d`) per tornare al valore del `.env`.
7. Se LM Studio è disponibile, ripetere una domanda con il modello vero e annotare i passi visti.

- [ ] **Passo 3: verifica finale**

Comandi: da `web/` `.venv/Scripts/python -m pytest -q` e `cd tests/js && npm test`.
Atteso: tutto passato.

- [ ] **Passo 4: commit**

`docs(web): passi dell'agente nella pagina, stato in README e CLAUDE.md, prova con AGENTE_FINTO=1`

- [ ] **Passo 5: push e PR, solo con il sì di Carlo**

PR verso `dev` con titolo `feat(web): passi dell'agente durante l'elaborazione (W1, decisione 0015)` e "Chiude #68" nella descrizione. Revisione di Emanuele: la PR tocca README e `CLAUDE.md`.
