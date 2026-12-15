# Assistente spesa

Prototipo di assistente agentico per la scelta consapevole di prodotti alimentari confezionati. Risponde a domande su prodotti, valori nutrizionali e allergeni (catalogo locale da Open Food Facts) e sulle *Linee guida per una sana alimentazione* del CREA, citando le fonti recuperate. Specifica: [`consegna.md`](consegna.md). Decisioni di progetto: [`docs/decisioni/`](docs/decisioni/README.md).

> **Stato:** agente, due server MCP, Qdrant e Compose funzionano e sono stati provati insieme (casi di prova del 5/12). L'interfaccia web (`web/`) è nel Compose e si apre su <http://localhost:8080>; è stata provata con l'agente a risposte fisse (`AGENTE_FINTO=1`) e con il modello vero (esiti in [`docs/web/prove-agente.md`](docs/web/prove-agente.md)), e l'11-12/12 i casi di prova sono stati rieseguiti dall'interfaccia con tutti i servizi ([`docs/agente/prove-sistema-completo.md`](docs/agente/prove-sistema-completo.md)). La prova di avvio da un clone pulito, con immagini e volumi nuovi, è stata fatta il 9-12/12 sullo stesso PC delle prove precedenti: build, riavvio con chat e indice conservati, LM Studio spento e agente fermato con errore leggibile e ripresa ([Issue #59](https://github.com/quelloinfelpa/assistente_spesa/issues/59)). Non è ancora stata fatta su una macchina davvero diversa. Il rapporto di valutazione definitivo ([`docs/valutazione/rapporto.md`](docs/valutazione/rapporto.md)) e il resoconto dell'interfaccia ([`docs/web/resoconto-applicazione.md`](docs/web/resoconto-applicazione.md)) sono stati uniti il 15/12. Lo stesso giorno l'agente ha ricevuto `POST /messaggio/flusso`, che invia i passi del turno mentre avvengono (decisione [0015](docs/decisioni/0015-avanzamento-agente-a-passi.md), provato con il modello vero); l'interfaccia lo usa e, mentre l'agente lavora, la pagina mostra l'ultimo passo al posto di "Elaborazione in corso" ([Issue #68](https://github.com/quelloinfelpa/assistente_spesa/issues/68)).

## Architettura

Un container per cartella, un responsabile per cartella (decisione [0002](docs/decisioni/0002-struttura-repository-e-responsabilita.md)); i due server MCP sono separati (decisione [0003](docs/decisioni/0003-server-mcp-separati.md)).

| Servizio | Cartella | Porta | Cosa fa | Responsabile |
|---|---|---|---|---|
| `frontend`, `backend`, `db` | [`web/`](docs/web/2026-11-30-applicazione-design.md) | 8080 (pagina), 8081 (API); `db` interno | pagina di chat; API che salva le conversazioni in PostgreSQL e chiama l'agente; database delle conversazioni, con volume persistente | Carlo Giacomini |
| `agente` | [`agente/`](agente/README.md) | 8000 | API HTTP (`POST /messaggio`, `POST /messaggio/flusso` con i passi del turno, `GET /salute`), grafo LangGraph con ciclo modello/strumenti e limite di iterazioni, client MCP verso i due server | Emanuele Oi |
| `mcp_prodotti` | [`mcp_prodotti/`](mcp_prodotti/README.md) | 8001 (`/mcp`) | `cerca_prodotto`, `verifica_allergeni`, `confronta_prodotti` sul catalogo locale, tutto deterministico | Emanuele Oi |
| `mcp_linee_guida` | [`mcp_linee_guida/`](mcp_linee_guida/README.md) | 8002 (`/mcp`) | `cerca_linee_guida`: ricerca semantica nel corpus CREA, con filtro per direttiva | Michele Molent |
| `qdrant` | — | interna | database vettoriale dell'indice delle linee guida, con volume persistente; lo usa solo `mcp_linee_guida` | Michele Molent (indice) |

Flusso: interfaccia web → agente → server MCP (streamable HTTP) → catalogo locale dei prodotti e indice in Qdrant. Il modello linguistico gira in **LM Studio sull'host**, non in un container: l'agente lo raggiunge con l'endpoint compatibile OpenAI su `host.docker.internal:1234`. Le citazioni, la traccia degli strumenti, gli esiti degli allergeni e i confronti sono costruiti dal codice, non dal modello (dettagli nei README dei componenti).

## Prerequisiti

- **Porte libere sul PC:** 8000, 8001, 8002, 8080 e 8081 (tutte pubblicate solo su `127.0.0.1`).
- **Docker** con Docker Compose v2. Su Docker Desktop lasciare al motore almeno 6 GB di memoria: il solo `mcp_linee_guida` ne usa circa 2.
- **[LM Studio](https://lmstudio.ai)** sull'host, con il server locale attivo sulla porta 1234 e il modello `google/gemma-4-e4b` caricato (o un altro, indicato in `MODELLO`).
- **Rete al primo build**: `mcp_linee_guida` scarica il modello di embedding (~1,5 GB) e i PDF del corpus. Il catalogo dei prodotti è già nel repository: nessuna chiamata a Open Food Facts.
- **Spazio su disco**: le immagini costruite occupano circa 6 GB (circa 5 GB la sola `mcp_linee_guida`, per il modello di embedding e le sue librerie); prevedere almeno 8 GB liberi, più l'indice nel volume di Qdrant.
- **Tempi indicativi su CPU** (portatile senza GPU dedicata): primo build circa 4-5 minuti con una rete veloce; prima indicizzazione del corpus circa 21-28 minuti; una risposta dell'agente da circa 1,5 a 9 minuti, a seconda di quanti strumenti usa; la domanda combinata (prodotto, allergeni e linee guida) può superare i 10 minuti di `TEMPO_MASSIMO` e finire nell'errore `tempo_scaduto` (vedi "Limiti noti"). Misure in [`docs/agente/casi-di-prova.md`](docs/agente/casi-di-prova.md) e, dall'interfaccia, in [`docs/agente/prove-sistema-completo.md`](docs/agente/prove-sistema-completo.md).

## Configurazione

```bash
cp .env.example .env
```

Da Windows PowerShell: `Copy-Item .env.example .env`. Poi, in `.env`, **cambiare `POSTGRES_PASSWORD`** (lettere e cifre). `.env.example` contiene i valori già adatti a Compose, commentati uno per uno; `.env` non si versiona, perché contiene la password del database delle conversazioni (LM Studio locale non richiede chiavi). Una variabile facoltativa tolta o commentata torna al predefinito del componente; senza le tre `POSTGRES_*` Compose si ferma e dice di copiare `.env.example`.

| Variabile | Valore in `.env.example` | Significato |
|---|---|---|
| `LMSTUDIO_URL` | `http://host.docker.internal:1234/v1` | endpoint compatibile OpenAI di LM Studio sull'host |
| `MODELLO` | `google/gemma-4-e4b` | identificativo del modello in LM Studio |
| `MCP_PRODOTTI_URL`, `MCP_LINEE_GUIDA_URL` | `http://mcp_prodotti:8001/mcp`, `http://mcp_linee_guida:8002/mcp` | indirizzi dei server MCP dentro Compose |
| `MAX_ITERAZIONI` | `6` | chiamate massime al nodo agente per turno; al limite l'agente lo dichiara |
| `MAX_RIMANDI` | `1` | rimandi massimi del revisore all'agente |
| `SOGLIA_RIASSUNTO`, `MESSAGGI_RECENTI` | `8`, `4` | oltre 8 messaggi i più vecchi vengono riassunti, gli ultimi 4 restano intatti |
| `TEMPO_MASSIMO` | `600` | secondi massimi per un turno, poi 504 `tempo_scaduto`; il timeout dell'interfaccia verso l'agente deve essere di almeno 660 s |
| `AGENTE_FINTO` | `0` | `1` = risposte fisse senza LM Studio né server MCP, per provare l'interfaccia |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | `assistente`, `CAMBIARE_PASSWORD`, `conversazioni` | obbligatorie: credenziali del database delle conversazioni, le ricevono solo `db` e `backend`. Valgono dalla prima creazione del volume: cambiarle dopo richiede `docker compose down -v`, che cancella chat e indice |
| `AGENTE_TIMEOUT` | `660` | secondi che l'interfaccia concede all'agente (1-3600), almeno `TEMPO_MASSIMO` + 60; il front-end aspetta 30 s in più e un turno rimasto a metà si libera dopo 60 s in più |
| `LOG_LEVEL` | `INFO` | dettaglio dei log di `frontend` e `backend` |

`mcp_prodotti` e `mcp_linee_guida` non richiedono variabili: le regolazioni facoltative di `mcp_linee_guida` (soglie, dimensione dei frammenti) sono descritte nel suo README.

## Avvio

```bash
cp .env.example .env          # configurazione: valori già adatti a Compose, commentati nel file
docker compose up -d --build  # costruisce le immagini e avvia tutti i servizi
docker compose ps             # stato e controlli di salute dei servizi
```

- **Primo build:** circa 4-5 minuti con una rete veloce (misurato il 5/12 su un clone pulito, con le immagini di base di Python e Qdrant già scaricate); `mcp_linee_guida` scarica il modello di embedding (~1,5 GB) e i PDF del corpus, verificati con la loro impronta (decisione 0013).
- **Indicizzazione automatica:** al primo avvio `mcp_linee_guida` indicizza da solo il corpus in Qdrant (circa 21-28 minuti su CPU); intanto `cerca_linee_guida` risponde `indice_non_pronto`. `docker compose ps` mostra `mcp_linee_guida` healthy già durante l'indicizzazione: l'indice è pronto quando nel log (`docker compose logs -f mcp_linee_guida`) compare la riga "Ricerca pronta". L'indice resta nel volume `assistente_spesa_qdrant_dati`: ai riavvii successivi il server è pronto in pochi secondi. Per reindicizzare a mano: `docker compose exec mcp_linee_guida mcp-linee-guida-indicizza --forza` (oppure `docker compose down -v`, che cancella il volume).
- **Catalogo prodotti:** è già nell'immagine di `mcp_prodotti`, nessuna chiamata a Open Food Facts all'avvio (decisione 0004).
- **Pagina di chat:** <http://localhost:8080>, appena `frontend` è `healthy` (il back-end aspetta che l'agente risponda a `/salute`, non l'indicizzazione). Documentazione dell'API delle conversazioni: <http://localhost:8081/docs>.
- **Indirizzi sull'host** (solo `127.0.0.1`, per le prove): agente `http://localhost:8000` (`GET /salute`, `POST /messaggio`, `POST /messaggio/flusso`), `mcp_prodotti` `http://localhost:8001/mcp`, `mcp_linee_guida` `http://localhost:8002/mcp`. Qdrant resta interno.
- **Senza LM Studio** l'agente parte comunque (`/salute` risponde 200) e a ogni messaggio restituisce l'errore `modello_non_raggiungibile`; con `AGENTE_FINTO=1` in `.env` usa risposte fisse, utili per provare l'interfaccia.
- **Con un server MCP fermo** l'agente prosegue con l'altro: il modello riceve un avviso e dichiara che il dato ora non è verificabile, senza cercarlo con l'altro strumento né darlo a memoria, e il codice aggiunge in fondo alla risposta la frase sugli strumenti non disponibili. Riavviato il server (`docker compose up -d`), dal turno successivo l'agente lo usa di nuovo senza essere riavviato ([README dell'agente](agente/README.md); casi 5 e 5b di [`prove-sistema-completo.md`](docs/agente/prove-sistema-completo.md)).
- **Arresto:** `docker compose down`: le chat (volume `assistente_spesa_postgres_dati`) e l'indice restano. `docker compose down -v` **cancella chat e indice** (poi la prima indicizzazione va rifatta).
- **Prova dell'interfaccia senza modello:** con `AGENTE_FINTO=1` in `.env` (poi `docker compose up -d`) l'agente risponde con testi fissi; scrivendo nel messaggio una parola chiave si vedono i casi particolari: `#errore-modello`, `#tempo-scaduto`, `#errore-interno`, `#limite`, `#mcp-giu`, `#vuoto`, `#citazione-scartata` ([README dell'agente](agente/README.md)).

### Problemi comuni

| Sintomo | Causa e rimedio |
|---|---|
| `required variable POSTGRES_... is missing a value` | manca `.env`, o la variabile è vuota: copiare `.env.example` in `.env` |
| `Cannot connect to the Docker daemon` o `error during connect` | Docker Desktop è spento |
| `port is already allocated` o `ports are not available` | una delle porte 8000-8002, 8080, 8081 è occupata da un altro programma: chiuderlo |
| `backend` esce e nei log c'è `password authentication failed` | `.env` è cambiato dopo la creazione del volume: rimettere la password di prima, oppure `docker compose down -v` (cancella chat e indice) |
| `backend` esce e nei log c'è `Configurazione non valida` | correggere in `.env` la variabile indicata |
| ogni domanda finisce con "L'assistente ha risposto con un errore (codice 404)" | l'immagine dell'agente è precedente al 15/12 e non ha `POST /messaggio/flusso`, che il back-end usa per i passi: ricostruirla con `docker compose up -d --build` |
| La pagina dice "L'assistente non è raggiungibile" | il servizio `agente` è fermo: `docker compose up -d` |
| Ogni domanda riceve "Il modello linguistico non risponde" | LM Studio è spento, o il server locale non è attivo, o il modello non è caricato |
| Una domanda riceve "La risposta sta richiedendo troppo tempo" | il turno ha superato `TEMPO_MASSIMO` (600 s): su CPU succede con la domanda combinata (limite noto, vedi "Limiti noti"); riprovare dividendola in domande più semplici |
| La risposta finisce con "Strumenti non disponibili in questo momento" | un server MCP è fermo o non risponde: vedere `docker compose ps`, poi `docker compose up -d` |
| La pagina dice "Back-end non raggiungibile" o "Database non disponibile" | vedere `docker compose ps` e i log, poi `docker compose up -d` |

Prova rapida dell'agente senza interfaccia (sistema avviato e indice pronto). Da Git Bash, WSL, macOS o Linux:

```bash
curl -s http://localhost:8000/salute
curl -s -X POST http://localhost:8000/messaggio -H "Content-Type: application/json" \
  -d '{"messaggio": "Quanti zuccheri hanno i Baiocchi?", "cronologia": []}'
```

Da Windows PowerShell (dove `curl` è un alias di `Invoke-WebRequest`):

```powershell
Invoke-RestMethod http://localhost:8000/salute
Invoke-RestMethod -Method Post -Uri http://localhost:8000/messaggio -ContentType "application/json" -TimeoutSec 660 -Body '{"messaggio": "Quanti zuccheri hanno i Baiocchi?", "cronologia": []}'
```

La risposta può richiedere alcuni minuti (vedi "Tempi indicativi" nei prerequisiti). In Windows PowerShell 5.1 le lettere accentate della risposta compaiono alterate (per esempio "piÃ¹" invece di "più"): la risposta è UTF-8, ma `Invoke-RestMethod` di quella versione la decodifica male; con PowerShell 7 (`pwsh`) o da Git Bash il testo è corretto.

## Indicizzazione dei documenti e catalogo dei prodotti

- **Linee guida** (`mcp_linee_guida/`): scaricamento dei PDF, estrazione, frammenti, embedding e indice in Qdrant avvengono da soli al build e al primo avvio; l'indice si ricostruisce da solo se cambiano corpus, frammenti o modello (impronta, decisione [0013](docs/decisioni/0013-corpus-scaricato-e-indice-persistente.md)). Comandi per lanciarli a mano e scelte (modello di embedding, dimensione dei frammenti, soglie): [`mcp_linee_guida/README.md`](mcp_linee_guida/README.md).
- **Catalogo prodotti** (`mcp_prodotti/`): 80 prodotti in 4 categorie (biscotti, cereali da colazione, snack salati, creme spalmabili), acquisiti una volta dall'export Parquet di Open Food Facts e versionati in `mcp_prodotti/data/` insieme ai dati grezzi (decisione [0004](docs/decisioni/0004-dati-versionati-e-indicizzazione-automatica.md)). Di norma non serve rifare nulla; il catalogo si rigenera senza rete dai dati grezzi:

```bash
cd mcp_prodotti
uv run python scripts/acquisisci_catalogo.py costruisci   # senza rete: data/grezzi/ -> data/catalogo.json
```

Il passo che legge l'export (`scarica`, circa 260 MiB da Hugging Face) va rieseguito solo con il consenso del responsabile: comandi, costo misurato e riproducibilità in [`mcp_prodotti/README.md`](mcp_prodotti/README.md).

## Corpus documentale

Documenti del CREA scaricati dai siti ufficiali durante il build di `mcp_linee_guida` e verificati con la loro impronta SHA-256: non sono inclusi nel repository perché riportano "Tutti i diritti sono riservati" (decisione [0013](docs/decisioni/0013-corpus-scaricato-e-indice-persistente.md)).

- *Linee guida per una sana alimentazione*, revisione 2018: documento completo, 13 direttive.
- *Dossier scientifico* delle Linee guida, edizione 2018, parti selezionate:

| Parte | Pagine |
|---|---|
| Cap. 4 Più cereali integrali e legumi | 645-706 |
| Cap. 6 I grassi alimentari | 759-856 |
| Cap. 7 Zuccheri ed edulcoranti naturali e sintetici | 857-930 |
| Cap. 8 Sale | 931-978 |
| Cap. 10 §4 Porzioni standard e frequenze di consumo | 1117-1126 |
| Cap. 12 §7 Allergie e intolleranze alimentari | 1415-1424 |
| Cap. 12 §8 L'etichettatura degli alimenti | 1425-1445 |

Criterio: le parti che riguardano la scelta di prodotti confezionati (zuccheri, grassi, sale, cereali, frequenze di consumo, etichetta, allergeni). Le Linee guida complete coprono comunque tutte le 13 direttive.

## Dati dei prodotti

I prodotti provengono da [Open Food Facts](https://world.openfoodfacts.org), base di dati aperta compilata da volontari, rilasciata con licenza [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/); i contenuti dei singoli prodotti sono sotto [Database Contents License (DbCL) 1.0](https://opendatacommons.org/licenses/dbcl/1-0/). © contributori di Open Food Facts. Il catalogo derivato (`mcp_prodotti/data/catalogo.json`) resta sotto la stessa licenza e ne riporta l'attribuzione. Poiché i dati sono inseriti da volontari, l'assistente invita sempre a verificare l'etichetta.

## Contratti tra componenti

Formati concordati tra i componenti (decisione 0008). Ogni contratto sta in un file di `docs/contratti/`.

| Contratto | Tra | File |
|---|---|---|
| Risultati di ricerca (`cerca_linee_guida`) | `mcp_linee_guida` → `agente`, `web` | [`docs/contratti/ricerca.md`](docs/contratti/ricerca.md) |
| Prodotti e allergeni (`cerca_prodotto`, `verifica_allergeni`, `confronta_prodotti`) | `mcp_prodotti` → `agente`, `web` | [`docs/contratti/prodotti.md`](docs/contratti/prodotti.md) |
| Messaggi tra interfaccia e agente | `web` ↔ `agente` | [`docs/contratti/messaggi.md`](docs/contratti/messaggi.md) |

- **Ricerca:** per ogni passaggio testo, documento, direttiva, sezione, pagina e punteggio; errori come `nessun_risultato`, `direttiva_inesistente`, `indice_non_pronto`.
- **Prodotti:** codice a barre, nome, marca, Nutri-Score e valori per 100 g; un dato mancante o dubbio è `null` ed elencato in `non_verificabili`; per gli allergeni `presente` / `tracce` / `assente` / `non verificabile` con il campo di origine.
- **Messaggi:** `POST /messaggio` con messaggio e cronologia della conversazione; la risposta contiene testo, fonti recuperate, citazioni scartate, traccia degli strumenti (argomenti, esito, durata) e `limite_raggiunto`; errori HTTP con codice leggibile. `POST /messaggio/flusso`, con la stessa richiesta, risponde in NDJSON: una riga `passo` per ogni passo del turno (fase e frase fissa scritta dal codice, per esempio "Cerco il prodotto «Oreo»") e per ultima la stessa risposta oppure una riga `errore` con lo stato e il codice di `POST /messaggio`.

## Casi di prova e valutazione

- Casi di prova di agente e strumenti, con richiesta, strumenti invocati, risposta, esito e tempi misurati con LM Studio: [`docs/agente/casi-di-prova.md`](docs/agente/casi-di-prova.md); risultati grezzi in [`docs/agente/risultati/`](docs/agente/risultati/).
- Gli stessi casi eseguiti dall'interfaccia web con tutti i servizi (11-12/12), con due chat a due turni e un server MCP fermo, confrontati con il 5/12: [`docs/agente/prove-sistema-completo.md`](docs/agente/prove-sistema-completo.md).
- Tabella riassuntiva per il rapporto, una riga per tipologia della consegna con i limiti noti collegati ai casi: [`docs/agente/tabella-casi-rapporto.md`](docs/agente/tabella-casi-rapporto.md).
- Rapporto di valutazione, con la tabella dei casi, le prove della ricerca e dell'interfaccia e i limiti noti: [`docs/valutazione/rapporto.md`](docs/valutazione/rapporto.md).
- Resoconto della parte "Applicazione" (interfaccia, back-end, database, Compose): come è stata costruita, cosa è stato provato e cosa manca, in [`docs/web/resoconto-applicazione.md`](docs/web/resoconto-applicazione.md).
- Test automatici di ogni componente, con modello, server e catalogo finti: `uv run pytest` nella cartella del componente (per `mcp_linee_guida` i test che non richiedono PDF e modello sono `uv run pytest -m "not pdf and not lento"`; vedi i README dei componenti).

## Limiti noti

In breve; dettagli, casi di prova di riferimento e soluzioni tentate in [`docs/agente/appunti-presentazione.md`](docs/agente/appunti-presentazione.md) e nel rapporto.

- **Tempi su CPU e domanda combinata:** con `google/gemma-4-e4b` senza GPU una risposta richiede da circa 1,5 a 9 minuti. Il ragionamento (thinking) del modello è attivo in ogni chiamata: circa tre quarti dei token generati sono un ragionamento che l'agente non usa. Dall'interfaccia la domanda combinata è scaduta a 600 s con 504 `tempo_scaduto` sia l'11 sia il 12/12, anche con il PC scarico: la risposta era pronta a 407 s, ma il revisore non ha finito in tempo. L'errore arriva all'utente, resta nella chat e la chat rimane utilizzabile; il corpo del 504 non porta la traccia degli strumenti. Lasciato così a ridosso della consegna per non cambiare tempi e comportamento dei casi già provati; miglioramento possibile: spegnere il ragionamento o renderlo configurabile, rieseguendo i casi ([caso 3](docs/agente/prove-sistema-completo.md#3-quesito-combinato)).
- **Regole affidate al modello:** il codice verifica che ogni citazione sia tra i passaggi recuperati nel turno, non che il passaggio dica davvero ciò che la risposta gli attribuisce; anche la scelta degli strumenti e la completezza della risposta dipendono dal modello. Le citazioni scartate dal codice (`citazioni_scartate`) sono nella risposta di `POST /messaggio`, ma la pagina non le mostra e il back-end non le salva: dall'interfaccia non si vede se il modello ne ha scritte.
- **Ricerca nelle linee guida:** la soglia di pertinenza (0,69, tarata l'11/12) ferma le domande fuori tema, ma non quelle vicine al tema senza risposta, che ricevono passaggi: l'agente li legge e dichiara l'assenza dell'informazione ([taratura](docs/mcp_linee_guida/taratura.md)). Vicino alla soglia l'esito dipende anche da come il modello formula la `query`: "alghe marine consumo" (miglior punteggio 0,6886) riceve `nessun_risultato` e l'agente dichiara che i documenti non ne parlano, mentre le Linee guida citano le alghe del gomasio (p. 106), trovate il 5/12 con "consumo di alghe marine" ([caso 4](docs/agente/prove-sistema-completo.md#4-privo-di-evidenze-alghe-marine-limite-noto)).
- **Primo avvio:** finché l'indicizzazione non è finita `cerca_linee_guida` risponde `indice_non_pronto` e l'agente dichiara l'errore senza rispondere a memoria, ma `/salute` dell'agente dà `mcp_linee_guida` raggiungibile, perché controlla che il server risponda e non che l'indice sia pronto: fa fede la riga "Ricerca pronta" nel log (vedi "Avvio").
- **Catalogo:** 80 prodotti, ricerca per sottostringa del nome; alcuni nomi sono in altre lingue e ci sono varianti dello stesso prodotto, lasciate come sono in Open Food Facts.
- **Dati di Open Food Facts** inseriti da volontari: possono essere incompleti o non aggiornati; per questo un dato mancante è "non verificabile" e si invita sempre a leggere l'etichetta.
- **Perimetro:** nessuna indicazione medica né dieta per patologie (rinvio al medico); niente autenticazione, utenti o deploy pubblico.
- **Interfaccia web:** Firefox di norma chiude dopo 300 s una richiesta senza risposta, mentre su CPU una risposta può durare quasi 10 minuti: la pagina può mostrare un errore di collegamento e la risposta compare ricaricando (provato solo in Chromium). Le porte sono solo su `127.0.0.1` e non ci sono difese contro CSRF e DNS rebinding, accettato per un prototipo locale. Elenco completo nella [specifica dell'interfaccia, sezione 16](docs/web/2026-11-30-applicazione-design.md#16-limiti-noti).

## Struttura del repository

```
agente/            agente: API, grafo LangGraph, prompt, client MCP (Emanuele Oi)
mcp_prodotti/      server MCP dei prodotti, catalogo e script di acquisizione (Emanuele Oi)
mcp_linee_guida/   server MCP delle linee guida, corpus, indicizzazione (Michele Molent)
web/               interfaccia web: front-end, back-end, test (Carlo Giacomini)
docker-compose.yml avvio dell'intero sistema; .env.example configurazione
docs/
  contratti/       formati concordati tra i componenti
  decisioni/       decisioni di progetto (indice nel README)
  agente/, mcp_prodotti/, mcp_linee_guida/, web/   specifiche, piani, prove dei componenti
  pianificazione.md  calendario fino alla consegna
consegna.md        traccia del progetto
```

Responsabilità complete e compiti trasversali (README, casi di prova, rapporto) nella decisione [0002](docs/decisioni/0002-struttura-repository-e-responsabilita.md); regole di collaborazione e revisione nelle decisioni 0006-0008 e in [`docs/guida-pull-request.md`](docs/guida-pull-request.md).

## Sviluppo dei singoli componenti

`agente/`, `mcp_prodotti/` e `mcp_linee_guida/` sono progetti Python 3.14 gestiti con [uv](https://docs.astral.sh/uv/). Dalla cartella del componente:

```bash
uv sync          # ambiente con le dipendenze bloccate in uv.lock
uv run pytest    # test; in mcp_linee_guida/ i soli test veloci: uv run pytest -m "not pdf and not lento"
```

Avvio fuori da Docker e altri comandi nei README dei componenti: fuori da Compose l'agente va avviato con gli indirizzi locali (per esempio `LMSTUDIO_URL=http://localhost:1234/v1`, `MCP_PRODOTTI_URL=http://localhost:8001/mcp`).

### Interfaccia web (`web/`)

Mentre l'agente lavora, la pagina mostra un passo alla volta, l'ultimo ricevuto, al posto di "Elaborazione in corso" (decisione [0015](docs/decisioni/0015-avanzamento-agente-a-passi.md)). Il back-end chiama `POST /messaggio/flusso`, tiene in memoria l'ultimo passo di ogni chat e lo restituisce con `GET /chat/{id}/avanzamento`, che la pagina chiede ogni secondo; i passi non si salvano nel database. L'agente finto di `web/`, che serve solo ai test, risponde anche su `POST /messaggio/flusso`: con la parola chiave "interrotto" il flusso si chiude senza risposta. Progetto e piano: [`docs/web/2026-12-15-avanzamento-design.md`](docs/web/2026-12-15-avanzamento-design.md).

Python 3.13 con `requirements.txt` (non uv: la decisione 0010 riguarda agente e `mcp_prodotti`) e, per le prove della pagina, Node.js 24.15 o successivo (o 22.22.2 della serie 22). Dalla cartella `web/`, su Windows (PowerShell):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
npm ci --prefix tests/js
.venv\Scripts\python -m pytest
```

Su Linux e macOS (comandi non ancora provati):

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
npm ci --prefix tests/js
.venv/bin/python -m pytest
```

Senza `npm ci` le prove di Markdown e pagina sono saltate. I test non usano LM Studio, la rete né il database delle chat. Le prove con PostgreSQL usano un database separato, in memoria. Su Windows (PowerShell):

```powershell
docker compose -f compose.prove.yml up -d --wait
$env:PROVE_POSTGRES = "1"
.venv\Scripts\python -m pytest
Remove-Item Env:PROVE_POSTGRES
docker compose -f compose.prove.yml down
```

Su Linux e macOS:

```bash
docker compose -f compose.prove.yml up -d --wait
PROVE_POSTGRES=1 .venv/bin/python -m pytest
docker compose -f compose.prove.yml down
```

Specifica, piano e prove dal vivo: [`docs/web/`](docs/web/2026-11-30-applicazione-design.md).
