# Piano di implementazione dell'applicazione web

> **Per chi esegue con Claude Code:** SOTTO-SKILL RICHIESTA: usare superpowers:subagent-driven-development (consigliata) o superpowers:executing-plans, un'attività alla volta. I passi usano le caselle (`- [ ]`).

**Obiettivo:** pagina di chat, conversazioni salvate e avvio con `docker compose up`, pronti a collegare l'agente di Emanuele e la ricerca di Michele senza riscrivere nulla.

**Architettura:** front-end (pagina e proxy `/api`) → back-end (API, PostgreSQL) → agente via HTTP. Si parte con un agente finto che rispetta il contratto; solo `web/backend/agente_remoto.py` conosce il formato dell'agente.

**Tecnologie:** Python 3.13, FastAPI, httpx, pg8000, PostgreSQL 17, JavaScript senza framework, `marked`, `DOMPurify`, pytest, test runner di Node, Docker Compose.

**Specifica:** [2026-11-30-applicazione-design.md](2026-11-30-applicazione-design.md). "§" rimanda alle sue sezioni.

## Vincoli globali

- Codice, commenti, messaggi e documentazione in italiano. Commenti solo dove spiegano una scelta.
- Si lavora solo in `web/` e `docs/web/`, più i file condivisi indicati nelle attività 9 e 11. Mai in `agente/`, `mcp_prodotti/`, `mcp_linee_guida/`.
- Branch da `dev` aggiornato, mai commit su `main` o `dev`. Conventional Commits in italiano con ambito `web` o `compose`. `git add` per nome, mai `git add .`.
- **Per ora si lavora solo in locale: commit sì, niente push e niente PR** (deciso da Carlo il 2026-11-30). Dove il piano scrive "push" o "PR", il passo è sospeso fino al suo sì. Le PR le unisce una persona.
- Il contratto dei messaggi è unito (PR #14). La decisione 0011 è `accettata` (PR #15, 2026-12-01): per pubblicare manca solo il via di Carlo.
- **Autonomia** (Carlo, 2026-11-30): i dettagli li decide chi sviluppa e li scrive qui; i compagni si sentono solo per un blocco vero.
- Autore dei commit: indirizzo `noreply` di GitHub, come nel progetto della lezione 3, perché il repository è pubblico.
- Branch locali in catena: `docs/web-specifica` → `feature/web-backend` → `feature/web-frontend` → `feature/compose-avvio` → `feature/compose-agente` (che contiene anche un'unione locale di `dev`), ciascuno dal precedente. Alla pubblicazione, dopo ogni unione con squash, si riporta il successivo su `dev` con `git rebase --onto origin/dev <punta del branch precedente>`.
- **Pubblicazione (2026-12-05):** la catena non si pubblica. Al suo posto un solo branch, `feature/web-interfaccia`, nato da `origin/dev` a `f703d61`, con `web/` e `docs/web/` presi da `feature/compose-agente` e i file condivisi uniti a mano partendo dalla versione di Emanuele; una sola PR verso `dev`. Motivo: dopo 23 PR dei compagni la catena con i rebase sarebbe stata lenta e piena di conflitti.
- Base da copiare e adattare, in sola lettura, detta **L6**: il progetto della lezione 6, `assistente-laboratorio` (fuori da questo repository).
- Versioni: `fastapi==0.163.1`, `uvicorn==0.54.0`, `httpx==0.28.1`, `pg8000==1.31.6`, `python-dotenv==1.2.4`, `pytest==9.1.1`, `PyYAML==6.0.3` e `jsdom==31.0.1` solo per i test, `marked` 18.2.0, `DOMPurify` 3.4.18, immagini `python:3.13-slim` e `postgres:17.12-alpine`.
- Porte (dal 2026-12-05): front-end `127.0.0.1:8080`, back-end `127.0.0.1:8081`, PostgreSQL non esposto; 8000, 8001 e 8002 sono di agente e server MCP, pubblicate su `127.0.0.1` da Emanuele. Prima erano back-end 8001 e front-end 8002.
- Valori: messaggio 1-4000 caratteri; titolo 1-100; titolo automatico 50; `AGENTE_TIMEOUT` 660 s (dal 2026-12-05, contratto "Tempi"; prima 120); proxy +30 s; scadenza del turno +60 s; ricontrollo della pagina ogni 3 s.
- Errori HTTP di back-end e front-end sempre `{"errore": "testo"}`; quelli dell'agente hanno `{"errore": {"codice", "messaggio"}}`. Mai traceback al browser.
- I test non usano mai LM Studio, la rete o il database delle conversazioni.
- Comandi Python dei test da `web/`, con l'ambiente `web/.venv` (Python 3.13, escluso da `web/.gitignore`). Si crea all'inizio dell'attività 2; scaricare pacchetti richiede il sì di Carlo, una volta per tutte le librerie elencate.

## Rischi da verificare

Casi che la specifica lascia impliciti; ognuno ha il suo test nell'attività indicata.

1. L'agente risponde con caratteri NUL, mezza emoji o `NaN`, che PostgreSQL rifiuta: `502`, errore nella chat, chat libera (attività 3).
2. Un'eccezione imprevista durante la chiamata all'agente: la chat non resta occupata per sempre (attività 5).
3. Una risposta arriva dopo la scadenza del turno o dopo un turno nuovo: viene scartata (attività 4).
4. Due schede inviano insieme nella stessa chat: una sola domanda salvata, l'altra riceve `409` e il testo torna nella casella (attività 5 e 8).
5. Una fonte con `url` `javascript:...` o una risposta con HTML malevolo: mostrata come testo, mai eseguita (attività 7).

## File

```
docs/contratti/messaggi.md          contratto (di Emanuele, attività 1)
docker-compose.yml .env.example     avvio (attività 9)
web/
├─ .dockerignore  pytest.ini  requirements-dev.txt  compose.prove.yml
├─ agente_finto/  __init__ __main__ app.py  requirements.txt
├─ backend/       __init__ __main__ app.py archivio.py agente_remoto.py configurazione.py
│                 requirements.txt Dockerfile
├─ frontend/      __init__ __main__ app.py configurazione.py contratto.py
│  │              requirements.txt Dockerfile  contratto/openapi-backend.json
│  └─ statico/    index.html stile.css app.js vista.js api.js logica.js markdown.js
│                 vendor/ (marked, DOMPurify, licenze)
└─ tests/         finti.py conftest.py test_*.py js/*.test.mjs js/package*.json
```

| File | Responsabilità |
|---|---|
| `backend/agente_remoto.py` | chiamata e controllo del contratto; unico a conoscerlo |
| `backend/archivio.py` | PostgreSQL: conversazioni, messaggi, turni |
| `backend/app.py` | API HTTP |
| `statico/api.js` | chiamate al back-end |
| `statico/logica.js` | funzioni pure (date, testi, fonti) |
| `statico/markdown.js` | Markdown → HTML ripulito |
| `statico/vista.js` | costruzione degli elementi della pagina |
| `statico/app.js` | stato ed eventi |

---

### Attività 0: pubblicare specifica e piano

**Branch:** `docs/web-specifica` (già creato) · **PR:** nessuna approvazione, la unisce Carlo.

- [x] **Passo 1:** dopo l'approvazione del piano, `git add docs/web/2026-11-30-applicazione-design.md docs/web/2026-11-30-applicazione-piano.md` e commit `docs(web): specifica e piano dell'applicazione`.
- [ ] **Passo 2:** con il sì di Carlo, push e PR verso `dev`.

---

### Attività 1: contratto dei messaggi — fatta

- [x] Bozza di Emanuele approvata da Carlo e unita (PR #14, `docs/contratti/messaggi.md`).
- [x] Confronto con §6 e adattamento: aggiunti `citazioni_scartate`, codici `422`/`504`/`500`, `504` dell'agente che resta `504`. Nessun'altra differenza che cambi il lavoro.

---

### Attività 2: agente finto e prove di conformità

**Branch:** `feature/web-backend` (attività 2-5).

**Passo 0:** creare il branch da `docs/web-specifica`, leggere `docs/contratti/messaggi.md`, creare `web/.venv` e installare le librerie (con il sì di Carlo).

**File:** crea `web/pytest.ini`, `web/requirements-dev.txt`, `web/.dockerignore`, `web/.gitignore` (`.env`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `node_modules/`), `web/agente_finto/*`, `web/tests/test_agente_finto.py`, `web/tests/test_conformita_agente.py`.

**Produce:** `agente_finto.app.crea_app(attesa_lenta: float = 20) -> FastAPI`; avvio `python -m agente_finto` (porta 8000, `AGENTE_HOST` predefinito `127.0.0.1`).

- [x] **Passo 1:** test in `test_agente_finto.py`, con `TestClient`:

```python
def test_risposta_semplice_dichiara_di_essere_finta(client):
    r = client.post("/messaggio", json=corpo("ciao"))
    assert r.status_code == 200
    assert r.json()["risposta"].startswith("**[AGENTE FINTO]**")
    assert r.json()["fonti"] == [] and r.json()["strumenti"] == []

def test_conta_i_turni_ricevuti(client):
    coppia = [{"ruolo": "utente", "testo": "ciao"}, {"ruolo": "assistente", "testo": "eccomi"}]
    assert "turni ricevuti: 0" in client.post("/messaggio", json=corpo("ciao")).json()["risposta"]
    assert "turni ricevuti: 1" in client.post("/messaggio", json=corpo("ancora", coppia)).json()["risposta"]

@pytest.mark.parametrize("testo,strumenti,fonti", [
    ("sono allergico", 2, 0), ("linee guida sui dolci", 1, 1), ("vuoto", 1, 0),
    ("non disponibile", 1, 0)])
def test_scenari(client, testo, strumenti, fonti): ...   # conta gli elementi

@pytest.mark.parametrize("testo,esito,codice", [
    ("vuoto", "vuoto", "nessun_prodotto"),
    ("non disponibile", "errore", "strumento_non_disponibile")])
def test_esito_e_codice(client, testo, esito, codice):
    s = client.post("/messaggio", json=corpo(testo)).json()["strumenti"][0]
    assert (s["esito"], s["codice"]) == (esito, codice)

def test_limite(client):
    assert client.post("/messaggio", json=corpo("limite")).json()["limite_raggiunto"] is True

def test_errore_modello(client):
    r = client.post("/messaggio", json=corpo("errore modello"))
    assert r.status_code == 503 and r.json()["errore"]["codice"] == "modello_non_raggiungibile"

def test_salute(client):
    assert client.get("/salute").status_code == 200
```

Inoltre: ogni risposta `200` valida ha tutti i campi del contratto, compreso `citazioni_scartate`; ruolo sconosciuto o cronologia mancante `422 richiesta_non_valida`; `rotto` risponde `200` senza il campo `risposta`; `lento` con `attesa_lenta=0` risponde; messaggio vuoto `422` nella forma `{"errore": {"codice": "richiesta_non_valida", "messaggio": ...}}`; la risposta `allerg` contiene una riga di tabella `|---|`.
- [x] **Passo 2:** `python -m pytest tests/test_agente_finto.py` → fallisce: modulo inesistente.
- [x] **Passo 3:** implementare secondo la tabella di §9. Prodotti e testi segnaposto ("Prodotto A", "Documento di esempio"); nessun valore nutrizionale né esito di allergene che sembri reale. Prima corrispondenza nell'ordine della tabella, `errore modello`, `rotto`, `lento` prima degli altri.
- [x] **Passo 4:** test verdi.
- [x] **Passo 5:** `test_conformita_agente.py`: usa `AGENTE_PROVA_URL` se presente (marcatore `agente_vero`), altrimenti l'agente finto. Controlla solo ciò che vale per qualunque agente: tutti i campi e i tipi di `docs/contratti/messaggi.md`, `esito` in {`ok`, `vuoto`, `errore`}, JSON standard, ogni `[numero]` citato tra le fonti, cronologia con una coppia accettata, `GET /salute` `200`, richiesta senza `messaggio` → `422 richiesta_non_valida`; `/salute` con `stato` `ok`.
- [x] **Passo 6:** `python -m pytest` → tutto verde. Commit `feat(web): agente finto e prove di conformità`.

---

### Attività 3: configurazione e client dell'agente

**File:** crea `web/backend/__init__.py`, `configurazione.py`, `agente_remoto.py`, `requirements.txt`; test `test_backend_configurazione.py`, `test_agente_remoto.py`.

**Produce:**

```python
class ConfigurazioneBackend: database, host, porta, agente_url, agente_timeout: int, log_level
class ErroreAgente(Exception): stato: int          # stato HTTP verso la pagina; str(e) è il messaggio leggibile
@dataclass(frozen=True)
class RispostaAgente: risposta: str; fonti: list[dict]; strumenti: list[dict]; limite_raggiunto: bool
class AgenteRemoto:
    def __init__(self, url: str, timeout: int, client: httpx.Client | None = None)
    def invia(self, messaggio: str, cronologia: list[dict]) -> RispostaAgente
```

- [x] **Passo 1:** adattare i test L6 `test_backend_configurazione.py` e `test_backend_agente_remoto.py`. Aggiungere: `AGENTE_TIMEOUT` predefinito 120, intero tra 1 e 3600, altrimenti errore che nomina la variabile. Per il client, con `httpx.MockTransport`:

| Test | Atteso |
|---|---|
| risposta valida | `RispostaAgente` con tutti i campi; campi extra ignorati; `direttiva`, `pagina`, `url`, `estratto`, `codice`, `risultato` assenti → `None`; `limite_raggiunto` assente o `null` → `False` |
| corpo inviato | esattamente `messaggio` e `cronologia` |
| connessione rifiutata | stato 503 |
| fuori tempo | stato 504 |
| HTTP 503 `modello_non_raggiungibile` | stato 503, messaggio dell'agente |
| HTTP 504 `tempo_scaduto` | stato 504, messaggio dell'agente |
| HTTP 422 `richiesta_non_valida` | stato 502, messaggio dell'agente |
| HTTP 500 con `{"errore": {"codice": "c", "messaggio": "x"}}`, codice sconosciuto | stato 502, messaggio che contiene `x` |
| HTTP 500 con `{"errore": "x"}`, altra forma o senza JSON | stato 502, testo generico `codice 500` |
| ogni campo mancante o di tipo errato, `esito="altro"`, `numero=0`, `durata_ms=-1` o booleano, `risposta=""` (parametrizzato) | stato 502 |
| `"\u0000"`, `"\ud800"` e `NaN` in risposta, fonti o strumenti | stato 502 |
| `esito="vuoto"` | accettato |
| qualunque altro `httpx.HTTPError` | stato 502 |

- [x] **Passo 2:** eseguire → falliscono.
- [x] **Passo 3:** implementare partendo da L6. `httpx.Timeout(timeout, connect=5)`. JSON letto con `parse_constant` che rifiuta `NaN` e infiniti; il controllo del testo percorre l'intera risposta.
- [x] **Passo 4:** test verdi. Commit `feat(web): client dell'agente con controllo del contratto`.

---

### Attività 4: archivio PostgreSQL

**File:** crea `web/backend/archivio.py`, `web/compose.prove.yml`, `web/tests/finti.py`, `conftest.py`, `test_archivio.py`.

**Consuma:** `ParametriDatabase`, `RispostaAgente`.

**Produce:**

```python
class ErroreDatabase(Exception); class ChatOccupata(Exception)
@dataclass(frozen=True)
class Chat: id: int; titolo: str | None; creata: datetime; in_corso: bool
class VoceElenco: id: int; titolo: str | None; creata: datetime; ultimo_messaggio: datetime | None
class MessaggioSalvato: ruolo: str; testo: str; fonti: list[dict]; strumenti: list[dict]; limite_raggiunto: bool; data: datetime
class TurnoIniziato: turno_id: str; domanda: MessaggioSalvato; cronologia: list[dict]   # solo testi, senza la domanda nuova

def coppie_completate(messaggi: list[MessaggioSalvato]) -> list[dict]
    # solo ogni "utente" seguito subito da "assistente": [{"ruolo", "testo"}, ...]

class ArchivioPostgres:                      # e ArchivioMemoria in tests/finti.py, stessi metodi
    def __init__(self, parametri: ParametriDatabase, scadenza_turno: int)
    def prepara(self) -> None
    def recupera_interrotte(self) -> int
    def crea(self) -> Chat
    def elenca(self) -> list[VoceElenco]
    def leggi(self, chat_id: int) -> tuple[Chat, list[MessaggioSalvato]] | None
    def rinomina(self, chat_id: int, titolo: str) -> Chat | None
    def elimina(self, chat_id: int) -> bool
    def inizia_turno(self, chat_id: int, domanda: str, titolo_automatico: str) -> TurnoIniziato | None
    def concludi(self, chat_id: int, turno_id: str, esito: RispostaAgente) -> MessaggioSalvato | None
    def fallisci(self, chat_id: int, turno_id: str, testo: str) -> MessaggioSalvato | None
```

`None` significa chat inesistente; per `concludi` e `fallisci` anche turno non più valido.

- [x] **Passo 1:** fixture `archivio` parametrizzata: `memoria` sempre, `postgres` solo con `PROVE_POSTGRES=1` (database `prove` di `compose.prove.yml`, porta `127.0.0.1:5434`, senza volume). Test:

```python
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

def test_coppie_completate(): ...
    # utente+errore, utente senza risposta (turno scaduto) e utente in fondo esclusi; ordine mantenuto

def test_errore_conserva_domanda_e_memoria(archivio): ...
    # dopo un turno riuscito e uno con fallisci(): ruoli utente, assistente, utente, errore;
    # il turno seguente riceve solo la coppia del primo

def test_chat_separate(archivio): ...             # la memoria di una non compare nell'altra
def test_secondo_turno_occupata(archivio): ...    # ChatOccupata, una sola domanda salvata
def test_elimina_occupata(archivio): ...          # ChatOccupata
def test_turno_scaduto_si_libera(archivio_scadenza_zero): ...
    # nuovo inizia_turno riesce; concludi col vecchio turno_id -> None e nulla cambia
def test_recupera_interrotte(archivio): ...
    # 1; ultimo messaggio di ruolo errore che contiene "interrotta"; chat libera
def test_titolo(archivio): ...
    # automatico solo al primo messaggio e mai sopra un nome dato da rinomina
def test_elenco_dalla_piu_recente(archivio): ...  # conta ultimo messaggio, altrimenti creata
def test_elimina_cancella_i_messaggi(archivio): ...
```

Più, da L6: database irraggiungibile → `ErroreDatabase`; chat inesistente → `None`/`False` per ogni metodo.
- [x] **Passo 2:** eseguire → falliscono.
- [x] **Passo 3:** implementare da L6 con le tabelle di §7.2. `inizia_turno` usa `SELECT ... FOR UPDATE` in una transazione breve, confronta `in_corso_da` con `scadenza_turno` e crea un `turno_id` (UUID). `concludi` e `fallisci` agiscono solo se il `turno_id` coincide. Nessuna transazione resta aperta durante la chiamata all'agente.
- [x] **Passo 4:** test verdi in memoria; poi `docker compose -f compose.prove.yml up -d --wait`, `PROVE_POSTGRES=1`, test verdi, `down`.
- [x] **Passo 5:** commit `feat(web): archivio delle conversazioni in PostgreSQL`.

---

### Attività 5: API del back-end

**File:** crea `web/backend/app.py`, `__main__.py`, `Dockerfile`; test `test_backend_app.py`, `test_backend_avvio.py`, `test_indipendenza.py`.

**Consuma:** `ArchivioPostgres`, `AgenteRemoto`. **Produce:** `crea_app(archivio, agente) -> FastAPI` e le rotte di §7.1.

Nei messaggi dell'API: `ruolo`, `testo`, `fonti`, `strumenti`, `limite_raggiunto`, `data`. `fonti` e `strumenti` hanno schemi OpenAPI espliciti con i campi di §6.

- [x] **Passo 1:** adattare i test L6 e aggiungere:

| Test | Atteso |
|---|---|
| invio riuscito | `200`, `domanda` e `risposta` con fonti e strumenti |
| agente 503, 504, 502 | stesso codice e `errore`; nella chat `utente` + `errore`; chat libera; nuovo invio riuscito |
| `invia` solleva `RuntimeError` | `500` generico, messaggio di ruolo `errore`, chat libera, nessun traceback nella risposta |
| secondo invio a turno aperto (agente finto bloccato da `threading.Event`) | `409`, agente chiamato una volta, una domanda salvata |
| elimina a turno aperto | `409` |
| turno scaduto prima della risposta | `409`, risposta non salvata |
| messaggio di 4000 caratteri / 4001 / spazi / NUL | `200` / `422` / `422` / `422` |
| `PATCH` con 1, 100, 101 caratteri, spazi | `200`, `200`, `422`, `422` |
| id inesistente su ogni rotta | `404` |
| archivio irraggiungibile | `503`, anche per `POST` messaggi |
| `/salute`, `/docs`, `/openapi.json` | `200` |
| agente riceve i testi della sola chat scelta | verificato su due chat alternate |
| dopo un errore, invio riuscito | la domanda fallita non è nella cronologia inviata |

`test_backend_avvio.py`: uscite 2 (configurazione) e 3 (database), `recupera_interrotte` chiamata dopo `prepara`, archivio creato con `AGENTE_TIMEOUT + 60`.
`test_indipendenza.py`: `backend` e `frontend` non si importano tra loro e nessuno dei due importa `agente_finto`.
- [x] **Passo 2:** eseguire → falliscono.
- [x] **Passo 3:** implementare secondo §7.3, gestori `def` sincroni come in L6. L'eccezione imprevista chiama `fallisci` prima di rispondere `500`.
- [x] **Passo 4:** `python -m pytest` → verde. Build: `docker build -f backend/Dockerfile .` da `web/` → riuscita.
- [x] **Passo 5:** commit `feat(web): API delle conversazioni` (fatto in locale). Poi, con il sì di Carlo, PR `feat(web): back-end e agente finto`.

---

### Attività 6: server del front-end e contratto OpenAPI

**Branch:** `feature/web-frontend` (attività 6-8), dal branch precedente.

**File:** crea `web/frontend/` (parte Python), `contratto/openapi-backend.json`, `Dockerfile`; test `test_frontend_app.py`, `test_frontend_configurazione.py`, `test_frontend_contratto.py`, `test_frontend_avvio.py`.

**Produce:** `crea_app(client_backend: httpx.Client, contratto: dict | None = None) -> FastAPI`; `python -m frontend.contratto` rigenera il contratto dal back-end acceso.

- [x] **Passo 1:** adattare i test L6. Aggiungere: `PATCH /api/chat/1` inoltrato; percorso fuori contratto e `/api/openapi.json` → `404`; back-end spento `503`, fuori tempo `504`; attesa del proxy = `AGENTE_TIMEOUT + 30`; `.mjs` e `.js` serviti come `text/javascript`; il contratto salvato è identico a quello generato da `backend.app.crea_app`; intestazione `Content-Security-Policy` con `default-src 'self'` sulla pagina.
- [x] **Passo 2:** eseguire → falliscono.
- [x] **Passo 3:** implementare da L6 e generare il contratto.
- [x] **Passo 4:** test verdi. Commit `feat(web): server del front-end e proxy verso il back-end` (fatto in locale).

---

### Attività 7: logica della pagina e Markdown sicuro

**File:** crea `statico/api.js`, `logica.js`, `markdown.js`, `vendor/`; test `tests/js/logica.test.mjs`, `markdown.test.mjs`, `api.test.mjs`, `package.json` e `package-lock.json` (solo `jsdom`), `test_frontend_js.py`.

**Produce:**

```js
// logica.js
dataElenco(iso, adesso)      // "oggi, 10:42" | "ieri, 16:05" | "18 novembre" | "18 novembre 2025"
testoErrore(codice, corpo)
descriviFonte(fonte)         // {etichetta: "[1]", testo: "Linee guida CREA 2018 – direttiva – sezione, p. 45", url: string|null, estratto: string|null}
descriviStrumento(s)         // {nome, argomenti, esito: "ok" | "vuoto (nessun_prodotto)" | "errore (strumento_non_disponibile)", durata: "120 ms" | "1,2 s", risultato: string|null}
domandaValida(testo)         // non vuota, al massimo 4000 caratteri
// markdown.js
rendiMarkdown(testo, {marked, purificatore})   // -> stringa HTML ripulita
// api.js: elencaChat creaChat leggiChat rinominaChat eliminaChat inviaMessaggio; class ErroreApi {message, codice}
```

- [x] **Passo 1:** scaricare con `npm pack marked@18.2.0 dompurify@3.4.18` **dopo il sì di Carlo** (nome, fonte npm, dimensione); copiare in `vendor/` la build ES di ciascuno e le licenze; annotare le versioni in `vendor/LEGGIMI.md`.
- [x] **Passo 2:** test JavaScript, con `adesso` fissato e `TZ=UTC`:

```js
test("data di oggi e di ieri a cavallo della mezzanotte", () => {
  const adesso = new Date("2026-11-30T00:05:00Z");
  assert.equal(dataElenco("2026-11-30T00:01:00Z", adesso), "oggi, 00:01");
  assert.equal(dataElenco("2026-11-29T23:59:00Z", adesso), "ieri, 23:59");
});
test("url javascript scartato", () => {
  assert.equal(descriviFonte({ numero: 1, documento: "D", sezione: "S", url: "javascript:alert(1)" }).url, null);
});
test("html malevolo neutralizzato", () => {
  for (const t of ["<script>x</script>", "<img src=x onerror=x>", "[a](javascript:x)", "<a href='data:text/html,x'>a</a>", "![i](http://x/y.png)", "<form><input></form>", "<p style='position:fixed'>x</p>"]) {
    const h = rendiMarkdown(t, dipendenze);
    assert.doesNotMatch(h, /<script|<img|onerror|href="(javascript|data)|<form|<input|style=/i);
  }
});
test("elenchi, grassetto e tabelle", () => { /* contiene <ul>, <strong>, <table> */ });
test("collegamenti esterni", () => { /* target="_blank" e rel="noopener noreferrer" */ });
```

Inoltre: fonte senza `direttiva`, `pagina` e `url`; argomenti lunghi; `risultato` oggetto mostrato come JSON indentato; ogni operazione di `api.js` presente nel contratto OpenAPI; risposta non JSON e rete assente → `ErroreApi`.
- [x] **Passo 3:** eseguire → falliscono. In `tests/js`: `npm ci`, poi `node --test`.
- [x] **Passo 4:** implementare. Il purificatore usa una lista di elementi ammessi (testo, elenchi, tabelle, codice, citazioni, titoli, collegamenti).
- [x] **Passo 5:** test verdi, anche da `python -m pytest` (saltati con motivo se Node manca). Commit `feat(web): logica della pagina e Markdown sicuro`.

---

### Attività 8: pagina

**File:** crea `statico/index.html`, `icona.svg`, `stile.css`, `vista.js`, `app.js`; test `test_frontend_pagina.py`, `tests/js/vista.test.mjs`, `tests/js/app.test.mjs`.

**Consuma:** attività 7. **Produce:** la pagina di §8.

```js
// vista.js (ricevono il documento, restituiscono elementi)
bollaMessaggio(doc, messaggio, rendi); pannelloFonti(doc, fonti); pannelloStrumenti(doc, strumenti); voceElenco(doc, voce, aperta, adesso)
// app.js
avvia({ documento, api, rendi, adesso, programma })   // dipendenze passate, per i test con jsdom
```

- [x] **Passo 1:** prima di scrivere, usare la skill frontend-design partendo dallo schema della traccia: palette, caratteri di sistema, contrasto AA. Nessuna risorsa esterna.
- [x] **Passo 2:** test con `jsdom` e API finta:

| Test | Atteso |
|---|---|
| messaggio utente con `<b>` | mostrato come testo |
| ruolo `errore` | classe e `role="alert"`, distinto dalle risposte |
| `limite_raggiunto: true` | avviso nella risposta |
| fonti e strumenti | sotto la risposta; `estratto` in `<details>` chiuso, come testo; strumenti in `<details>` chiuso con il conteggio; nessun riquadro se vuoti |
| Invio, Maiusc+Invio, composizione IME, testo vuoto | invia, a capo, niente, niente |
| durante l'attesa | indicatore visibile; invio ed elimina disattivati; altra chat apribile ma non inviabile; una sola chiamata con doppio Invio |
| cambio chat durante l'attesa | la risposta non compare nella chat sbagliata |
| errore 502, 503 agente, 504 | la chat viene riletta: domanda ed errore visibili, invio riattivato |
| 409 su invio | avviso, testo di nuovo nella casella |
| front-end, back-end o database non raggiungibili | avviso nella chat, testo di nuovo nella casella, invio riattivato |
| chat aperta con `in_corso: true` | attesa visibile; ricontrollo dopo 3 s fino a fine; un solo timer; si ferma se si cambia chat |
| nuova conversazione con chat vuota aperta | nessuna nuova creazione |
| rinomina e elimina | `PATCH` inviata; elimina solo dopo conferma |
| elenco vuoto, chat eliminata da un'altra scheda | messaggio chiaro, pagina utilizzabile |

`test_frontend_pagina.py`: lingua `it`, etichette accessibili, `aria-live` sui messaggi, testo dell'avviso esattamente "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta.", nessun URL esterno nei file statici (esclusi `vendor/`).
- [x] **Passo 3:** eseguire → falliscono.
- [x] **Passo 4:** implementare. L'errore 503 dell'agente si distingue da quello del database rileggendo la chat: se la rilettura mostra la domanda, è salvata; se no, il testo torna nella casella.
- [x] **Passo 5:** test verdi. Avviare agente finto, PostgreSQL di prova, back-end e front-end sul PC e guardare la pagina nel browser a 1280 e 375 px: nessuno scorrimento orizzontale, tabelle larghe e parole lunghissime contenute, tastiera utilizzabile.
- [x] **Passo 6:** commit locale `feat(web): pagina di chat`. Ancora sospesa, fino al sì di Carlo: PR `feat(web): interfaccia web`.

---

### Attività 9: Docker Compose e documentazione di avvio

**Branch:** `feature/compose-avvio` · **PR:** approva Emanuele o Michele.

**File:** crea `docker-compose.yml`, `.env.example`; modifica `.gitignore`, `README.md`, `CLAUDE.md` (Comandi e stato); crea `web/agente_finto/Dockerfile`, `web/tests/test_compose.py`.

- [x] **Passo 1:** test che leggono il YAML: servizi e porte della tabella di §10; `agente`, `db` e `mcp_prodotti` senza `ports`; porte solo su `127.0.0.1`; volume `dati-postgres`; `backend` aspetta `db` `service_healthy` e `agente` `service_started`; `frontend` aspetta `backend` `service_healthy`; `extra_hosts` su `agente`; immagini con versione fissata; password non scritta nel file; `.env` in `.gitignore`; ogni variabile senza valore predefinito è in `.env.example`.
- [x] **Passo 2:** eseguire → falliscono.
- [x] **Passo 3:** scrivere i file partendo dal `compose.yaml` di L6. Variabili obbligatorie con `${POSTGRES_PASSWORD:?copiare .env.example in .env}`. Il front-end riceve anche `AGENTE_TIMEOUT`. Health check con Python, perché nelle immagini non c'è `curl`.
- [x] **Passo 4:** README: prerequisiti, configurazione, avvio, arresto (`down` conserva i dati, `down -v` li cancella), indirizzi, test, problemi comuni. La riga che indica l'agente finto va segnata come temporanea. Ingestion e catalogo: rimando "a cura di Michele ed Emanuele".
`mcp_prodotti` usa `build: ./mcp_prodotti` senza health check, finché Emanuele non aggiunge `/salute`; nessun servizio dipende da lui.
- [x] **Passo 5:** test verdi, `docker compose config -q` senza errori, immagine di `mcp_prodotti` costruita e avviata.
- [x] **Passo 6:** commit `build(compose): avvio di interfaccia, back-end, agente e database`.

---

### Attività 10: prove reali dello scheletro

**File:** crea `docs/web/prove-scheletro.md` (data, comando, esito osservato per ogni riga).

- [x] **Passo 1:** copia pulita del branch in una cartella nuova e **nome di progetto Compose diverso** (`-p prova-pulita`), solo seguendo il README. Se Docker o le porte sono occupate da altri progetti, chiedere a Carlo prima di fermarli.
- [x] **Passo 2:** eseguire ogni riga della tabella "Reali" di §11 nel browser e nei log. Fuori tempo: `AGENTE_TIMEOUT=5`.
- [x] **Passo 3:** uccidere il back-end durante `lento`, riavviarlo: compare l'errore "risposta interrotta" e la chat è utilizzabile.
- [x] **Passo 4:** `python -m pytest` completo, con `PROVE_POSTGRES=1`, e prove di conformità sull'agente finto. Da avviare dentro la rete di Compose, perché l'agente non è esposto.
- [x] **Passo 5:** scrivere gli esiti veri, compresi i fallimenti, e la riga "LM Studio e agente vero: non verificati". Commit `docs(web): prove dello scheletro`. (PR sospesa: serve il sì di Carlo.)

---

### Attività 11: integrazione dei componenti veri

Parte quando Emanuele o Michele uniscono il proprio lavoro; un branch e una PR per componente.

- [ ] **Passo 1:** leggere porta, variabili, volumi e health check dal README e dal Dockerfile del componente arrivato. Issue (con il sì di Carlo) solo se manca qualcosa che impedisce l'avvio.
- [ ] **Passo 2:** aggiungere `qdrant` e `mcp_linee_guida` al Compose, in rete interna (e l'health check di `mcp_prodotti` quando c'è); l'agente parte dopo i server MCP senza bloccare la pagina. Estendere `test_compose.py`.
- [x] **Passo 3 (Issue #18):** `build: ./agente`, variabili `LMSTUDIO_URL`, `MODELLO`, `MCP_PRODOTTI_URL`, `MCP_LINEE_GUIDA_URL` (nomi del codice di Emanuele), controllo di salute adatto al suo `/salute`, nota temporanea tolta dal README. L'agente finto resta solo per i test. Da aggiungere quando arrivano: iterazioni massime e tempo massimo.
- [ ] **Passo 4:** prove di conformità con `AGENTE_PROVA_URL` sull'agente vero. (Fatte il 1/12 sullo scheletro: 9 su 9, poi 16 su 16 dopo la PR #24, vedi `prove-agente.md`; da ripetere sull'agente con il modello.) Se il formato cambia: PR sul contratto, poi solo `agente_remoto.py` e i suoi test.
- [ ] **Passo 5:** con LM Studio: un caso per ciascuna tipologia di `consegna.md`, LM Studio spento, allergia dichiarata all'inizio di una chat lunga, riavvio dei container, avvio da macchina pulita. Esiti consegnati a Michele per il rapporto.

## Calendario proposto

| Quando | Attività |
|---|---|
| lun 30/11 | 0 (commit locale) e adattamento alle risposte di Emanuele |
| mar 1/12 | 2-5 |
| mer 2/12 | 6-10 |
| entro lun 7/12 | 11 |

Le date 1-2/12 valgono se Carlo dà il via. Pubblicazione dello scheletro proposta entro venerdì 4/12, perché l'integrazione è prevista il 7/12. Vanno concordate con il gruppo e riportate in `docs/pianificazione.md`.

## In attesa di

Da ricontrollare all'inizio di ogni sessione (`git fetch`, `gh pr list`, `gh issue list`). Aggiornato al 2026-12-05: `origin/dev` a `f703d61` (23 PR unite dopo il 1/12, quasi tutte di Emanuele), nessuna PR aperta; aperte solo le Issue #44 e #47, per Michele. Le Issue #18 e #28 (per Carlo) sono state chiuse dalla PR #39 di Emanuele, che ha scritto il Compose dei suoi servizi e di quelli di Michele. Il branch `feature/web-interfaccia` nasce da `f703d61`.

| Da chi | Cosa | Stato | Blocca |
|---|---|---|---|
| Emanuele | contratto dei messaggi, decisione 0011, scheletro dell'agente | **arrivati** (PR #14, #15, #17) | nulla |
| Emanuele | agente vero | **arrivato**: grafo LangGraph con revisore, `MAX_ITERAZIONI` 6, `AGENTE_FINTO=1` per le risposte fisse. Conformità **16 su 16** il 5/12 con `AGENTE_FINTO=1` (`prove-agente.md`) | prova con il modello vero |
| Emanuele | `mcp_prodotti` vero e catalogo | **arrivati**: 80 prodotti, controllo di salute | nulla |
| Emanuele | decisione sul modello | **arrivata**: resta `google/gemma-4-e4b` (`docs/agente/decisione-modello.md`). Sul PC di Carlo c'è solo `gemma-4-E2B`: scaricarlo richiede il suo sì | prova con il modello vero |
| Emanuele | tempi del contratto (PR #49) | **arrivati**: `TEMPO_MASSIMO` 600 s, interfaccia almeno 660 s. Recepiti il 5/12 | nulla |
| Emanuele | Compose dei servizi dei compagni (PR #39, #48) | **arrivato**: base del file; aggiunti `frontend`, `backend`, `db` al posto del segnaposto | nulla |
| Michele | `mcp_linee_guida` e Qdrant | **arrivati**: Qdrant `v1.20.3`, indicizzazione automatica (~21 minuti), volume `qdrant_dati`. L'immagine `v1.20.3` non è sul PC di Carlo: scaricarla richiede il suo sì | prova del sistema intero sul PC di Carlo |
| Carlo | via a push e PR | da dare | pubblicazione |
| Gruppo | nuove date | `docs/pianificazione.md` aggiornata da Emanuele (PR #43) | nulla |

Quando arriva qualcosa: confrontarlo con la specifica, aggiornare questa tabella, poi adattare prima il contratto e dopo il codice.

## Scelte dopo le risposte di Emanuele

Risposte in `Domande_Emanuele.md` (fuori dal repository). Accettate quasi per intero e già riportate in specifica e attività; elenco in §15. Si discostano dalle slide solo per la cronologia di soli testi (lezione 6, step 6).

I punti non precisati sono stati decisi qui, senza altre domande:

| Dubbio | Scelta |
|---|---|
| `troppe_corrispondenze` e codici di Michele | `vuoto` = la ricerca non trova niente; tutto il resto `errore`. Il back-end accetta qualunque `codice` |
| 6 iterazioni possono superare 120 s | il contratto prevede un tempo totale dell'agente di circa 90 s; resta `AGENTE_TIMEOUT`: errore chiaro, domanda conservata; il valore si cambia in `.env` |
| elenco dei codici HTTP | ora è nel contratto; conta lo stato HTTP, il messaggio viene mostrato |
| citazioni scartate | `citazioni_scartate` nel contratto; l'agente le toglie dal testo, la pagina non le mostra (dal 10/12 il back-end le scrive nel log, Issue #55). Un `[n]` senza fonte resta testo semplice |
| campi facoltativi assenti o `null` | equivalenti |
| codici a barre con i soli testi | la pagina mostra gli strumenti; se serve, l'agente ripete la ricerca |
| allergia persa quando l'agente accorcia la cronologia | il back-end manda sempre tutto; prova dedicata sull'agente vero (attività 11) |

### Scelte fatte durante il lavoro

| Attività | Scelta |
|---|---|
| 2 | avviso di Starlette su `httpx2` silenziato in `pytest.ini`: riguarda solo i test e la libreria non è nell'elenco |
| 3 | collegamento fallito per tempo scaduto = `503` (non raggiungibile), non `504` |
| 3 | messaggio d'errore dell'agente con caratteri che PostgreSQL rifiuta: testo generico, così l'errore si può salvare |
| 3 | rifiutati anche numeri come `1e999` (diventano infinito) e JSON annidato all'eccesso |
| 3 | il client ignora i proxy configurati sul PC (`trust_env=False`): agente e back-end sono nella stessa rete |
| 4 | gli orari sono quelli di PostgreSQL (`clock_timestamp()`), non del back-end: un solo orologio |
| 4 | turno scaduto = chat libera anche in `leggi` ed `elimina`; `concludi` e `fallisci` lo rifiutano anche se non è ancora partito un turno nuovo |
| 4 | dopo un turno scaduto la domanda resta senza risposta; l'errore "interrotta" si aggiunge solo al riavvio |
| 4 | 5 secondi per collegarsi e 10 per ogni operazione, poi `ErroreDatabase`: in L6 il limite si toglieva perché la transazione restava aperta durante la chiamata all'agente |
| 4 | in caso di errore si chiude la connessione senza `rollback`: PostgreSQL annulla da solo e non si aspetta due volte |
| 4 | `leggi` usa una sola interrogazione, così stato e messaggi sono dello stesso istante |
| 4 | id più grande di `BIGINT` trattato come chat inesistente e non come errore interno |
| 5 | domanda e titolo si salvano senza spazi ai bordi; i limiti 4000 e 100 si contano dopo, in caratteri (un'emoji vale 1) |
| 5 | NUL e mezze emoji in domanda e titolo: `422` con motivo, senza toccare database e agente |
| 5 | turno scaduto: `409` sia quando arriva tardi la risposta sia quando arriva tardi un errore, perché in nessuno dei due casi è stato salvato qualcosa |
| 5 | se il database cade a fine turno, `503`: non si può salvare l'errore e l'occupazione scade da sola |
| 5 | corpo illeggibile (non UTF-8, annidato all'eccesso) `400`; percorso inesistente `404`; metodo non previsto `405`: sempre nella forma `{"errore": ...}` |
| 5 | titolo automatico su una riga, primi 50 caratteri più `…` se tagliato, come in L6 |
| 5 | `/salute` non interroga il database: dice solo che il servizio è acceso |
| 5 | il client dell'agente rifiuta (`502`) JSON annidato oltre 100 livelli: salvato, renderebbe la chat illeggibile perché Pydantic non riesce a scriverla |
| 5 | nei log mai il testo delle domande, che può contenere allergie; gli errori imprevisti sì, ma non al browser |
| 6 | il proxy accetta nei parametri del percorso solo lettere, cifre e `_ . ~ -`: in L6 passavano `%` e caratteri di controllo, che al back-end arrivavano come un percorso diverso o facevano fallire la richiesta |
| 6 | parametri dopo `?` e intestazioni diverse da `Content-Type` non inoltrati: il contratto non li prevede (in L6 la query passava) |
| 6 | `502` se la risposta del back-end è illeggibile; collegamento scaduto `503`, come per l'agente |
| 6 | errori di pagina e proxy sempre `{"errore": ...}`, anche `404` e `405` dei file statici e gli errori imprevisti (`500` senza dettagli) |
| 6 | intestazioni di sicurezza e `Cache-Control: no-cache` su pagina e proxy: dopo un aggiornamento il browser ricontrolla i file |
| 6 | `AGENTE_TIMEOUT` letto anche dal front-end: l'attesa del proxy segue quella del back-end (in L6 era fissa a 630 s) |
| 6 | `index.html` è un segnaposto fino all'attività 8; le prove su `api.js` arrivano con l'attività 7 |
| 6 | operazioni del contratto: 7, compresa `GET /salute`, quindi raggiungibile come `/api/salute` |
| 7 | un a capo nella risposta resta un a capo (`breaks`), perché i modelli scrivono spesso una riga per voce |
| 7 | elementi ammessi elencati uno per uno; attributi solo `href`, `align`, `start`; un collegamento che non è `http`/`https` completo resta come testo; immagini e caselle `- [x]` tolte |
| 7 | l'HTML scritto dal modello è ripulito, non mostrato come codice (così dicono specifica e test; il rischio 5 diceva "mostrata come testo"): `<br>` nelle tabelle funziona, `<script>` sparisce. Una risposta fatta solo di HTML vietato risulta vuota |
| 7 | `[1]: ...` a inizio riga non è una definizione di collegamento: la citazione resta leggibile |
| 7 | se la conversione fallisce o DOMPurify non funziona, si mostra il testo semplice |
| 7 | argomenti e risultati degli strumenti mostrati per intero (in L6 solo gli argomenti, su una riga) |
| 7 | `api.js` segnala come errore anche una risposta riuscita ma illeggibile (in L6 dava `null`) e un collegamento caduto a metà |
| 7 | impronte SHA-256 delle librerie in `vendor/LEGGIMI.md`, controllate da un test; `jsdom` solo per le prove, installato con `npm ci` in `web/tests/js` |
| 8 | aspetto: fonti e strumenti come la tabella nutrizionale di una confezione (filetti spessi, righe fitte); colori melanzana, limone e pomodoro; caratteri di sistema; solo tema chiaro. I contrasti AA sono calcolati da un test |
| 8 | "Rinomina" ed "Elimina" scritti per esteso al posto di ✎ e 🗑 dello schema; conferma con `confirm` del browser, come in L6; `icona.svg` in più, per la scheda del browser |
| 8 | un solo invio per volta in tutta la pagina (specifica; in L6 l'attesa era per chat). Durante l'attesa la casella resta scrivibile; se l'invio fallisce, la domanda torna davanti a quello scritto nel frattempo |
| 8 | con `409` il testo torna sempre nella casella. Con gli altri errori si rilegge la chat: se contiene la domanda (contando solo i messaggi nuovi e senza spazi ai bordi) l'errore è già nella conversazione e non c'è un secondo avviso |
| 8 | se la risposta arriva ma la rilettura fallisce, si mostra lo scambio ricevuto |
| 8 | chat eliminata da un'altra scheda durante l'invio: il testo passa alla prossima conversazione nuova |
| 8 | niente `maxlength`: oltre 4000 caratteri l'invio si spegne e la pagina dice quanti sono |
| 8 | si aggiungono solo i messaggi nuovi (in L6 si ridisegna tutta la chat): i riquadri aperti restano aperti e i lettori di schermo non rileggono tutto. Aprire una chat non viene annunciato |
| 8 | risposta senza testo mostrabile: frase di ripiego. Tabelle e codice larghi scorrono nel loro riquadro, raggiungibile da tastiera |
| 8 | `innerHTML` scritto in un solo punto (`vista.js`), con la risposta già ripulita; in L6 era vietato del tutto perché non c'era il Markdown |
| 8 | rispetto a L6 in più: errori nella conversazione, ricontrollo ogni 3 secondi, rinomina, elenco sopra la chat sugli schermi stretti |
| 9 | variabili elencate servizio per servizio e non con `env_file` (L6): la password arriva solo a `db` e `backend`, non al front-end |
| 9 | credenziali obbligatorie con `:?` (in L6 senza `.env` il database partiva vuoto e falliva dopo); `db` senza porte sul PC, back-end pubblicato su `127.0.0.1:8001` per `/docs` (in L6 il contrario) |
| 9 | il back-end aspetta l'agente solo avviato (in L6 pronto): la pagina si apre anche se l'agente non risponde. Controllo di salute anche su `frontend` (`GET /`), che in L6 non c'era |
| 9 | controllo di salute anche sull'agente (`/salute` risponde `200` per contratto anche senza modello): serve solo a vedere lo stato in `docker compose ps` |
| 9 | `name: assistente-spesa` fisso, così il volume delle chat non cambia nome con la cartella |
| 9 | nessun `restart`, come in L6: un servizio caduto resta fermo e si vede. Se nei giorni prima della consegna dà fastidio, si aggiunge |
| 9 | `.env.example` ha un segnaposto per la password e funziona anche senza cambiarlo: il database non è raggiungibile dal PC né dalla rete |
| 9 | osservato: un messaggio inviato prima che "Nuova conversazione" abbia risposto va nella chat ancora visibile (60 ms nella prova automatica); non si perde. Lasciato così |
| 10 | clone dal repository locale, perché il branch non è pubblicato; immagini di base già sul PC |
| 10 | conformità lanciata da un container `python:3.13-slim` nella rete di Compose: le immagini del progetto non contengono pytest |
| 10 | osservato: se il back-end muore mentre la pagina aspetta, l'errore "interrotta" compare al primo invio o ricaricando, non da solo; conforme alla sezione 8, lasciato così |
| 11, Issue #18 | controllo di salute dell'agente con attesa 6 s (Docker 8 s) ogni 15 s, invece di 3 s ogni 5 s: il suo `/salute` interroga LM Studio e i server MCP e finché manca `mcp_linee_guida` impiega sempre 2 s; con un LM Studio lento i tempi di collegamento e lettura (2 s l'uno) si sommano |
| 11, Issue #18 | il Compose non imposta `AGENTE_HOST` e `AGENTE_PORT`: li fissa il Dockerfile dell'agente, e un test lo controlla |
| 11, Issue #18 | un test legge `agente/src/agente/config.py`: se Emanuele aggiunge, rinomina o cambia una variabile, il test fallisce e si aggiorna il Compose |
| 11, Issue #18 | tolto `web/agente_finto/Dockerfile`: l'agente finto si avvia con `python -m agente_finto`, per i test e per il caso `lento`, che lo scheletro di Emanuele non ha |
| 11, Issue #18 | l'agente non aspetta `mcp_prodotti`: senza server MCP risponde comunque. L'ordine si rivede con `qdrant` e `mcp_linee_guida` (passo 2) |
| Revisione finale | le definizioni di collegamento del Markdown sono spente (`marked`, regola `def`): `[1]: ...` resta leggibile anche in elenchi, citazioni e codice. Sostituisce la barra dell'attività 7, che proteggeva solo l'inizio riga. Un collegamento scritto `[testo][nome]` resta testo |
| Revisione finale | i controlli di salute non usano il proxy che Docker può passare ai container, altrimenti il back-end non diventerebbe mai `healthy` e il front-end non partirebbe |
| Minori della revisione | se una chat è stata eliminata da un'altra scheda, il testo in scrittura (o messo da parte) passa alla prossima conversazione nuova, come già faceva la domanda inviata; più testi si uniscono con una riga vuota. Chi elimina la chat da qui butta anche il testo |
| Minori della revisione | "Riprova" resta se l'elenco era da rileggere e la creazione di una conversazione fallisce; comandi dei test anche per Linux e macOS (non provati); lasciati M4 (errori vecchi annunciati aprendo una chat) e M5 (`[1](url)` scritto dal modello diventa un collegamento) |
| Pubblicazione, 5/12 | porte 8080 (pagina) e 8081 (API), perché 8000-8002 sono ora pubblicate da agente e server MCP; 8080 l'ha proposta Emanuele nel segnaposto |
| Pubblicazione, 5/12 | `AGENTE_TIMEOUT` 660 s come chiede il contratto; proxy e scadenza del turno seguono da soli (+30, +60). La pagina non ha un suo limite di attesa: usa quello del proxy |
| Pubblicazione, 5/12 | il back-end aspetta l'agente `healthy` (consiglio di Emanuele): il suo `/salute` non dipende da LM Studio e l'agente non aspetta i server MCP, quindi l'attesa è di pochi secondi. Sostituisce la scelta "agente solo avviato" |
| Pubblicazione, 5/12 | `restart: unless-stopped` anche per `frontend`, `backend`, `db`, come i servizi dei compagni (in L6 nessun `restart`) |
| Pubblicazione, 5/12 | nome del progetto `assistente_spesa` (di Emanuele, per l'indice di Qdrant) e volume `postgres_dati`, nello stile di `qdrant_dati`: le chat del vecchio volume `assistente-spesa_dati-postgres` non passano al nuovo (erano solo di prova) |
| Pubblicazione, 5/12 | variabili dell'agente scritte come le ha scritte Emanuele (passate solo se presenti in `.env`); il test le confronta con nomi e predefiniti di `agente/src/agente/config.py`, ora 10 |
| Pubblicazione, 5/12 | controllo di salute dell'agente nel Compose con `ProxyHandler({})` e `127.0.0.1`, come gli altri: con `urlopen` su `localhost` un proxy passato da Docker lo farebbe fallire sempre e, ora che il back-end lo aspetta, non partirebbe l'interfaccia. Test visto fallire sulla versione di `dev`. Il file è di Carlo (tabella di `CLAUDE.md`), la cartella `agente/` non è toccata |
| Issue #55, 10/12 | prova di conformità: citazioni con la regola dell'agente (`agente/src/agente/fonti.py`), cioè `[3]` e `[1, 3]` con numeri di 1-3 cifre; `[8076809513388]` resta testo. Prove viste fallire prima della correzione |
| Issue #55, 10/12 | `citazioni_scartate` solo in una riga del log del back-end, quando non è vuoto: niente colonna nuova né modifica dei volumi a pochi giorni dalla consegna, nessun cambio di formato o di contratto. Un valore strano si ignora: è un campo informativo e non deve far perdere una risposta buona |
| Issue #55, 10/12 | attesa "Elaborazione in corso: può richiedere alcuni minuti."; sotto ogni errore "La domanda non resta nella conversazione: l'assistente non la ricorderà. Ripetila." ("non resta" invece di "non è arrivata", proposto nella Issue, perché con il tempo scaduto la domanda all'agente arriva) |

## Copertura della specifica

| Specifica | Attività |
|---|---|
| §6 contratto | 1, 2, 3 |
| §7 back-end | 3, 4, 5 |
| §8 front-end | 6, 7, 8 |
| §9 agente finto | 2 |
| §10 Compose | 9, 11 |
| §11 prove | in ogni attività, 10, 11 |
| §12 ordine e PR | 0, 1, 5, 8, 9, 11 |
