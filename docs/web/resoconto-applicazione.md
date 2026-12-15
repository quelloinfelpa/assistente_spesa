# Resoconto della parte "Applicazione"

- **Responsabile:** Carlo Giacomini
- **Aggiornato al:** 13 dicembre 2026, `dev` a `35b5c87`
- **Cosa copre:** interfaccia web, back-end, database delle conversazioni, collegamento con l'agente e Docker Compose (cartella `web/` e `docker-compose.yml`)

Questo documento racconta come è stata costruita l'applicazione, com'è fatta e cosa manca. Non ripete la specifica: per i dettagli rimanda ai file.

| File | Cosa contiene |
|---|---|
| [`2026-11-30-applicazione-design.md`](2026-11-30-applicazione-design.md) | la specifica: API, dati, pagina, Compose, prove; §15 le modifiche dopo l'approvazione, §16 i limiti noti |
| [`2026-11-30-applicazione-piano.md`](2026-11-30-applicazione-piano.md) | il piano, attività per attività, con tutte le scelte fatte durante il lavoro |
| [`prove-scheletro.md`](prove-scheletro.md) | prove reali del 1/12 con l'agente finto |
| [`prove-agente.md`](prove-agente.md) | prove del 1/12 e del 5/12 con l'agente di Emanuele, anche con il modello vero |
| [`../contratti/messaggi.md`](../contratti/messaggi.md) | il contratto tra back-end e agente (di Emanuele) |
| [`../agente/prove-sistema-completo.md`](../agente/prove-sistema-completo.md) | prove di Emanuele dell'11 e 12/12 attraverso l'interfaccia, con il modello vero |
| [`README.md`](../../README.md), sezione "Interfaccia web" | come installare e lanciare i test di `web/` |

Nel testo, **provato** vuol dire visto davvero e scritto in uno dei resoconti di prova; il resto è ricavato dal codice o dai documenti.

## 1. In breve

L'utente apre la pagina su <http://localhost:8080> e scrive una domanda. La pagina la manda al back-end, che la salva in PostgreSQL e la passa all'agente di Emanuele insieme alla cronologia della chat. Quando l'agente risponde, il back-end salva risposta, fonti e strumenti usati, e la pagina li mostra. Se qualcosa va storto, l'errore resta scritto nella conversazione e la pagina continua a funzionare. Tutto parte con `docker compose up`.

## 2. I passi, in ordine

| Quando | Passo | Dove è descritto |
|---|---|---|
| 30/11 | **Specifica e piano.** Scelti due container, front-end e back-end, come nelle slide della lezione 6 (approccio B). Come base si copia e si adatta il progetto della lezione 6 ("L6"). Lavoro solo in locale, con commit ma senza push | specifica §1-4, piano "Vincoli globali" |
| 30/11-1/12 | **Contratto dei messaggi.** Scritto da Emanuele, approvato da Carlo e unito (PR #14), con la decisione 0011 (PR #15). Il codice è partito solo dopo | specifica §3 e §6, piano attività 1 |
| 30/11-1/12 | **Agente finto e prova di conformità.** Un piccolo servizio che risponde come l'agente vero, con testi segnaposto che iniziano con `[AGENTE FINTO]`, ed errori e ritardi a comando. La prova di conformità controlla il contratto su qualunque indirizzo: prima sull'agente finto, poi su quello vero | specifica §9 e §11, piano attività 2 |
| 30/11-1/12 | **Back-end.** Client dell'agente con controllo del contratto (attività 3), archivio PostgreSQL (attività 4), API delle conversazioni (attività 5) | piano attività 3-5 |
| 30/11-1/12 | **Pagina.** Server del front-end con il proxy `/api` (attività 6), logica JavaScript e Markdown sicuro (attività 7), pagina di chat (attività 8) | piano attività 6-8 |
| 30/11-1/12 | **Compose.** `docker-compose.yml`, `.env.example`, README | piano attività 9 |
| 1/12 | **Prove reali dello scheletro** con l'agente finto, da una copia pulita (commit locale `4feed75`) | `prove-scheletro.md` |
| 1/12 | **Agente di Emanuele nel Compose (Issue #18).** Collegato il suo scheletro (PR #17), che rispondeva con testi fissi. Conformità 9 su 9, poi 16 su 16 dopo la PR #24 | `prove-agente.md`, piano attività 11 passo 3 |
| 5/12 | **Unione con il lavoro dei compagni.** Invece di pubblicare la catena di branch locali, un solo branch `feature/web-interfaccia` da `dev` a `f703d61`. Il Compose di Emanuele (PR #39 e #48) diventa la base, e le Issue #18 e #28 erano già state chiuse dalla sua PR #39. Cambiano porte, tempi e ordine di avvio (vedi §3.1 e §3.5) | specifica §15, piano "Pubblicazione, 5/12" |
| 5/12 | **Prove con l'agente vero.** Al mattino con le risposte fisse (`AGENTE_FINTO=1`); al pomeriggio il sistema intero con `google/gemma-4-e4b` su CPU: 7 domande, di cui 2 fatte dalla pagina | `prove-agente.md` |
| 8/12 | **PR #54 unita in `dev`.** | pianificazione |
| 10-12/12 | **Correzioni della Issue #55** (PR #61, unita il 12/12): citazioni `[1, 3]` nella prova di conformità, `citazioni_scartate` scritte nel log del back-end, nuovo testo dell'attesa, nota sotto gli errori | specifica §15, piano "Issue #55, 10/12" |
| 11-12/12 | **Prove di Emanuele attraverso l'interfaccia**, con il modello vero, da un clone pulito di GitHub | `../agente/prove-sistema-completo.md` |

Ogni attività del piano è stata fatta così: prima i test, visti fallire, poi il codice, poi i test verdi e il commit.

## 3. Com'è fatta

### 3.1 Servizi e porte

```
browser ──> frontend ──> backend ──> agente ──> LM Studio (sul PC)
            pagina e     API e        8000       e server MCP
            proxy /api   chat
            8080         8081
                           │
                           └──> db (PostgreSQL 17.12, volume postgres_dati)
```

| Servizio | Cosa fa | Porta sul PC | Aspetta |
|---|---|---|---|
| `frontend` | serve la pagina e inoltra `/api/...` al back-end | `127.0.0.1:8080` | `backend` pronto |
| `backend` | API delle conversazioni; salva in PostgreSQL e chiama l'agente | `127.0.0.1:8081`, solo per leggere `/docs` | `db` pronto e `agente` pronto |
| `db` | PostgreSQL `17.12-alpine`, chat nel volume `assistente_spesa_postgres_dati` | nessuna | — |
| `agente`, `mcp_prodotti`, `mcp_linee_guida`, `qdrant` | dei compagni | 8000, 8001, 8002 su `127.0.0.1`; `qdrant` nessuna | — |

Tutti hanno `restart: unless-stopped`. La password del database arriva solo a `db` e `backend`: ogni servizio riceve le sue variabili una per una. Senza `.env` il Compose si ferma e dice di copiare `.env.example`.

### 3.2 Cartelle e file di `web/`

```
web/
├─ backend/        API delle conversazioni (FastAPI)
│  ├─ app.py             le rotte: crea, elenca, leggi, rinomina, elimina, invia, salute
│  ├─ archivio.py        PostgreSQL: chat, messaggi, turni
│  ├─ agente_remoto.py   chiamata all'agente e controllo del contratto (l'unico file che lo conosce)
│  ├─ configurazione.py  variabili d'ambiente e log
│  └─ __main__.py, Dockerfile, requirements.txt
├─ frontend/       pagina e proxy (FastAPI)
│  ├─ app.py             file statici e proxy /api, solo per le operazioni del contratto OpenAPI
│  ├─ contratto.py, contratto/openapi-backend.json   il contratto del back-end, salvato qui
│  ├─ configurazione.py, __main__.py, Dockerfile, requirements.txt
│  └─ statico/
│     ├─ index.html, stile.css, icona.svg
│     ├─ app.js          stato della pagina ed eventi
│     ├─ vista.js        costruisce bolle, fonti, strumenti, voci dell'elenco
│     ├─ api.js          chiamate al back-end
│     ├─ logica.js       funzioni pure: date, testi d'errore, fonti, strumenti
│     ├─ markdown.js     Markdown → HTML ripulito
│     └─ vendor/         marked 18.2.0 e DOMPurify 3.4.18, con licenze e impronte
├─ agente_finto/   agente finto, solo per i test (python -m agente_finto)
├─ tests/          test Python e, in tests/js, test JavaScript con jsdom
└─ compose.prove.yml, pytest.ini, requirements-dev.txt, .dockerignore, .gitignore
```

Il back-end non importa codice dell'agente e il front-end non importa codice del back-end: lo controlla `tests/test_indipendenza.py`.

### 3.3 Il viaggio di una domanda

1. **Pagina** (`app.js`, `api.js`). Invio manda, Maiusc+Invio va a capo. La pagina chiama `POST /api/chat/{id}/messaggi`, mostra "Elaborazione in corso: può richiedere alcuni minuti." e blocca l'invio in tutta la pagina. Le altre chat si possono aprire e leggere. Ogni secondo chiede `GET /api/chat/{id}/avanzamento` e, quando c'è, mostra l'ultimo passo dell'agente al posto della frase (vedi sotto).
2. **Front-end** (`frontend/app.py`). Il proxy lascia passare solo le operazioni scritte nel contratto OpenAPI del back-end e inoltra la richiesta a `http://backend:8081`.
3. **Back-end, inizio del turno** (`backend/app.py`, `archivio.py`). Controlla il testo (da 1 a 4000 caratteri). In una transazione breve: se la chat è già occupata risponde `409`; altrimenti la segna occupata con un identificativo del turno, salva la domanda e, al primo messaggio, il titolo (i primi 50 caratteri).
4. **Chiamata all'agente** (`agente_remoto.py`). `POST http://agente:8000/messaggio/flusso` con il messaggio e la cronologia: solo le coppie domanda/risposta riuscite di quella chat. L'agente risponde una riga alla volta (NDJSON): i passi, poi la risposta o l'errore. Durante l'attesa nessuna transazione resta aperta.
5. **Controllo della risposta.** `agente_remoto.py` controlla ogni campo del contratto e rifiuta testi che PostgreSQL non può salvare (NUL, mezze emoji, `NaN`). Se `citazioni_scartate` non è vuoto, scrive una riga nel log.
6. **Fine del turno.** Se tutto va bene salva risposta, fonti, strumenti e `limite_raggiunto`; se va male salva un messaggio di ruolo `errore`. In entrambi i casi libera la chat. Una risposta che arriva dopo la scadenza del turno viene scartata.
7. **Ritorno alla pagina.** La pagina mostra la risposta in Markdown (ripulito con DOMPurify), le fonti sotto la risposta e il riquadro "Strumenti utilizzati". Se c'è un errore, lo mostra nella conversazione con la nota "La domanda non resta nella conversazione: l'assistente non la ricorderà. Ripetila."

**Passi dell'agente (15/12, Issue #68, decisione 0015).** Mentre l'agente lavora, `agente_remoto.py` legge le righe `passo` del flusso e il back-end tiene in memoria l'ultimo passo di ogni chat (`backend/passi.py`), cancellato a fine turno con qualunque esito. La rotta `GET /chat/{id}/avanzamento` lo restituisce (`{"passo": "Cerco nelle linee guida"}` oppure `null`) senza leggere il database e senza scrivere nel log, perché un passo può ripetere ciò che l'utente ha chiesto. La pagina la chiede ogni secondo durante la propria attesa e mostra il passo come testo semplice, uno alla volta: il nuovo sostituisce il precedente. Per una chat che aspetta una risposta da un'altra scheda, il passo si legge con il ricontrollo ogni 3 secondi. I testi sono solo quelli dell'agente (tabella "Fasi" di `messaggi.md`), i passi non si salvano e `POST /chat/{id}/messaggi` non cambia. Gli esiti verso la pagina restano quelli di prima; un flusso che finisce senza risposta dà `502` "comunicazione interrotta". Progetto e piano: [`2026-12-15-avanzamento-design.md`](2026-12-15-avanzamento-design.md), [`2026-12-15-avanzamento-piano.md`](2026-12-15-avanzamento-piano.md).

Come si traducono gli errori dell'agente (agente non raggiungibile `503`, tempo scaduto `504`, risposta non valida `502`): specifica §7.1. Cosa fa la pagina in ogni caso: specifica §8 e piano, attività 8.

### 3.4 Dati salvati

Due tabelle, create dal back-end all'avvio se mancano (`archivio.py`):

| Tabella | Colonne |
|---|---|
| `chat` | `id`, `titolo`, `creata`, `in_corso_da` e `turno_id` (vuoti se la chat è libera) |
| `messaggi` | `id`, `chat_id`, `ruolo` (`utente`, `assistente`, `errore`), `testo`, `fonti` e `strumenti` (JSONB), `limite_raggiunto`, `data` |

**Non si salvano:**
- la cronologia, perché si ricava dai messaggi ogni volta;
- `citazioni_scartate`, che finisce solo nel log;
- i testi delle domande nei log, perché possono contenere allergie.

Eliminando una chat si eliminano i suoi messaggi. `docker compose down` conserva il volume; `down -v` lo cancella.

### 3.5 Tempi

| Valore | Quanto | Dove | Perché |
|---|---|---|---|
| `TEMPO_MASSIMO` dell'agente | 600 s | `.env.example` (variabile di Emanuele) | dopo, l'agente risponde `504 tempo_scaduto` |
| `AGENTE_TIMEOUT` | 660 s, da 1 a 3600 | `.env.example`, `backend/configurazione.py` | il contratto ("Tempi") chiede almeno `TEMPO_MASSIMO` + 60: così di solito arriva l'errore chiaro dell'agente |
| attesa del proxy | `AGENTE_TIMEOUT` + 30 = 690 s | `frontend/app.py` | il front-end deve scadere dopo il back-end |
| scadenza del turno | `AGENTE_TIMEOUT` + 60 = 720 s | `backend/__main__.py` | se il salvataggio finale fallisce, la chat si libera da sola |
| collegamento all'agente | 5 s | `agente_remoto.py` | — |
| tra due righe del flusso, e turno intero | `AGENTE_TIMEOUT` ciascuno | `agente_remoto.py` | tra due righe possono passare minuti: il limite sul turno intero fa arrivare il `504` del back-end prima che il proxy smetta di aspettare |
| avanzamento nella pagina | ogni 1 s | `app.js` | solo mentre la pagina aspetta la propria risposta |
| database | 5 s per collegarsi, 10 s per operazione | `archivio.py` | poi errore `503` invece di un'attesa senza fine |
| ricontrollo della pagina | ogni 3 s | `app.js` | se si ricarica la pagina durante un'attesa |
| Firefox | di norma 300 s | impostazione del browser | vedi §6 |

Tempi misurati con `google/gemma-4-e4b` su CPU: da 94 a 591 s per domanda il 5/12 (`prove-agente.md`); da 97 a 452 s nei casi riusciti dell'11-12/12, e due volte `504` a 600 s sul caso combinato (`../agente/prove-sistema-completo.md`).

## 4. Le scelte principali

Le scelte sono tutte nel piano ("Scelte dopo le risposte di Emanuele" e "Scelte fatte durante il lavoro"). Qui ci sono quelle che contano di più.

**Uguali alle slide della lezione 6:** un container per componente; front-end che parla solo con il back-end; PostgreSQL con immagine ufficiale e volume; credenziali in `.env`; contratto OpenAPI salvato nel front-end; LM Studio sul PC, raggiunto con `host.docker.internal`; test con agente e database simulati.

**Dove ci si allontana dalle slide o dal progetto L6:**

| Scelta | Slide o L6 | Perché |
|---|---|---|
| L'agente non ha stato: riceve solo i testi della chat e non restituisce memoria | lezione 6, step 6: cronologia ed eventuale riassunto tornano aggiornati | database più semplice e formato interno dell'agente lasciato a Emanuele. Prezzo: i risultati degli strumenti non restano, e se servono l'agente ripete la ricerca |
| La domanda si salva anche quando la risposta fallisce, e l'errore resta nella chat | L6 non salvava la domanda | la traccia chiede l'errore **nella conversazione** |
| Un turno fallito non entra nella cronologia mandata all'agente | — | si mandano solo coppie domanda/risposta complete. Per questo la pagina dice "Ripetila" |
| Markdown con `marked` e `DOMPurify`, copiati nel progetto | in L6 `innerHTML` era vietato | il modello scrive tabelle ed elenchi. La risposta non è fidata: si ripulisce, e `innerHTML` si usa in un solo punto (`vista.js`) |
| Un solo invio alla volta in tutta la pagina | L6: un'attesa per chat | lo chiede la specifica (§8, punto 4) |
| Il turno occupa la chat con `in_corso_da` e `turno_id`, senza tenere aperta la transazione | L6 teneva la transazione aperta durante la chiamata all'agente, e per questo toglieva il limite di tempo del database | qui ogni operazione sul database ha un limite (10 s), anche se l'agente risponde dopo 11 minuti |
| Si aggiungono solo i messaggi nuovi | L6 ridisegnava tutta la chat | i riquadri aperti restano aperti e i lettori di schermo non rileggono tutto |
| Variabili servizio per servizio | L6 usava `env_file` | la password arriva solo a `db` e `backend` |
| Credenziali obbligatorie (`:?`) | in L6, senza `.env` il database partiva vuoto e falliva dopo | l'errore arriva subito, con il messaggio giusto |
| `db` senza porte; back-end su `127.0.0.1:8081` | L6 il contrario | il database lo usa solo il back-end; `/docs` resta consultabile |
| Porte 8080 e 8081 | — | 8000, 8001 e 8002 sono di agente e server MCP |
| Agente raggiungibile dal PC su `127.0.0.1:8000` | le slide (step 7-9) vogliono l'agente non esposto | scelta del Compose di Emanuele (PR #39), "per le prove" (README, "Avvio"). Il 1/12, con l'agente finto, la porta era chiusa; ora è aperta, ma solo su questo PC |
| Driver PostgreSQL `pg8000` | — | scritto solo in Python: Smart App Control di Windows blocca le DLL di psycopg (`archivio.py`) |
| `restart: unless-stopped` | in L6 nessun `restart` | come i servizi dei compagni |
| Attesa del proxy calcolata da `AGENTE_TIMEOUT` | in L6 era fissa (630 s) | se cambia il tempo dell'agente, la pagina lo segue da sola |
| Il proxy rifiuta caratteri strani nel percorso e non inoltra i parametri dopo `?` | in L6 passavano | il contratto non li prevede |
| File `docker-compose.yml` | le slide scrivono `compose.yaml` | lo chiedono la traccia e la decisione 0002 |
| Python 3.13 con `requirements.txt` | — | la decisione 0010 (Python 3.14 e uv) riguarda solo agente e `mcp_prodotti` |
| Niente streaming | le slide lo consigliano "se manca" | facoltativo nella traccia; servirebbe una nuova versione del contratto |
| `citazioni_scartate` solo nel log | — | salvarle avrebbe richiesto una colonna nuova e la modifica dei volumi a pochi giorni dalla consegna, per un campo "normalmente vuoto" (Issue #55) |

## 5. Cosa è stato provato e cosa no

### Provato

- **Test automatici**, il 13/12 su `35b5c87`: Python 580 passati e 80 saltati (quelli che chiedono PostgreSQL); JavaScript 163 su 163. Con PostgreSQL vero, 642 passati il 5/12 (PR #54): dopo la PR #61 non sono stati ripetuti, ma l'archivio non è cambiato.
- **Scheletro con l'agente finto (1/12)**, da una copia pulita locale: avvio, fonti e strumenti, chat separate, chat conservate dopo `down` e `up`, agente fermato, errori, tempo scaduto con `AGENTE_TIMEOUT=5`, ricarica durante l'attesa, back-end ucciso durante una risposta, agente non raggiungibile dal PC (vero allora; oggi la porta 8000 è pubblicata, vedi §4). Dettagli in `prove-scheletro.md`.
- **Agente di Emanuele con risposte fisse (1/12 e 5/12)**: conformità 16 su 16, ordine di avvio, porte, password solo dove serve, errori 502, 503 e 504 attraverso il front-end, riavvio automatico del back-end. Dettagli in `prove-agente.md`.
- **Sistema intero con il modello vero (5/12)**: 7 domande, tutte con risposta (`200`), da 94 a 591 s. La pagina in Chromium è rimasta in attesa per circa 571 s senza interrompersi. Una domanda di seguito ha usato la cronologia.
- **Correzioni della Issue #55 nel browser (12/12)**, nel browser integrato (Chromium), sul branch della PR #61, con il PostgreSQL usa e getta di `compose.prove.yml` e back-end e pagina avviati a mano (`AGENTE_TIMEOUT=40`). Con l'agente di Emanuele in modalità `AGENTE_FINTO=1`: `#citazione-scartata` dà una risposta normale e nel log del back-end compare `citazioni scartate dall'agente: [4]`; con `#tempo-scaduto` sotto l'errore compare la nota "La domanda non resta nella conversazione…", che resta anche dopo aver ricaricato la pagina. Con l'agente finto di `web/` e `lento`: "Elaborazione in corso: può richiedere alcuni minuti." e il pulsante Invia spento. Nella console del browser nessun errore, a parte il 504 voluto. Questa prova non è ancora scritta in un file di prove.
- **Prove di Emanuele dall'interfaccia (11-12/12)**, passando dall'API del front-end come la pagina: domanda, risposta, fonti e strumenti salvati e riletti dal database; il `504 tempo_scaduto` vero dell'agente salvato come errore e chat liberata; l'allergia detta al primo turno usata al secondo (caso 12).

### Non provato

- **I testi nuovi della Issue #55 con il modello vero**: nel browser sono stati visti solo con risposte fisse e con l'agente finto.
- **La prova di conformità contro l'agente con il modello vero**: è stata fatta solo con le risposte fisse.
- **Firefox**: le prove nel browser sono solo in Chromium (browser integrato).
- **Chat lunghe**: oltre 8 messaggi (`SOGLIA_RIASSUNTO`) l'agente riassume. Un'allergia detta all'inizio di una chat lunga non è stata provata con il modello vero; il caso 12 ha solo 2 turni.
- **Sul sistema completo** (Issue #59): riavvio con le chat vere ancora presenti, LM Studio spento davvero, controllo nel browser.
- **Altri ambienti**: un PC davvero pulito, Linux e macOS, telefono vero, lettori di schermo.

## 6. Limiti noti e punti aperti

L'elenco completo è nella specifica, §16 (aggiornata al 6/12). Qui ci sono i più importanti, con quello che è cambiato dopo.

**Limiti**

- **Risposte lente su CPU.** Da 1,5 a quasi 10 minuti. La pagina mostra l'attesa per tutto il tempo.
- **Caso combinato oltre il tempo.** L'11 e il 12/12 la domanda combinata è scaduta due volte a 600 s, con `504 tempo_scaduto`. L'interfaccia l'ha gestito bene: errore nella chat, chat libera. È un limite dei tempi dell'agente su CPU, non dell'interfaccia. La §16 della specifica dice ancora che il 504 vero non era mai stato visto: va aggiornata.
- **Firefox** di norma chiude dopo 300 s una richiesta senza risposta. La pagina può mostrare un errore di collegamento anche se il back-end salva la risposta; ricaricando, la risposta compare. Non provato.
- **Allergia in una chat lunga.** Il back-end manda tutta la cronologia, ma l'agente la accorcia: in una chat molto lunga l'allergia detta all'inizio potrebbe perdersi. Conviene ripeterla o aprire una chat nuova.
- **Back-end riavviato durante un'attesa.** L'errore "interrotta da un riavvio" compare solo al primo invio o ricaricando; reinviando il testo rimasto, la domanda compare due volte.
- **Sicurezza.** Niente autenticazione (come chiede la traccia). Le porte sono solo su `127.0.0.1`. Non ci sono difese contro CSRF e DNS rebinding: è accettato per un prototipo locale.
- **Piccoli difetti lasciati così:** errori vecchi annunciati di nuovo dai lettori di schermo quando si apre una chat; `[1](indirizzo)` scritto dal modello diventa un collegamento senza parentesi quadre.

**Già risolto:** un messaggio scritto subito dopo il clic su "+ Nuova conversazione" finiva nella chat precedente (visto il 5/12). Dal 6/12, mentre la chat nuova si crea, la casella è in sola lettura e l'invio è spento.

**Punti aperti**

1. **Issue #59** (aperta, per Carlo): prova del sistema completo da zero. Emanuele ne ha già fatta gran parte l'11-12/12. Restano il riavvio con le chat vere, LM Studio spento e il controllo nel browser con il modello vero.
2. **Specifica §16**: aggiornare il punto sul `504` con le prove dell'11-12/12.
3. **Piano, attività 11**: i passi 2, 4 e 5 sono ancora da spuntare. Il passo 2 l'ha fatto Emanuele (PR #39); i passi 4 e 5 restano aperti per quanto scritto qui sopra.
4. **Contratto**: nella PR #61 Emanuele ha proposto di scrivere in `messaggi.md` la regola delle citazioni (`[1, 3]`, numeri di 1-3 cifre) e che `risposta` non è mai vuota. Non cambia codice; manca la risposta di Carlo.
5. **Spazio mancante** in `web/frontend/statico/vista.js:11` (`const RIPIEGO ="…"`), segnalato da Emanuele: solo forma.
