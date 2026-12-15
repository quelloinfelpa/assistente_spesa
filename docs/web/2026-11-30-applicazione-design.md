# Specifica dell'applicazione web

- **Data:** 2026-11-30
- **Responsabile:** Carlo Giacomini
- **Stato:** approvata da Carlo il 2026-11-30; poi allineata alle decisioni 0009 e 0010 e alle risposte di Emanuele (vedi sezione 15)
- **Componenti:** `web/`, `docker-compose.yml`, `.env.example`, sezione avvio del README, `docs/contratti/messaggi.md`

Legenda: **[T]** richiesto dalla traccia (`consegna.md`), **[S]** indicato dalle slide del corso, **[G]** deciso dal gruppo, **[P]** proposta di questa specifica, da correggere se non va bene.

## 1. Scopo

Realizzare la parte "Applicazione" del progetto: pagina di chat, salvataggio delle conversazioni, collegamento con l'agente e avvio con un solo comando [T]. Emanuele ha chiesto di partire con componenti fittizi, da sostituire in seguito [G]. All'inizio l'agente vero non esisteva: si è usato un agente finto con lo stesso formato dei messaggi. Dal 2026-12-01 il Compose avvia lo scheletro di Emanuele (PR #17), che risponde ancora con testi fissi, e l'agente finto serve solo ai test. Era un'impalcatura per poter iniziare: il prodotto (pagina, API, database, Compose) è quello definitivo e si collega ai lavori di Emanuele e Michele senza essere riscritto.

Il risultato va anche spiegato alla presentazione: a parità di funzione si sceglie la soluzione più semplice e più vicina alle slide.

## 2. Obiettivi, esclusioni e cose da evitare

**Obiettivi**

1. Requisiti 1-5 e 7 della sezione 5.1 e tutta la 5.2 della traccia [T].
2. Facoltativi inclusi: pannello degli strumenti usati, eliminazione [T, S] e ridenominazione [T] delle conversazioni.
3. `docker compose up` avvia tutto; dopo `down` e `up` le conversazioni ci sono ancora [T, S].
4. Sostituire l'agente finto con quello vero cambiando il Compose e, se il formato cambia, un solo file del codice [P].

**Esclusi:** accesso e utenti, pubblicazione su Internet [T]; grafo, prompt, strumenti MCP e ricerca (Emanuele e Michele) [G]. Lo **streaming** è facoltativo nella traccia e consigliato dalle slide "se manca": è rimandato e richiederà una nuova versione del contratto [P].

**Da evitare:** conversazioni che si mescolano; pagina bloccata se manca il modello; domanda persa in caso di errore; risposte finte scambiabili per vere; modifiche alle cartelle degli altri.

## 3. Vincoli

- Slide, lezione 6, step 7-9: un container per componente; front-end che parla solo con il back-end; PostgreSQL con immagine ufficiale e volume; agente non esposto; credenziali in `.env`; OpenAPI come contratto del front-end; uno step per volta, con test e prova reale.
- Slide, lezioni 4 e 6: LM Studio sul PC, raggiunto con `host.docker.internal`.
- Decisioni 0001-0010: in particolare 0009 (risultati degli strumenti `esito`/`dati`/`errore`) e 0010 (agente con FastAPI; MCP streamable HTTP su `/mcp`). Il file si chiama `docker-compose.yml` (traccia e 0002), anche se le slide scrivono `compose.yaml`.
- Il contratto dei messaggi va unito **prima** del codice che lo usa (`CLAUDE.md`). **Fatto:** scritto da Emanuele, approvato da Carlo e unito (PR #14). Anche la decisione 0011 che lo accompagna è `accettata` (PR #15).
- Base di partenza: `backend/`, `frontend/` e i relativi test del progetto della lezione 6, che Carlo ha sul proprio PC. Si copia e si adatta solo ciò che serve.

## 4. Approcci considerati

| Approccio | Vantaggi | Svantaggi |
|---|---|---|
| A. Un solo container `web` (pagina e API insieme) | meno pezzi da avviare | si allontana dalle slide |
| **B. Front-end e back-end in due container** | è la struttura delle slide (lezione 6, "quattro container"); riusa il codice esistente | un container e un proxy in più |
| C. Pagina in Streamlit con API separata | Markdown e chat già pronti | poco riuso; meno controllo su attesa, elenco e blocco dell'invio |

**Scelto: B.** Carlo ha chiesto di seguire il più possibile le slide, e le slide indicano B.

## 5. Architettura

```
browser ──HTTP──> frontend ──HTTP──> backend ──HTTP──> agente ──> LM Studio (sul PC)
                  pagina e proxy     API e chat        (finto)    e server MCP
                  porta 8080         porta 8081        porta 8000   (agente vero)
                                        │
                                        └──> db (PostgreSQL, volume)
```

| Cartella | Contenuto |
|---|---|
| `web/backend/` | FastAPI: conversazioni, salvataggio, chiamata all'agente |
| `web/frontend/` | FastAPI: pagina statica e proxy `/api`; HTML, CSS e JavaScript senza framework |
| `web/agente_finto/` | piccolo servizio FastAPI per sviluppo e test |
| `web/tests/` | test Python e JavaScript |
| `docs/contratti/messaggi.md` | contratto tra back-end e agente |

Python 3.13, dipendenze con versione fissata in un `requirements.txt` per servizio, un Dockerfile per servizio e un `.dockerignore` comune in `web/`. La 0010 (Python 3.14 e uv) riguarda solo `agente` e `mcp_prodotti`. Il back-end non importa codice dell'agente; il front-end non importa codice del back-end.

## 6. Contratto con l'agente

Fa fede [`docs/contratti/messaggi.md`](../contratti/messaggi.md) (PR #14, decisione 0011). Questa sezione riassume ciò che serve all'applicazione e le nostre regole di controllo [P]: in caso di differenza vale il contratto. I campi delle fonti sono definitivi (PR #24): si ricavano da [`ricerca.md`](../contratti/ricerca.md) (decisione 0012). `direttiva` è `null` nei passaggi delle parti introduttive.

L'agente è **senza stato** [S]: riceve a ogni messaggio i testi della conversazione aperta [T] e non restituisce memoria. Le slide (lezione 6, step 6) prevedono invece che cronologia ed eventuale riassunto tornino aggiornati: **qui ce ne allontaniamo**. In cambio il database è più semplice e il formato interno dell'agente resta suo. Il prezzo è che i risultati degli strumenti non restano in memoria: se serve, l'agente ripete la ricerca.

`POST http://agente:8000/messaggio`

```json
{
  "messaggio": "Sono allergico alla frutta a guscio: quale biscotto posso comprare?",
  "cronologia": [
    {"ruolo": "utente", "testo": "Ciao"},
    {"ruolo": "assistente", "testo": "Ciao! Come posso aiutarti?"}
  ]
}
```

Risposta `200`:

```json
{
  "risposta": "testo in **Markdown** con citazione [1]",
  "fonti": [
    {"numero": 1, "documento": "Linee guida CREA 2018", "direttiva": "...",
     "sezione": "...", "pagina": 45, "url": null, "estratto": null}
  ],
  "strumenti": [
    {"nome": "cerca_linee_guida", "argomenti": {"query": "..."},
     "esito": "ok", "codice": null, "risultato": {"esito": "ok", "dati": {}},
     "durata_ms": 120}
  ],
  "citazioni_scartate": [],
  "limite_raggiunto": false
}
```

| Campo | Regola |
|---|---|
| `messaggio` | testo non vuoto, al massimo 4000 caratteri [P] |
| `cronologia` | coppie domanda/risposta completate della sola chat aperta, in ordine; `[]` al primo messaggio. Il back-end manda tutto, l'agente accorcia |
| `risposta` | testo non vuoto, Markdown |
| `fonti` | solo quelle citate; `[]` se nessuna. Obbligatori `numero` (intero positivo, citato come `[numero]` o insieme ad altri, `[1, 3]`), `documento`, `sezione`; facoltativi `direttiva`, `pagina`, `url`, `estratto` |
| `strumenti` | in ordine di chiamata; `[]` se nessuno. Obbligatori `nome`, `argomenti` (oggetto), `esito`, `durata_ms` (intero non negativo); facoltativi `codice` e `risultato` (oggetto, ma si accetta qualunque JSON) |
| `esito` | `ok`; `vuoto` se la ricerca non trova niente (`nessun_prodotto`, `nessun_risultato`); `errore` in ogni altro caso, compreso `troppe_corrispondenze`. È un riassunto per la traccia: il `risultato` mantiene il formato della 0009 |
| `citazioni_scartate` | numeri `[n]` già tolti dal testo dall'agente. Non si salvano e la pagina non li mostra: se l'elenco non è vuoto il back-end scrive una riga nel log (`citazioni scartate dall'agente: [4]`). Campo solo informativo: un valore che non è un elenco, o elementi che non sono interi, si ignorano senza rifiutare la risposta |
| `limite_raggiunto` | `false` se manca; `true` se l'agente si è fermato al massimo delle iterazioni |
| campi che possono mancare | `direttiva`, `pagina`, `url`, `estratto`, `codice`, `risultato`, `citazioni_scartate`, `limite_raggiunto`: assenti o `null` sono la stessa cosa. Più tollerante del contratto (nato quando i campi delle fonti erano provvisori): il contratto li vuole sempre presenti, con `null` solo dove lo dice; la prova di conformità controlla la regola del contratto |
| campi in più | ignorati |

- Tutto il contenuto è JSON standard (niente `NaN` né caratteri NUL).
- Le fonti citate devono essere nei risultati di `cerca_linee_guida`: lo controlla il codice dell'agente [T, S], che scarta i numeri inesistenti. Un eventuale `[n]` senza fonte resta testo semplice.
- Errore: codice HTTP 4xx o 5xx con `{"errore": {"codice": "modello_non_raggiungibile", "messaggio": "..."}}`. Codici del contratto: `422 richiesta_non_valida`, `503 modello_non_raggiungibile`, `504 tempo_scaduto`, `500 errore_interno`. Il back-end decide in base allo stato HTTP e mostra `messaggio`. Un errore senza questa forma diventa un messaggio generico.
- Un server MCP spento non è un errore: `200`, con esito `errore` e codice `strumento_non_disponibile` per quello strumento.
- `GET /salute` risponde `200` quando il servizio è acceso, anche con LM Studio spento; può aggiungere lo stato di LM Studio e dei server MCP, che il back-end non usa.

## 7. Back-end

### 7.1 API

| Operazione | Metodo | Esito |
|---|---|---|
| Crea una chat | `POST /chat` | `201`: `id`, `titolo`, `creata` |
| Elenca le chat | `GET /chat` | `200`: `id`, `titolo`, `creata`, `ultimo_messaggio`; la più recente prima |
| Legge una chat | `GET /chat/{id}` | `200`: dati, `in_corso`, `messaggi` in ordine cronologico |
| Rinomina | `PATCH /chat/{id}` | `200`; titolo da 1 a 100 caratteri |
| Invia un messaggio | `POST /chat/{id}/messaggi` | `200`: `domanda` e `risposta` |
| Elimina | `DELETE /chat/{id}` | `204` |
| Salute | `GET /salute` | `200` |

Le cinque operazioni delle slide ci sono tutte; `PATCH` copre la ridenominazione. Documentazione su `/docs` e `/openapi.json` [S].

Errori, sempre come `{"errore": "..."}`: `404` chat inesistente, `409` risposta già in corso (invio o eliminazione), `422` dati non validi, `503` database non disponibile. Per l'agente: `503` non raggiungibile o modello non raggiungibile (se l'agente risponde `503`), `504` fuori tempo (nostro o `tempo_scaduto` dell'agente), `502` ogni altro errore o risposta non conforme al contratto. Verso la pagina l'errore resta un solo testo; codice e messaggio separati servono solo tra agente e back-end.

Titolo: "Nuova conversazione", poi i primi 50 caratteri del primo messaggio se non è già stata rinominata.

### 7.2 Dati

| Tabella | Colonne |
|---|---|
| `chat` | `id`, `titolo` (può mancare), `creata`, `in_corso_da` e `turno_id` (vuoti se libera) |
| `messaggi` | `id`, `chat_id`, `ruolo` (`utente`, `assistente`, `errore`), `testo`, `fonti` JSONB, `strumenti` JSONB, `limite_raggiunto`, `data` |

La cronologia per l'agente non è una colonna: si ricava dai messaggi, tenendo solo ogni domanda seguita subito dalla sua risposta. Tabelle create all'avvio se mancano. Eliminando una chat si eliminano i suoi messaggi.

### 7.3 Invio di un messaggio

1. In una transazione: se la chat è occupata, `409`; altrimenti la segna occupata, salva la **domanda** e il titolo.
2. Chiama l'agente con messaggio e coppie completate, senza tenere aperta la transazione.
3. Se va bene: salva risposta, fonti, strumenti e `limite_raggiunto`, e libera la chat.
4. Se va male: salva un messaggio di ruolo `errore` e libera la chat. La domanda fallita resta visibile ma, non avendo una risposta, non arriva all'agente al turno successivo.

Rispetto al progetto della lezione 6 il punto 4 cambia: lì la domanda non veniva salvata, mentre la traccia chiede l'errore **nella conversazione**.

Se il back-end si ferma durante una risposta, al riavvio libera le chat occupate e vi aggiunge un messaggio di errore ("risposta interrotta"). Se invece, con il back-end acceso, il salvataggio finale fallisce, l'occupazione scade da sola 60 secondi dopo il tempo massimo dell'agente. Ogni turno ha un identificativo: una risposta arrivata dopo la scadenza non sovrascrive il turno successivo.

Tempo massimo per l'agente: `AGENTE_TIMEOUT`, predefinito 660 secondi: il contratto (`messaggi.md`, "Tempi") chiede almeno 660, perché l'agente si ferma da solo a `TEMPO_MASSIMO` (600) e risponde `tempo_scaduto`. Si cambia in `.env`. Il proxy aspetta 30 secondi in più, l'occupazione della chat scade 60 secondi dopo.

### 7.4 Un solo punto di contatto

Solo `web/backend/agente_remoto.py` conosce il formato dell'agente: lo controlla e lo traduce **prima** di salvare. Il resto del codice usa strutture proprie.

## 8. Front-end

```
┌──────────────────────────┬─────────────────────────────────────────────┐
│ [ + Nuova conversazione ]│ Biscotti senza frutta a guscio    [✎] [🗑]  │
│                          ├─────────────────────────────────────────────┤
│ CONVERSAZIONI            │          ┌──────────────────────────────┐   │
│ ▌Biscotti senza frutta…  │          │ Sono allergico alle nocciole │   │
│ ▌oggi, 10:42             │          └──────────────────────────────┘   │
│  Frequenza dei dolci     │ ┌────────────────────────────────────────┐  │
│  ieri, 16:05             │ │ Risposta in Markdown … [1]             │  │
│  Yogurt a confronto      │ │ FONTI                                  │  │
│  18 novembre             │ │ [1] Linee guida CREA 2018 – sez., p.45 │  │
│                          │ │ ▸ Strumenti utilizzati (2)             │  │
│                          │ └────────────────────────────────────────┘  │
│                          │ ● ● ●  elaborazione in corso: può richiedere│
│                          │        alcuni minuti.                       │
│                          ├─────────────────────────────────────────────┤
│                          │ [ Scrivi un messaggio…           ] [ Invia ]│
└──────────────────────────┴─────────────────────────────────────────────┘
```

| N. traccia | Comportamento |
|---|---|
| 1 | "+ Nuova conversazione" apre una conversazione vuota; se quella aperta è già vuota non ne crea un'altra |
| 2 | Elenco dalla più recente, con titolo e data ("oggi, 10:42", "ieri, 16:05", "18 novembre"); quella aperta è evidenziata |
| 3 | Utente a destra e colorato, agente a sinistra; ordine cronologico |
| 4 | Markdown con elenchi, grassetto e tabelle. Indicatore di attesa; invio disattivato in tutta la pagina fino alla risposta; si possono leggere le altre conversazioni |
| 5 | Fonti sotto la risposta: `[numero]` documento, direttiva, sezione, pagina e collegamento se presente; `estratto` apribile se c'è |
| 6 | Pannello richiudibile: nome, argomenti, esito (`ok`, `vuoto`, `errore`) con eventuale codice, durata e, se c'è, risultato |
| 7 | Invio manda, Maiusc+Invio va a capo, messaggio vuoto non inviabile |

- **Attesa:** l'indicatore dice "Elaborazione in corso: può richiedere alcuni minuti.", perché con il modello su CPU una risposta richiede da 2 a 10 minuti.
- **Errori:** i messaggi di ruolo `errore` appaiono nella conversazione con uno stile diverso e con la nota "La domanda non resta nella conversazione: l'assistente non la ricorderà. Ripetila.": un turno fallito non entra nella cronologia inviata all'agente, quindi per esempio un'allergia detta in quel turno non gli arriva. Si dice "non resta" e non "non è arrivata" perché con il tempo scaduto la domanda all'agente arriva, ma non viene ricordata. Se non risponde il front-end, il back-end o il database, l'errore appare nella conversazione aperta e il testo torna nella casella. La pagina resta utilizzabile.
- **Ricarica durante l'attesa:** se la chat risulta `in_corso`, la pagina mostra l'attesa e ricontrolla ogni 3 secondi.
- **Limite raggiunto:** la risposta riporta l'avviso che l'agente si è fermato al numero massimo di passaggi.
- **Elimina** chiede conferma. **Rinomina** modifica il titolo in alto.
- **Avviso fisso** sotto la casella: i dati dei prodotti sono inseriti da volontari, verificare sempre l'etichetta. Usa lo stesso testo del contratto dei prodotti ("Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta.") e si aggiunge a quello degli strumenti, non lo sostituisce [P].
- **Sicurezza del testo:** la risposta del modello non è fidata. Markdown con `marked` e HTML ripulito con `DOMPurify`, copiati nel progetto con le loro licenze, così la pagina funziona senza Internet [P]. Immagini escluse; collegamenti solo `http` o `https`. Il testo dell'utente è mostrato senza interpretarlo.
- **Schermi stretti:** elenco sopra la conversazione. Navigabile da tastiera, con etichette per i lettori di schermo.
- Il proxy lascia passare solo le operazioni del documento OpenAPI del back-end, salvato nel front-end come contratto [S]. L'indirizzo del back-end viene dalla configurazione [S].

Lo stile grafico (colori, caratteri) è lasciato a chi sviluppa, partendo dallo schema della traccia.

## 9. Agente finto

Segue la sezione 6 e serve a sviluppo e test, con errori e ritardi a comando. Quando arriva quello di Emanuele, o direttamente l'agente vero, il Compose usa il suo. Ogni risposta inizia con **`[AGENTE FINTO]`** e usa testi e prodotti segnaposto: niente informazioni nutrizionali o allergeni che possano sembrare vere. Indica quanti turni ha ricevuto nella cronologia, così si vede che le conversazioni restano separate.

| Il messaggio contiene | Comportamento |
|---|---|
| `allerg` | risposta con tabella e due strumenti |
| `linee guida` | risposta con una fonte |
| `vuoto` | strumento con esito `vuoto` e codice `nessun_prodotto`, nessuna fonte |
| `non disponibile` | risposta con strumento in `errore`, codice `strumento_non_disponibile` |
| `limite` | risposta con `limite_raggiunto: true` |
| `errore modello` | `503` con codice `modello_non_raggiungibile` e messaggio |
| `lento` | risposta dopo 20 secondi |
| `rotto` | risposta non conforme |
| altro | risposta semplice |

## 10. Docker Compose

| Servizio | Costruzione | Porte sul PC | Dipende da |
|---|---|---|---|
| `frontend` | `web/frontend/Dockerfile` | `127.0.0.1:8080` | `backend` pronto |
| `backend` | `web/backend/Dockerfile` | `127.0.0.1:8081` (per consultare `/docs`) | `db` pronto, `agente` pronto |
| `db` | `postgres:17.12-alpine` | nessuna | volume `postgres_dati` |
| `agente`, `mcp_prodotti`, `mcp_linee_guida`, `qdrant` | dei compagni (Compose di Emanuele, PR #39 e #48) | 8000, 8001, 8002 su `127.0.0.1`; `qdrant` nessuna | |

- Il back-end aspetta che l'agente sia **pronto** (`service_healthy`, consiglio di Emanuele): il `/salute` dell'agente risponde anche con LM Studio spento e l'agente non aspetta i server MCP, quindi l'attesa dura pochi secondi e la pagina si apre anche senza modello. Se l'agente si ferma dopo, la pagina resta aperta e dice che l'assistente non è raggiungibile.
- Tutti i servizi hanno `restart: unless-stopped`, come quelli dei compagni. Nome del progetto `assistente_spesa` (scelto da Emanuele per l'indice di Qdrant): il volume delle chat è `assistente_spesa_postgres_dati`.
- `agente` ha `host.docker.internal` configurato, anche su Linux.
- Credenziali solo in `.env`, escluso da Git; senza `.env` il Compose si ferma e dice di copiare `.env.example`. La prima PR che tocca il Compose aggiunge `.env` al `.gitignore`.
- `mcp_linee_guida` e `qdrant` sono arrivati il 5/12 con il Compose di Emanuele, che è la base del file. L'agente si collega ai server MCP a ogni messaggio.
- Agente di Emanuele collegato (Issue #18): `build: ./agente` e variabili `LMSTUDIO_URL`, `MODELLO`, `MCP_PRODOTTI_URL`, `MCP_LINEE_GUIDA_URL`, con i nomi del suo codice. Limite di iterazioni e tempo massimo si aggiungono quando li aggiunge lui. L'agente finto resta solo per i test.

Variabili di `.env.example`: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `AGENTE_TIMEOUT`, `LOG_LEVEL` e le quattro dell'agente.

## 11. Prove

**Automatiche** (agente e database simulati, come nelle slide): contratto valido e ogni violazione; ogni operazione e codice di errore; domanda ed errore salvati; domande fallite escluse dalla cronologia; conversazioni separate; `409` su doppio invio; ripresa dopo interruzione; proxy; funzioni JavaScript (date, fonti, strumenti, pulizia del Markdown, con HTML malevolo); struttura del Compose. Le prove con PostgreSQL vero usano un database separato e usa e getta (`web/compose.prove.yml`), mai quello delle conversazioni.

**Conformità dell'agente:** una serie di prove che interroga un indirizzo qualsiasi e controlla il contratto. Gira prima sull'agente finto e poi, identica, su quello di Emanuele: è la verifica di ingresso per l'integrazione [P]. Le citazioni nel testo si riconoscono con la stessa regola dell'agente (`agente/src/agente/fonti.py`): numeri di 1-3 cifre tra quadre, anche più d'uno separati da virgola (`[1, 3]`); un numero più lungo, come un codice a barre, resta testo.

**Reali, nel browser con Docker:**

| Prova | Esito atteso |
|---|---|
| `docker compose up` da una copia pulita, seguendo il README | i servizi risultano attivi; pagina su `http://localhost:8080` |
| Conversazione con fonte, tabella e strumenti | tutto visibile come nella sezione 8 |
| Due conversazioni alternate | contenuti e turni separati |
| `docker compose down`, poi `up` | conversazioni ancora presenti |
| Agente fermato (`docker compose stop agente`) | errore nella conversazione, pagina utilizzabile; riavviato, si riprende |
| `errore modello`, `rotto` e fuori tempo (`lento` con `AGENTE_TIMEOUT=5`) | messaggio chiaro, domanda conservata |
| Ricarica della pagina durante `lento` | attesa, poi risposta |
| Chat lunga con allergia dichiarata nel primo messaggio (agente vero) | l'agente ne tiene ancora conto: accorciando la cronologia non deve perderla |
| `curl` alla porta 8000 dal PC | non risponde: agente non esposto |

Con LM Studio si prova solo dopo l'arrivo dell'agente vero; fino ad allora va dichiarato come **non verificato**.

## 12. Ordine di lavoro e PR

| Passo | Contenuto | Approvazione |
|---|---|---|
| 0 | Questa specifica e il piano in `docs/web/` | nessuna |
| 1 | Contratto `docs/contratti/messaggi.md` (di Emanuele): **unito, PR #14** | Carlo, data |
| 2 | Back-end e agente finto (slide, step 7) | nessuna |
| 3 | Front-end (slide, step 8) | nessuna |
| 4 | `docker-compose.yml`, `.env.example`, `.gitignore`, README, comandi in `CLAUDE.md` (slide, step 9) | Emanuele o Michele |
| 5 | Integrazione dei componenti veri e prove | secondo i file toccati |

Per ora si lavora solo in locale, con commit e senza push né PR (deciso da Carlo). Il contratto è unito. La decisione 0011 è `accettata` (PR #15): per pubblicare manca solo il via di Carlo. Traguardo proposto per i passi 1-4: **mercoledì 2 dicembre** [P]; in pianificazione lo scheletro era previsto per il 30/11, quindi la data va corretta con il gruppo.

## 13. Punti aperti, che non bloccano

- Campi delle fonti: dipendono dal contratto di ricerca di Michele.
- Se l'agente riporterà il confronto tra prodotti come tabella Markdown (la pagina la mostra già).
- Porta, variabili e tempi di prima indicizzazione di Michele; modello definitivo (Emanuele ha scelto `google/gemma-4-e4b`, da provare).

## 14. Lasciato a chi sviluppa

Stile grafico, nomi interni di funzioni e file, testi esatti dei messaggi di errore (in italiano e comprensibili), divisione dei moduli JavaScript, versioni delle librerie (fissate, partendo da quelle della lezione 6).

## 15. Allineamento dopo l'approvazione

Modifiche fatte il 2026-11-30 per le PR #8, #10, #11 e #12, unite nel frattempo:

- strumenti: `esito` solo `ok` o `errore` e nuovo campo `codice_errore` (0009); tolto `vuoto`; `risultato` può essere un oggetto;
- trasporto MCP deciso (0010); avviso della pagina con lo stesso testo del contratto dei prodotti;
- aggiunte le prove di conformità dell'agente e l'identificativo del turno;
- un solo `.dockerignore` in `web/`.
- lavoro solo in locale e ordine di pubblicazione (sezioni 3 e 12); le attese dai compagni sono elencate nel piano.

Modifiche del 2026-11-30 dopo le risposte di Emanuele. Carlo ha chiesto di procedere in autonomia, senza confermare ogni punto: le scelte sono quelle consigliate e si possono ancora cambiare. Dove contraddicono le voci precedenti, valgono queste.

- cronologia di soli testi, ricavata dai messaggi; tolti `cronologia` e `riassunto` da risposta e database (ci si allontana dalle slide, lezione 6, step 6);
- `strumenti`, `codice`, `numero`, `estratto`, `limite_raggiunto`; torna l'esito `vuoto`;
- errori dell'agente con codice e messaggio; tempo massimo 120 s;
- contratto di Emanuele unito (PR #14): aggiunti `citazioni_scartate` e i codici `422`, `504`, `500`; campi allora provvisori trattati con tolleranza (definitivi dal 2026-12-01, PR #24);
- `mcp_prodotti` nel Compose fin dall'inizio; prova dell'allergia in una chat lunga.

Modifiche del 2026-12-05, all'unione con il lavoro dei compagni (`dev` a `f703d61`). Dove contraddicono le voci precedenti, valgono queste.

- porte: pagina 8080 e back-end 8081, perché 8000, 8001 e 8002 sono ora pubblicate da agente e server MCP;
- `AGENTE_TIMEOUT` 660 s (contratto, "Tempi"); proxy 690 s, scadenza del turno 720 s;
- il back-end aspetta che l'agente sia pronto; `restart: unless-stopped`; nome del progetto `assistente_spesa`, volume `postgres_dati`;
- il controllo di salute dell'agente nel Compose ignora un eventuale proxy di Docker, come quelli di `frontend` e `backend` (prima usava `urlopen` su `localhost`).

Modifica del 2026-12-06: mentre "+ Nuova conversazione" aspetta il back-end, la casella è in sola lettura e l'invio è spento (prima una domanda scritta e inviata in quel momento finiva nella chat ancora aperta). Prove in `web/tests/js/app.test.mjs`.

Modifiche del 2026-12-10 per la Issue #55 di Emanuele, dopo la sua verifica con l'agente vero:

- la prova di conformità riconosce anche le citazioni `[1, 3]` e ignora i numeri tra quadre con più di 3 cifre, come l'agente;
- `citazioni_scartate` letto dal back-end e scritto solo nel log, non nel database né nella pagina: salvarlo avrebbe richiesto una colonna nuova e la modifica dei volumi già esistenti a pochi giorni dalla consegna, per un campo che il contratto dice "normalmente vuoto". Nessun cambio al formato salvato, all'API della pagina o al contratto;
- testo dell'attesa e nota sotto i messaggi di errore (sezione 8).

## 16. Limiti noti

Aggiornati al 2026-12-06. "Provato" vuol dire visto davvero (esiti in `prove-agente.md` e `prove-scheletro.md`); il resto è ricavato dal codice o dalla documentazione.

**Tempi**

- **Risposte lente su CPU.** Con `google/gemma-4-e4b` senza scheda grafica una risposta ha richiesto da 94 a 591 s (provato il 2026-12-05, 7 domande). La pagina mostra l'indicatore di attesa per tutto il tempo e non si interrompe da sola prima di 660 s (`AGENTE_TIMEOUT`).
- **Margine stretto sul caso combinato.** Il caso più lungo ha impiegato 591 s su `TEMPO_MASSIMO` 600 dell'agente: se il modello impiega di più, l'agente risponde `504 tempo_scaduto` e la pagina mostra l'errore nella conversazione. È un limite dell'agente (`docs/agente/appunti-presentazione.md`); il 504 con il modello vero non è mai stato visto.
- **Firefox.** Firefox di norma chiude una richiesta che non risponde entro 300 s (`network.http.response.timeout`). Con risposte più lunghe la pagina può mostrare un errore di collegamento anche se il back-end salva la risposta: ricaricando, la risposta compare. Provato solo in Chromium (browser integrato), dove una attesa di circa 571 s è arrivata senza interruzioni; in Firefox non è stato provato. Si può alzare il valore da `about:config`.

**Pagina**

- **Avvisi ripetuti dai lettori di schermo.** I messaggi di errore già presenti in una chat hanno `role="alert"`: aprendo quella chat un lettore di schermo può annunciarli di nuovo (`vista.js`, messaggi di ruolo `errore`). Lasciato per scelta: il caso è raro e l'errore resta comunque leggibile.
- **Numeri delle fonti scritti come collegamento.** Se il modello scrive `[1](indirizzo)` invece di `[1]`, il Markdown lo trasforma in un collegamento con il testo `1`, senza parentesi quadre. Lasciato per scelta: la fonte resta elencata sotto la risposta.
- **"Riprova" dell'elenco.** Se l'elenco delle chat non si legge ma "+ Nuova conversazione" riesce, il pulsante "Riprova" sparisce; l'elenco si rilegge comunque al primo invio. Visto leggendo il codice, non provato.
- **Back-end riavviato durante un'attesa.** Se il back-end si ferma mentre la pagina aspetta, l'errore "interrotta da un riavvio" compare al primo invio o ricaricando; reinviando il testo rimasto nella casella, la domanda compare due volte nella chat. Visto nelle prove con l'agente finto.
- **Allergia detta all'inizio di una chat lunga.** Il back-end manda tutta la cronologia e l'agente la accorcia: in una chat molto lunga l'agente può non vedere più un'allergia detta all'inizio. Non provato con il modello vero; conviene ripetere l'allergia o aprire una conversazione nuova.

**Sicurezza (accettato perché il sistema è locale e senza utenti)**

- Nessuna autenticazione, come chiede la traccia. Le porte 8080 e 8081 sono pubblicate solo su `127.0.0.1`, quindi non sono raggiungibili da altri computer.
- Nessuna difesa contro CSRF e DNS rebinding: una pagina web malevola aperta nello stesso browser potrebbe in teoria mandare richieste all'API locale. Per un prototipo locale il rischio è accettato; in un uso vero servirebbero un controllo dell'intestazione `Origin` e dell'host.
