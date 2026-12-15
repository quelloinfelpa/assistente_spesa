# Prove con l'agente di Emanuele (scheletro)

Data: 2026-12-01. Branch locale `feature/compose-agente`, agente del commit `e1055b4` (PR #17). Docker Desktop su Windows 11, pagina nel browser integrato. Prove eseguite da Claude.

**L'agente risponde ancora con testi fissi: LM Studio e il modello non sono stati provati.** Le prove precedenti, con l'agente finto, sono in [`prove-scheletro.md`](prove-scheletro.md).

## Eseguite

| Prova | Esito osservato |
|---|---|
| `docker compose config -q`, `up -d --build` | immagine di `agente` costruita; `agente`, `backend`, `db`, `frontend` `healthy` |
| `down`, poi `up -d --wait` | tutto pronto in circa 18 secondi |
| conformità: `AGENTE_PROVA_URL=http://agente:8000`, da un container nella rete di Compose | 9 passate su 9 |
| dopo la PR #24 (`dev` a `1561831`, immagini ricostruite, `-p prova-allinea`): conformità con `direttiva` testo o `null` | 16 passate su 16: 9 chiamano l'agente, 7 controllano le regole della prova stessa. Le risposte fisse hanno sempre una direttiva: il caso `null` non è stato visto dall'agente |
| fonte con il collegamento vero al PDF del CREA | mostrato nella pagina (browser integrato) con `#page=189` intatto; il PDF non è stato aperto |
| `/salute` | 2,0 s; `mcp_prodotti` raggiunto davvero (`true`), LM Studio e `mcp_linee_guida` `false` |
| `mcp_prodotti` fermo e indirizzo di LM Studio che non risponde mai | `/salute` in 2,0 s, container `healthy`, controlli riusciti |
| messaggio senza parola chiave (scritto con la tastiera nel browser) | tabella, citazione `[1]`, fonte con pagina ed estratto, tre strumenti con argomenti, esito e durata |
| `#errore-modello`, `#tempo-scaduto`, `#errore-interno` | messaggio dell'agente nella chat, domanda conservata, casella svuotata |
| `#limite` | risposta con l'avviso "si è fermato al numero massimo di passaggi" |
| `#mcp-giu` | `cerca_linee_guida` segnato `errore (strumento_non_disponibile)`, 2,0 s |
| `#vuoto` | `cerca_prodotto` segnato `vuoto (nessun_prodotto)` |
| `#citazione-scartata` | risposta mostrata con la sola fonte `[1]` |
| `down` e `up` | chat identica byte per byte |
| agente fermato e riacceso | `503` "L'assistente non è raggiungibile", poi risponde |
| segreti | password assente da `agente`, `frontend`, `mcp_prodotti` e dai log; porte pubblicate solo `127.0.0.1:8001` e `8002` |

I casi con `#` sono stati inviati con uno script nella pagina, attraverso il suo modulo. Riaccensione e chat dopo il riavvio sono state controllate dall'API.

## Simulate

Un piccolo server sul PC, in ascolto su `127.0.0.1:1234` al posto di LM Studio:

- che elenca il modello: l'agente lo raggiunge con `host.docker.internal` (`raggiungibile: true`);
- che accetta e non risponde: `/salute` in 2,0 s, `false`;
- che manda un byte ogni 1,5 s: `/salute` non risponde in 30 s, più dell'attesa del controllo di Docker. Caso artificiale, lasciato così; nessun altro servizio dipende da quel controllo.

## Non verificato

- LM Studio vero, modello, ciclo dell'agente, strumenti chiamati durante una risposta, chat lunga con allergia.
- I test di `agente/` (chiedono `uv`, non avviati).
- Linux e macOS, clone da GitHub, altri browser.

## 5 dicembre 2026: agente vero con `AGENTE_FINTO=1`, prima della pubblicazione

Branch `feature/web-interfaccia` (da `dev` a `f703d61`), Docker 29.2.0, progetto Compose separato `-p prova-web` con un file di configurazione copiato da `.env.example` (password casuale, `AGENTE_FINTO=1`). Qdrant `v1.20.3` non è sul PC e non è stato scaricato: per la prova un file aggiuntivo toglieva all'agente l'attesa dei server MCP, e sono partiti `frontend`, `backend`, `db`, `agente`, `mcp_prodotti`. Alla fine container, volume e immagini di prova sono stati cancellati.

### Eseguite

| Prova | Esito |
|---|---|
| `docker compose config -q` sul file vero | valido |
| ordine di avvio | `db`, `agente` e `mcp_prodotti` `healthy`, poi `backend` (partito solo dopo l'agente `healthy`), poi `frontend`; tutto pronto in 23 s |
| porte | 8000, 8001, 8080, 8081 solo su `127.0.0.1`; `db` senza porte |
| variabili nei container | `frontend` e `backend` con `AGENTE_TIMEOUT=660`, `agente` con `TEMPO_MASSIMO=600`; password solo nel `backend` (e in `db`), mai nei log del `backend` né la domanda |
| conformità (`tests/test_conformita_agente.py`) dal PC su `http://127.0.0.1:8000` | **16 passati** |
| API passando dal front-end (8080) | domanda normale e `#limite`, `#mcp-giu`, `#vuoto`, `#citazione-scartata` → 200; `#errore-modello` → 503, `#tempo-scaduto` → 504, `#errore-interno` → 502, con il testo per l'utente; 16 messaggi salvati e riletti; chat eliminata (204) |
| pagina nel browser integrato | tabella dei valori, fonte con collegamento al PDF del CREA, "Strumenti utilizzati (3)", errore di tempo scaduto nella conversazione |
| agente fermato | la pagina risponde 503 "L'assistente non è raggiungibile" |
| back-end chiuso dall'interno (SIGTERM) | ripartito da solo (`restart: unless-stopped`) e `healthy` in circa 5 s |
| `down` e `up` | la chat è rimasta |
| controllo di salute dell'agente con un proxy finto (`http_proxy`) | quello di `dev` fallisce, quello nuovo riesce (prova con un server locale, fuori da Docker) |

### Non verificato

- Attesa vera di 660 s: l'agente con risposte fisse risponde subito, e il caso `#tempo-scaduto` restituisce l'errore senza aspettare. Solo i valori nei container sono controllati.
- In Firefox una richiesta senza risposta si interrompe di norma dopo 300 s (`network.http.response.timeout`): con il modello vero una domanda lunga potrebbe mostrare un errore di collegamento prima della risposta; il back-end la salva comunque e dovrebbe comparire ricaricando la chat. Non provato: il browser integrato è Chromium.
- Sistema intero con `qdrant` e `mcp_linee_guida` (immagine da scaricare), LM Studio e modello veri. Provato nella sezione seguente.

## 5 dicembre 2026, pomeriggio: sistema intero con modello e indice veri

Dopo l'apertura della PR #54, sullo stesso branch (`7bf6b74`). Il sistema è avviato con `docker compose up -d` dal `.env` locale di Carlo, senza modificarlo, più `AGENTE_TIMEOUT=660` passato solo per quell'avvio, perché il suo `.env` ha ancora 120. Tutti i 7 servizi sono risultati pronti in 25 s.

Componenti:
- **Qdrant:** `v1.20.3`. L'indice è stato costruito da capo: 1210 frammenti in circa 25 minuti, dalle 16:05 alle 16:30.
- **Modello:** LM Studio sull'host con `google/gemma-4-e4b` (Q4_K_M, 6,33 GB), contesto 8192 come nelle prove di Emanuele, su CPU.
- **Controllo dell'agente:** il `/salute` dell'agente dava il modello raggiungibile e i due server MCP attivi.

### Eseguite

Le prime cinque domande sono passate dal front-end (`http://127.0.0.1:8080/api/...`), come fa la pagina, con un client Python e un timeout di 760 s.

| Chat | Domanda | HTTP | Tempo | Strumenti | Risposta |
|---|---|---|---|---|---|
| A | "Quanto sale al giorno consigliano le linee guida?" | 200 | 302 s | `cerca_linee_guida` | meno di 5 g al giorno, 4 fonti CREA con pagina |
| A | "E per gli anziani vale lo stesso limite?" | 200 | 260 s | `cerca_linee_guida` | 4 g al giorno: la domanda è stata capita grazie alla cronologia |
| B | "Quanti zuccheri hanno i Baiocchi?" | 200 | 179 s | `cerca_prodotto` | 3 prodotti da 23 g/100 g; chiede quale si intende |
| C | domanda combinata (allergia alla frutta a guscio e zuccheri) | 200 | 591 s | `cerca_prodotto`, `cerca_linee_guida`, `verifica_allergeni` | frutta a guscio presente; 3 fonti |
| D | "Che tempo fa a Roma?" | 200 | 94 s | nessuno | rifiuto motivato: fuori ambito |
| E (pagina) | "Quante porzioni di frutta e verdura al giorno consigliano le linee guida?" | 200 | circa 264 s | `cerca_linee_guida` | almeno 5 porzioni (2 di verdura, 3 di frutta), 3 fonti |
| E (pagina) | domanda combinata, come secondo messaggio della chat | 200 | circa 571 s | 3 strumenti | 2 Baiocchi con frutta a guscio, regola del 10% citata |

Le ultime due domande della tabella sono state fatte dalla pagina, nel browser integrato (Chromium).

Altri controlli:
- **Attesa lunga nel browser:** la pagina è rimasta su "Elaborazione in corso" per circa 571 s senza interrompersi. Poi ha mostrato la risposta, e la voce della chat nell'elenco è passata da "in attesa di risposta…" all'ora.
- **Fonti e strumenti:** fonti con documento, sezione, pagina ed estratto; riquadro "Strumenti utilizzati" con il numero giusto.
- **Log:** in nessun servizio compaiono la password del database o il testo delle domande. Nell'agente ci sono solo 67 avvisi "LM Studio non raggiungibile", tutti precedenti alle 16:22, quando il modello non era ancora caricato.

### Osservato

- **Margine dei tempi.** Il combinato ha impiegato 591 s, cioè 9 s sotto `TEMPO_MASSIMO` (600). Con un rimando del revisore scadrebbe con 504 `tempo_scaduto`. È il limite noto annotato da Emanuele in `docs/agente/appunti-presentazione.md`. L'interfaccia aspetta 660 s, quindi riceverebbe l'errore leggibile dell'agente.
- **Clic veloce su "Nuova conversazione".** Con l'automazione del browser, scrivere e premere Invio subito dopo il clic ha mandato la domanda nella chat ancora aperta, la E. La nuova conversazione non era ancora stata creata. Una persona difficilmente è così veloce, ma la casella resta attiva mentre la chat nuova si crea. Per ora è solo annotato, senza correzione.
- **Dati lasciati sul PC.** Le chat di prova (A-E e una vuota) restano nel volume `assistente_spesa_postgres_dati` di Carlo, l'indice nel volume `assistente_spesa_qdrant_dati`.

### Non verificato

- **Firefox:** la prova lunga è stata fatta solo in Chromium, non in Firefox, che di norma interrompe una richiesta dopo 300 s.
- **Errore di tempo scaduto:** non si è mai arrivati a 660 s, quindi il 504 `tempo_scaduto` vero dell'agente non è stato visto con il modello vero.

## 15 dicembre 2026: passi dell'agente nella pagina (Issue #68), con l'agente finto di `web/`

Branch `feature/web-avanzamento-passi` (da `dev` a `349a5f2`). Prova a mano, fuori da Compose: PostgreSQL usa e getta di `compose.prove.yml`, agente finto di `web/` (`python -m agente_finto`, una riga del flusso al secondo), back-end e pagina avviati da `web/` con `AGENTE_TIMEOUT=60`; `.env` non toccato. Browser integrato (Chromium). Alla fine processi fermati e `compose.prove.yml` spento.

### Eseguite

| Prova | Esito |
|---|---|
| `GET /api/chat/1/avanzamento` dal proxy della pagina, senza turni | `{"passo":null}`: il proxy lascia passare la rotta nuova |
| "Sono allergico alla frutta a guscio" | nella riga di attesa, uno alla volta e circa uno al secondo: Collego gli strumenti, Leggo la domanda, Scelgo come rispondere, Verifico gli allergeni, Leggo i risultati e preparo la risposta, Controllo la risposta; poi la risposta con "Strumenti utilizzati (2)" e la frase fissa al posto dell'ultimo passo |
| "errore modello" | due passi, poi l'errore "Il modello linguistico non risponde…" nella conversazione; il passo sparisce |
| "interrotto" (flusso senza riga finale) | tre passi, poi l'errore "La comunicazione con l'assistente si è interrotta. Riprovare." (502) nella conversazione; il passo sparisce |
| console del browser | solo i 503 e 502 voluti |
| log del back-end | nessun testo dei passi né la domanda; le 32 richieste di avanzamento compaiono solo nel log di accesso della pagina |

### Osservato

- La pagina chiede il passo una volta al secondo e l'agente finto ne manda uno al secondo: il passo "Cerco il prodotto «prodotto»" non si è visto, perché è stato sostituito prima della lettura successiva. È il comportamento scelto (si mostra solo l'ultimo passo); con il modello vero i passi durano di solito decine di secondi.

### Non verificato

- **Chat in attesa da un'altra scheda:** il passo letto dal ricontrollo è provato solo con le prove jsdom (`app.test.mjs`), non nel browser.
- Agente vero e modello vero: provati nella sezione seguente.

## 15 dicembre 2026, sera: passi con l'agente vero, in modalità finta e con il modello

Stesso branch, dopo la correzione del limite di tempo totale (`fd45b7c`). Con il sì di Carlo sono state ricostruite solo le immagini `agente`, `backend` e `frontend` (`docker compose build agente backend frontend`); la build ha scaricato l'immagine base `python:3.14-slim` e le 62 dipendenze dell'agente. `mcp_prodotti`, `mcp_linee_guida` e `qdrant` sono partiti con le immagini già presenti. `.env` non toccato: `AGENTE_FINTO=1` passato solo al comando. Domande nella chat vuota già esistente "Nuova conversazione" del 5/12, nel browser integrato.

### Eseguite

| Prova | Esito |
|---|---|
| `AGENTE_FINTO=1 docker compose up -d --wait` | tutti i servizi `healthy`; nell'agente `AGENTE_FINTO=1` |
| "Quali biscotti senza frutta a guscio posso comprare?" (agente vero, `AGENTE_FINTO=1`) | un passo al secondo: Collego gli strumenti, Leggo la domanda, Cerco il prodotto «biscotti frollini», Verifico gli allergeni, Cerco nelle linee guida; poi la risposta fissa e di nuovo la frase fissa |
| "Prova #tempo-scaduto" | nessun passo (con le parole chiave d'errore l'agente manda una sola riga `errore`, come dice il contratto), poi l'errore 504 "La risposta sta richiedendo troppo tempo…" nella conversazione |
| `docker compose up -d` senza la variabile | l'agente ripartito senza `AGENTE_FINTO` (valore del `.env`) |
| "Quanti zuccheri hanno i Baiocchi?" con LM Studio e `google/gemma-4-e4b` su CPU (contesto 8192) | turno di circa 4-5 minuti; passi visti nella pagina: Leggo la domanda (0 s), Scelgo come rispondere (33 s), Cerco il prodotto «Baiocchi» (78 s), Leggo i risultati e preparo la risposta (79 s), Controllo la risposta (163 s); poi la risposta con i valori di tre prodotti Baiocchi e la frase fissa |
| log del back-end | né "Baiocchi" né i testi dei passi; solo la riga `risposta strumenti=['cerca_prodotto']` |
| console del browser | solo gli errori voluti (503, 502, 504) |

Alla fine `docker compose down` (senza `-v`: chat e indice restano), modello scaricato dalla memoria e server di LM Studio fermato. Docker Desktop resta acceso.

### Non verificato

- Il passo di "Collego gli strumenti" con il modello vero non si è visto: la pagina legge una volta al secondo e il passo successivo era già arrivato.
- Il caso "l'agente tace dopo un passo" (limite totale) è provato solo con il test automatico `test_flusso_che_tace_dopo_un_passo`, non con un agente vero bloccato.
- Firefox e la chat in attesa da un'altra scheda, come sopra.
