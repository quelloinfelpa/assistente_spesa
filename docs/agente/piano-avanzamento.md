# Passi dell'agente durante l'elaborazione: piano di implementazione

> **Per chi esegue:** sotto-skill richiesta: superpowers:executing-plans (o subagent-driven-development). I passi usano le caselle (`- [ ]`) per tenere traccia.

**Obiettivo:** `POST /messaggio/flusso` nell'agente, che restituisce in NDJSON i passi del turno mentre avvengono e alla fine la stessa risposta di `POST /messaggio`.

**Architettura:** un modulo puro `passi.py` traduce "nodo appena finito + stato" in passi con testi fissi; `servizio.py` diventa un generatore asincrono (`esegui_turno`) che esegue il grafo con `astream` e produce passi e infine la `Risposta`; `rispondi` lo consuma e resta com'è per `POST /messaggio`; `app.py` trasforma il generatore in righe NDJSON.

**Stack:** Python 3.14, FastAPI (`StreamingResponse`), LangGraph 1.2 (`astream`), pytest con anyio; comandi da `agente/` con `uv run pytest`.

**Specifica:** [`specifica-avanzamento.md`](specifica-avanzamento.md); decisione [0015](../decisioni/0015-avanzamento-agente-a-passi.md).

## Vincoli globali

- Righe NDJSON: `Content-Type: application/x-ndjson`, un oggetto JSON UTF-8 per riga (`ensure_ascii=False`), terminato da `\n`.
- Righe: `{"tipo": "passo", "fase", "testo"}`, `{"tipo": "risposta", "risposta": {…}}`, `{"tipo": "errore", "stato", "errore": {"codice", "messaggio"}}`; esattamente una riga finale `risposta` o `errore`.
- Fasi: `avvio`, `lettura`, `rifiuto`, `ragionamento`, `strumento`, `limite`, `revisione`, `correzione`.
- Testi esatti (spec, punto 4): "Collego gli strumenti"; "Strumenti dei prodotti non disponibili: proseguo senza"; "Linee guida non disponibili: proseguo senza"; "Leggo la domanda"; "La richiesta è fuori ambito: preparo la risposta"; "Scelgo come rispondere"; "Leggo i risultati e preparo la risposta"; "Controllo la risposta"; "Correggo la risposta"; "Raggiunto il limite di iterazioni"; strumenti: "Cerco il prodotto «‹arg›»" / "Cerco il prodotto", "Verifico gli allergeni", "Confronto tra i prodotti disponibili", "Cerco nelle linee guida", "Uso lo strumento «‹nome›»".
- Argomento mostrato: una riga (spazi bianchi compressi), al massimo 60 caratteri, oltre si taglia a 59 + "…".
- `POST /messaggio` non cambia comportamento; tutti i test esistenti restano verdi.
- Nessuna rete nei test.

## Punti da sorvegliare in revisione

- **Tempo massimo e generatore:** `TEMPO_MASSIMO` vale per il grafo, ma il tempo in cui il generatore è sospeso su `yield` (il client legge lentamente) non deve far scattare un `CancelledError` fuori posto. Si usa una scadenza unica (`asyncio.timeout_at`) attorno a ogni `await` del grafo, mai attorno a un `yield`. Test: modello lento → `ErroreAgente` 504 da `esegui_turno` (Task 2).
- **Client che si disconnette:** il generatore del grafo va chiuso (`aclose`) in un `finally`, così l'esecuzione si ferma. Test: chiudere `esegui_turno` dopo il passo `ragionamento` non lascia chiamate al modello successive (Task 2).
- **Errore a metà flusso:** dopo righe `passo` già inviate, un'eccezione imprevista deve diventare la riga `errore` 500 e non troncare il flusso. Test nel Task 3.
- **Argomenti strani del modello:** `nome` non stringa (numero, `null`, elenco) o testo con a capo non devono far fallire il turno. Test nel Task 1.
- **Ordine `updates`/`values` di LangGraph:** i passi dipendono dal fatto che per ogni nodo arrivi prima l'evento `updates` (nome del nodo) e poi `values` (stato completo). Il test di sequenza del Task 2 lo verifica; se fallisse per l'ordine, ricavare il nodo dalla chiave dell'evento `updates` e lo stato accumulandolo da `values` del passo precedente, senza cambiare `passi_dopo`.

---

### Task 1: testi dei passi (`passi.py`)

**File:**
- Crea: `agente/src/agente/passi.py`
- Test: `agente/tests/test_passi.py`

**Interfacce:**
- Usa: `agente.nodi.instrada_dopo_agente(impostazioni)`, `agente.config.Impostazioni`.
- Produce:
  - `@dataclass(frozen=True) class Passo: fase: str; testo: str`
  - `def testo_strumento(nome: str, argomenti: dict) -> str`
  - `def passi_avvio_server(server_non_disponibili: list[str]) -> list[Passo]` (un passo `avvio` per server; nome sconosciuto → "Servizio «‹nome›» non disponibile: proseguo senza")
  - `def passi_dopo(nodo: str, stato: dict, impostazioni: Impostazioni) -> list[Passo]`
  - costanti `AVVIO = Passo("avvio", "Collego gli strumenti")`, `LETTURA = Passo("lettura", "Leggo la domanda")`

- [ ] **Passo 1: test che falliscono**, in `test_passi.py`:
  - `test_testo_dei_quattro_strumenti`: `cerca_prodotto {"nome": "nutella"}` → "Cerco il prodotto «nutella»"; `verifica_allergeni {...}` → "Verifico gli allergeni"; `confronta_prodotti {...}` → "Confronto tra i prodotti disponibili"; `cerca_linee_guida {"query": "zuccheri"}` → "Cerco nelle linee guida".
  - `test_cerca_prodotto_senza_nome_usa_il_codice`: `{"codice_a_barre": "8000500310427"}` → "Cerco il prodotto «8000500310427»"; `{}` → "Cerco il prodotto"; `{"nome": ""}` → "Cerco il prodotto".
  - `test_argomento_non_testo_non_fa_fallire`: `{"nome": 42}` → "Cerco il prodotto «42»"; `{"nome": None}` → "Cerco il prodotto"; `{"nome": ["a"]}` → "Cerco il prodotto".
  - `test_argomento_su_una_riga_e_tagliato`: `"a\n  b"` → «a b»; nome di 80 caratteri → testo tra « » di 60 caratteri che finisce con "…".
  - `test_strumento_sconosciuto`: `("pesa", {})` → "Uso lo strumento «pesa»".
  - `test_passi_avvio_server`: `["mcp_prodotti", "mcp_linee_guida", "altro"]` → i tre testi dei vincoli globali, fase `avvio`.
  - `test_passi_dopo_router`: stato `{"ambito": "fuori_ambito"}` → `[Passo("rifiuto", …)]`; `{"ambito": "in_ambito"}` → `[Passo("ragionamento", "Scelgo come rispondere")]`.
  - `test_passi_dopo_agente`: con `IMPOSTAZIONI` di `test_grafo` (max_iterazioni 6): ultimo messaggio `chiamata("cerca_prodotto", {"nome": "nutella"})` e `iterazioni` 1 → `[Passo("strumento", "Cerco il prodotto «nutella»")]`; due `tool_calls` nello stesso `AIMessage` → due passi nell'ordine; stesse chiamate con `iterazioni` 6 → `[Passo("limite", "Raggiunto il limite di iterazioni")]`; `AIMessage("testo")` → `[Passo("revisione", "Controllo la risposta")]`.
  - `test_passi_dopo_strumenti_e_revisore`: `strumenti` → `[Passo("ragionamento", "Leggo i risultati e preparo la risposta")]`; `revisore` con `motivo_revisione` valorizzato → `[Passo("correzione", "Correggo la risposta")]`; con `None` → `[]`; `riassunto`, `rifiuto`, `limite` → `[]`.

- [ ] **Passo 2:** `uv run pytest tests/test_passi.py -v` → FAIL (`ModuleNotFoundError: agente.passi`).
- [ ] **Passo 3:** implementare `passi.py`. Testi in costanti a livello di modulo; il ramo dopo `agente` usa `instrada_dopo_agente(impostazioni)(stato)` per scegliere tra `strumenti`, `limite`, `revisione`. Docstring con il rimando alla specifica.
- [ ] **Passo 4:** `uv run pytest tests/test_passi.py -v` → PASS.
- [ ] **Passo 5:** commit `feat(agente): testi dei passi del turno`.

### Task 2: servizio a passi (`esegui_turno`)

**File:**
- Modifica: `agente/src/agente/servizio.py` (`rispondi`, righe 57-102)
- Test: `agente/tests/test_servizio.py` (nuovi test in fondo, sezione "Passi")

**Interfacce:**
- Usa: Task 1 (`Passo`, `AVVIO`, `LETTURA`, `passi_avvio_server`, `passi_dopo`).
- Produce:
  - `async def esegui_turno(richiesta: Richiesta, *, modello, caricatore, impostazioni) -> AsyncIterator[Passo | Risposta]`: produce `AVVIO`, poi carica gli strumenti, poi `passi_avvio_server(registro.server_non_disponibili)`, poi `LETTURA`, poi i passi del grafo, per ultima la `Risposta`. Solleva `ErroreAgente` come oggi `rispondi` (503, 504); le altre eccezioni risalgono.
  - `async def rispondi(...) -> Risposta`: firma invariata, restituisce l'ultimo elemento di `esegui_turno`.

- [ ] **Passo 1: test che falliscono.** Helper `async def passi_di(risposte, **kw) -> tuple[list[tuple[str, str]], Risposta]` che consuma `esegui_turno` con `FintoModello` e `caricatore()` e restituisce `(fase, testo)` dei passi e la risposta finale. Test:
  - `test_passi_turno_con_strumento`: risposte `[IN_AMBITO, chiamata("cerca_linee_guida", {"query": "zuccheri"}), AIMessage("Limita gli zuccheri [1]."), COERENTE]` → fasi `["avvio", "lettura", "ragionamento", "strumento", "ragionamento", "revisione"]`, il passo `strumento` è "Cerco nelle linee guida", la risposta è uguale a quella di `rispondi` con le stesse risposte del modello.
  - `test_passi_fuori_ambito`: `[{"ambito": "fuori_ambito", "motivo": "meteo"}, AIMessage("Non posso.")]` → `["avvio", "lettura", "rifiuto"]`.
  - `test_passi_al_limite`: `replace(IMPOSTAZIONI, max_iterazioni=1)`, `[IN_AMBITO, chiamata("cerca_linee_guida", {"query": "x"})]` → ultimo passo `limite`, `risposta.limite_raggiunto` vero.
  - `test_passi_rimando_del_revisore`: `[IN_AMBITO, AIMessage("Prima."), {"esito": "non_coerente", "motivo": "m"}, AIMessage("Seconda."), COERENTE]` → `[…, "revisione", "correzione", "revisione"]`.
  - `test_passi_server_non_disponibile`: `caricatore(mancanti=["mcp_prodotti"])` → secondo passo "Strumenti dei prodotti non disponibili: proseguo senza".
  - `test_esegui_turno_tempo_scaduto`: `replace(IMPOSTAZIONI, tempo_massimo=0.05)`, `FintoModello(..., ritardo=1)` → consumando il generatore si ottiene `ErroreAgente` con `stato_http` 504, dopo aver ricevuto almeno `avvio` e `lettura`.
  - `test_chiusura_anticipata_ferma_il_grafo`: consumare fino al primo passo `ragionamento` (router eseguito: una chiamata al modello), chiamare `aclose()` sul generatore → `len(modello.chiamate) == 1` (il nodo agente non parte).
- [ ] **Passo 2:** `uv run pytest tests/test_servizio.py -v` → i nuovi test FAIL (`esegui_turno` non esiste).
- [ ] **Passo 3:** implementare. Il grafo gira con `grafo.astream(ingresso, config=…, stream_mode=["updates", "values"])`: su `("updates", {nodo: …})` si ricorda `nodo`; su `("values", stato)` si salva lo stato e, se c'è un nodo ricordato, si producono `passi_dopo(nodo, stato, impostazioni)` e si azzera il nodo. Lo stato dell'ultimo `values` sostituisce il risultato di `ainvoke` nel resto della funzione (citazioni, aggiunte), che non cambia. Tempo massimo: `scadenza = loop.time() + impostazioni.tempo_massimo` calcolata prima del grafo; ogni `await anext(iteratore)` dentro `async with asyncio.timeout_at(scadenza)`; i `yield` fuori. `TimeoutError` → `tempo_scaduto()`, errori OpenAI → `modello_non_raggiungibile()`, come oggi. `finally: await iteratore.aclose()`. `rispondi` consuma `esegui_turno` e restituisce l'ultimo elemento. Aggiornare la docstring del modulo.
- [ ] **Passo 4:** `uv run pytest -v` → tutti PASS, compresi i test esistenti di servizio, grafo e API.
- [ ] **Passo 5:** commit `feat(agente): servizio che produce i passi del turno`.

### Task 3: endpoint `POST /messaggio/flusso`

**File:**
- Modifica: `agente/src/agente/app.py`, `agente/src/agente/risposte_fisse.py`
- Test: `agente/tests/test_flusso.py`

**Interfacce:**
- Usa: Task 2 (`servizio.esegui_turno`), Task 1 (`Passo`, `AVVIO`, `LETTURA`, `testo_strumento`), `risposte_fisse.rispondi(richiesta) -> Risposta`.
- Produce:
  - `risposte_fisse.esegui_turno(richiesta) -> AsyncIterator[Passo | Risposta]`: calcola subito la risposta fissa (un `ErroreAgente` delle parole chiave risale prima di ogni passo); produce `AVVIO`, `LETTURA`, `Passo("ragionamento", "Scelgo come rispondere")`, un passo `strumento` per ogni voce di `risposta.strumenti` (con `testo_strumento`), `Passo("revisione", "Controllo la risposta")`, poi la risposta; attesa di `RITARDO_PASSI_FINTI = 1.0` secondi prima di ogni passo.
  - `app.riga(evento: Passo | Risposta) -> bytes` e la rotta `POST /messaggio/flusso`.

- [ ] **Passo 1: test che falliscono** in `test_flusso.py` (fixture `con_grafo` e `RICHIESTA` importate da `test_api_grafo`; helper `righe(risposta) -> list[dict]` che fa `json.loads` di ogni riga non vuota; con `AGENTE_FINTO=1` si mette `RITARDO_PASSI_FINTI` a 0 con `monkeypatch`):
  - `test_flusso_ndjson_con_passi_e_risposta`: stesse risposte del modello di `test_post_messaggio_da_capo_a_fondo` → stato 200, `content-type` inizia con `application/x-ndjson`, tutte le righe tranne l'ultima hanno `tipo` `passo` con `fase` e `testo`, l'ultima ha `tipo` `risposta`.
  - `test_ultima_riga_uguale_a_post_messaggio`: la `risposta` dell'ultima riga è uguale a `client.post("/messaggio", …).json()` ottenuta preparando di nuovo le stesse risposte del modello.
  - `test_flusso_modello_irraggiungibile`: modello finto che solleva `openai.APIConnectionError` (come in `test_modello_irraggiungibile_503_nel_formato_del_contratto`) → stato HTTP 200, ultima riga `{"tipo": "errore", "stato": 503, "errore": {"codice": "modello_non_raggiungibile", …}}`.
  - `test_flusso_errore_imprevisto`: `monkeypatch` di `servizio.esegui_turno` con un generatore che produce `AVVIO` e poi solleva `RuntimeError` → righe `[passo, errore]`, `stato` 500, `codice` `errore_interno`.
  - `test_flusso_richiesta_non_valida`: `{"messaggio": ""}` → 422 con il corpo `richiesta_non_valida` di oggi.
  - `test_flusso_agente_finto`: `AGENTE_FINTO=1` → almeno 2 righe `passo`, poi `risposta` uguale a `POST /messaggio` con lo stesso messaggio.
  - `test_flusso_agente_finto_parola_chiave_errore`: una parola chiave d'errore di `PAROLE_CHIAVE` → una sola riga `errore` con lo stato e il codice di quella parola.
- [ ] **Passo 2:** `uv run pytest tests/test_flusso.py -v` → FAIL (404 sulla rotta).
- [ ] **Passo 3:** implementare. `riga`: `Passo` → `{"tipo": "passo", "fase", "testo"}`, `Risposta` → `{"tipo": "risposta", "risposta": risposta.model_dump()}`, codificato con `json.dumps(..., ensure_ascii=False) + "\n"`. La rotta sceglie `risposte_fisse.esegui_turno` o `servizio.esegui_turno` come `POST /messaggio`, e restituisce `StreamingResponse(generatore, media_type="application/x-ndjson")`; il generatore avvolge gli eventi: `ErroreAgente` → riga errore con `stato_http`, codice e messaggio; altra `Exception` → `logger.error(..., exc_info=…)` e riga errore 500 con `MESSAGGIO_ERRORE_INTERNO`.
- [ ] **Passo 4:** `uv run pytest -v` → tutti PASS.
- [ ] **Passo 5:** commit `feat(agente): POST /messaggio/flusso con i passi in NDJSON`.

### Task 4: documentazione e PR

**File:**
- Modifica: `docs/contratti/messaggi.md`, `agente/README.md`, `CLAUDE.md` ("Stack e indirizzi"), `docs/agente/appunti-presentazione.md`, `docs/decisioni/0015-avanzamento-agente-a-passi.md` e indice (stato), `docs/agente/specifica-avanzamento.md` solo se l'implementazione si è discostata.

- [ ] **Passo 1:** `messaggi.md`: nuova sezione `POST /messaggio/flusso` (dopo `POST /messaggio`): corpo, righe, tabella delle fasi con i testi, errori, tempi; in "Fuori da questa versione" resta solo lo streaming del testo della risposta, con il rimando alla 0015.
- [ ] **Passo 2:** `agente/README.md`: endpoint nuovo, esempio `curl -N`, comportamento con `AGENTE_FINTO=1`. `CLAUDE.md`: in "Stack e indirizzi" aggiungere `POST /messaggio/flusso` e la 0015 accanto a `POST /messaggio`. Appunti: scelta (NDJSON + W1, perché), domanda probabile ("perché non SSE / perché i testi non li scrive il modello"), collegamento con Carlo (Issue #68).
- [ ] **Passo 3:** stato della 0015: `accettata (2026-12-15, PR #n)` se Carlo l'ha approvata, altrimenti resta `proposta`; indice allineato.
- [ ] **Passo 4:** `uv run pytest` in `agente/` → tutti PASS; prova a mano con `AGENTE_FINTO=1 uv run agente` e `curl -N -X POST localhost:8000/messaggio/flusso -H "Content-Type: application/json" -d '{"messaggio":"ciao","cronologia":[]}'` → righe che arrivano una al secondo.
- [ ] **Passo 5:** commit `docs(agente): contratto e documentazione del flusso dei passi`, push, PR verso il ramo di sviluppo con titolo `feat(agente): passi dell'agente durante l'elaborazione (POST /messaggio/flusso)`, revisore `Giacooo`, riferimento alla Issue #68 (non la chiude: la chiude il lavoro di Carlo).
