# mcp_prodotti

Server MCP con gli strumenti `cerca_prodotto`, `verifica_allergeni` e `confronta_prodotti` sul catalogo locale dei prodotti. Responsabile: Emanuele Oi.

- Formato di parametri, risultati ed errori: [`docs/contratti/prodotti.md`](../docs/contratti/prodotti.md) (decisione [0009](../docs/decisioni/0009-formato-strumenti-prodotti.md)).
- Stack: Python 3.14, SDK ufficiale `mcp`, uv, pytest (decisione [0010](../docs/decisioni/0010-stack-agente-e-mcp-prodotti.md)).

> **Stato:** strumenti definitivi sul catalogo locale `data/catalogo.json`: **80 prodotti** reali di Open Food Facts, 20 per categoria (biscotti, cereali da colazione, snack salati, creme spalmabili), acquisiti il 5/12/2026 dall'export Parquet (vedi "Dati"). Il catalogo è versionato ed è copiato nell'immagine Docker. Se manca o non è valido, ogni strumento risponde `errore_interno` ("catalogo prodotti non disponibile"). Per provare il server con il catalogo finto dei test: `MCP_PRODOTTI_CATALOGO=tests/dati/catalogo_finto.json uv run mcp-prodotti`.

## Strumenti

Riepilogo per il requisito 1.1.3 della consegna; i dettagli (esempi di risultato completi, campi, codici) sono nel contratto [`prodotti.md`](../docs/contratti/prodotti.md). Ogni risultato ha la forma `{"esito": "ok", "dati": {...}}` con il campo fisso `avviso` ("verificare sempre l'etichetta") oppure `{"esito": "errore", "errore": {"codice", "messaggio", "dettagli"}}`; per tutti gli strumenti vale anche `errore_interno` (catalogo non leggibile o errore imprevisto).

| Strumento | Cosa fa | Parametri | Risultato | Errori |
|---|---|---|---|---|
| `cerca_prodotto` | cerca nel catalogo locale per nome (anche nella marca, senza distinzione di maiuscole) o per codice a barre esatto | `nome` **oppure** `codice_a_barre` (testo, uno solo dei due); `categoria` facoltativa | fino a 5 prodotti con codice a barre, nome, marca, Nutri-Score, valori per 100 g (energia, grassi, zuccheri, sale, proteine) ed elenco `non_verificabili` | `parametri_non_validi`, `nessun_prodotto`, `troppe_corrispondenze` (più di 5, con `totale` e fino a 5 `esempi`) |
| `verifica_allergeni` | esito deterministico per ciascun allergene dichiarato dall'utente | `codice_a_barre` (testo); `allergeni` (elenco di testi, almeno uno, come li scrive l'utente) | per ogni allergene: `presente` / `tracce` / `assente` / `non verificabile`, con il campo del prodotto da cui deriva (e il motivo se non verificabile) | `parametri_non_validi`, `prodotto_inesistente` |
| `confronta_prodotti` (facoltativo) | tabella dei valori per 100 g calcolata dal codice | `codici_a_barre` (elenco di 2-5 testi, senza duplicati) | valori per prodotto e, per ogni riga, il `migliore`; i valori non verificabili sono segnalati, non omessi | `parametri_non_validi`, `prodotto_inesistente` (con `codici_mancanti`) |

## Regole applicate dal codice

Tutto è deterministico, senza modello (contratto [`prodotti.md`](../docs/contratti/prodotti.md), decisione 0009). Il catalogo conserva i campi grezzi di Open Food Facts; le regole si applicano a ogni richiesta, così ogni `campo` citato negli esiti esiste davvero nel file.

- **Nome e marca:** `product_name_it`, altrimenti `product_name`; marca = la prima di `brands`, `null` se il campo è vuoto o assente.
- **Valori per 100 g:** solo numeri veri (un testo come `"6.5"` non viene convertito). Un valore è `null`, e compare in `non_verificabili`, se manca, è negativo, supera 100 g (grassi, zuccheri, sale, proteine) o 900 kcal, oppure se kcal e kJ, entrambi presenti, differiscono di oltre il 10% rispetto a 1 kcal = 4,184 kJ (in quel caso entrambi). Un valore mancante non rende dubbio l'altro. I bordi (esattamente 100 g, 900 kcal, 10%) sono ammessi.
- **Nutri-Score:** lettera da `a` a `e`; `unknown`, `not-applicable`, assente → `null`.
- **Allergeni:** tabella dei 14 allergeni UE con i sinonimi in [`allergeni.py`](src/mcp_prodotti/allergeni.py); un nome non in tabella (per esempio "lattosio") è `non verificabile`. Esito in quest'ordine: tag in `allergens_tags` → `presente`; tag in `traces_tags` → `tracce`; ingredienti non compilati → `non verificabile`; uno dei due campi dei tag mancante o non valido → `non verificabile` (non si può escludere nulla); altrimenti → `assente`.
- **Confronto:** `migliore` = lettera più vicina ad `a` per il Nutri-Score e valore più basso per energia, grassi, zuccheri e sale, con i pari merito nell'ordine richiesto; `null` per le proteine e per ogni riga con un valore non verificabile.

## Collegamento

| | |
|---|---|
| Trasporto | MCP streamable HTTP |
| Indirizzo nel container | `http://<servizio>:8001/mcp` |
| Variabili d'ambiente | `MCP_PRODOTTI_HOST` (predefinito `127.0.0.1`; nell'immagine `0.0.0.0`), `MCP_PRODOTTI_PORT` (predefinito `8001`), `MCP_PRODOTTI_CATALOGO` (predefinito `mcp_prodotti/data/catalogo.json`) |
| Volumi | nessuno: il catalogo è versionato nel repository (decisione 0004) |

Scelte del server:

- **Senza sessione** (`stateless_http`): ogni richiesta è indipendente; se il container si riavvia l'agente non resta con una sessione scaduta.
- **Risposte JSON** (`json_response`) invece di uno stream SSE: gli strumenti non mandano aggiornamenti intermedi e le risposte si leggono anche con `curl`.
- **Errori del contratto nel JSON, non come errore MCP**: `isError` resta `false` e il risultato contiene `{"esito": "errore", ...}`, così il modello riceve codice e messaggio intatti. Un catalogo mancante o non valido e un'eccezione imprevista diventano `errore_interno`: il server non cade.
- **Catalogo letto alla prima richiesta** e tenuto in memoria; se manca, viene cercato di nuovo alla richiesta successiva.
- Nell'SDK `mcp` 2.x la classe `FastMCP` si chiama `MCPServer`: è la stessa libreria scelta nella 0010.

## Comandi

Dalla cartella `mcp_prodotti/`, con [uv](https://docs.astral.sh/uv/) installato (scarica da sé Python 3.14):

```bash
uv sync                 # crea l'ambiente con le dipendenze bloccate in uv.lock
uv run pytest           # test (nessuna rete: catalogo finto in tests/dati/, client MCP in memoria)
uv run mcp-prodotti     # avvia il server su http://127.0.0.1:8001/mcp
```

Con Docker:

```bash
docker build -t mcp_prodotti .
docker run --rm -p 8001:8001 mcp_prodotti
```

Prova rapida con `curl` (server avviato):

```bash
curl -s -X POST http://localhost:8001/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cerca_prodotto","arguments":{"nome":"frollini"}}}'
```

## Struttura

| File | Contenuto |
|---|---|
| `src/mcp_prodotti/server.py` | registrazione degli strumenti MCP (descrizioni, parametri tipizzati), avvio HTTP |
| `src/mcp_prodotti/strumenti.py` | logica degli strumenti senza MCP: validazione, ricerca, confronto, errori |
| `src/mcp_prodotti/catalogo.py` | lettura di `data/catalogo.json` (o di `MCP_PRODOTTI_CATALOGO`) |
| `src/mcp_prodotti/regole.py` | dal prodotto grezzo di Open Food Facts al prodotto del contratto: nome, marca, Nutri-Score, plausibilità dei valori |
| `src/mcp_prodotti/allergeni.py` | tabella dei 14 allergeni con i sinonimi e regola dell'esito |
| `src/mcp_prodotti/risposte.py` | struttura comune `esito` / `dati` / `errore` e avviso sull'etichetta |
| `scripts/acquisisci_catalogo.py` | acquisizione una tantum del catalogo dall'export Parquet di Open Food Facts (`scarica` / `costruisci`), fuori dal pacchetto del server |
| `tests/` | strumenti sul catalogo finto `tests/dati/catalogo_finto.json`, un prodotto per ogni caso (`test_strumenti.py`), tabella degli allergeni (`test_allergeni.py`), server visto da un client MCP e catalogo mancante (`test_server.py`), script di acquisizione su un piccolo Parquet finto, senza rete (`test_acquisizione.py`) |

## Dati

I prodotti provengono da [Open Food Facts](https://world.openfoodfacts.org), base di dati aperta compilata da volontari. I dati sono rilasciati con licenza [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/) e i contenuti dei singoli prodotti con [Database Contents License (DbCL) 1.0](https://opendatacommons.org/licenses/dbcl/1-0/): © contributori di Open Food Facts. Il catalogo derivato (`data/catalogo.json`) resta sotto la stessa licenza e ne riporta l'attribuzione nel campo `meta`. I prodotti del catalogo finto dei test sono inventati.

### Fonte: l'export Parquet di Open Food Facts

Dal 2/12/2026 Open Food Facts risponde 503 a tutte le ricerche degli utenti anonimi, quindi il catalogo non viene dall'API ma dall'**export ufficiale in Parquet** pubblicato da Open Food Facts su Hugging Face ([`openfoodfacts/product-database`](https://huggingface.co/datasets/openfoodfacts/product-database), file `food.parquet`, 7,2 GB, 4,8 milioni di prodotti, aggiornato ogni giorno). Lo script lo legge con [DuckDB](https://duckdb.org) via HTTP **senza scaricarlo**: chiede solo le colonne e i blocchi che servono. Nessuna richiesta all'API di Open Food Facts. Decisioni: [`decisione-catalogo.md`](../docs/mcp_prodotti/decisione-catalogo.md) (formato, categorie, contenuto) e [`decisione-catalogo-parquet.md`](../docs/mcp_prodotti/decisione-catalogo-parquet.md) (acquisizione dal Parquet, con l'esito delle prove).

### Comandi

Il catalogo si acquisisce **una sola volta** (decisione 0004) e si versiona insieme ai dati grezzi, così nessuno deve rifarlo. DuckDB serve solo allo script e ai test: sta nel gruppo `dev` di `pyproject.toml` (installato da `uv sync`, assente dall'immagine).

```bash
uv run python scripts/acquisisci_catalogo.py scarica      # RETE (Hugging Face): circa 260 MiB, meno di 10 minuti
uv run python scripts/acquisisci_catalogo.py costruisci   # senza rete: data/grezzi/ -> data/catalogo.json
```

- **`scarica`** fissa la versione del dataset (commit salvato in `data/grezzi/acquisizione.json`), poi legge in due passi: le colonne di selezione di tutto il file per scegliere i 30 candidati più popolari per categoria tra i prodotti venduti in Italia (`grezzi/candidati.json`), e le righe dei soli candidati (`grezzi/<categoria>.json`, nella forma del Parquet). Rilanciato, riprende con lo stesso commit saltando i file già salvati; su un errore di rete attende 60 s e ritenta al massimo due volte. Si esegue solo con il consenso del responsabile e **non va rilanciato** se `data/grezzi/` è completa.
- **Impostazioni di DuckDB** (in `IMPOSTAZIONI_DUCKDB`): con i valori predefiniti DuckDB unisce e allarga le letture remote e scarica molto più delle colonne chieste (prova del 5/12 su `beauty.parquet`: oltre 50 MiB per 1,5 MiB di colonne). Per questo sono disattivati il prefetching e la cache dei file remoti, ed è attiva la cache dei metadati: i soli metadati di `food.parquet` sono 103 MiB e con una connessione per tutta l'esecuzione si scaricano una volta.
- **Passo 2 per posizione, non per codice:** il file non risulta ordinato per codice, quindi un filtro `code IN (...)` non permette a DuckDB di saltare blocchi e lo costringe a leggere tutte le colonne di tutto il file (prova del 5/12, interrotta). Il passo 1 salva perciò la posizione di ogni candidato (`file_row_number`) e il passo 2 legge solo quelle righe: DuckDB salta i blocchi che non le contengono.
- **`costruisci`** è deterministico: riporta le righe nella forma dell'API (nome `main` → `product_name`, `it` → `product_name_it`; per i nutrienti il valore `100g`, già normalizzato da Open Food Facts), tiene per ogni categoria i primi 20 prodotti con codice e nome in ordine di popolarità, scarta i doppioni e non completa né corregge nulla. Si riesegue quando si vuole.
- **Costo misurato** (5/12, log HTTP di DuckDB): passo 1 in 345 s, 209,5 MiB (103 di metadati + circa 107 di colonne), memoria massima 1,2 GB; ripresa con il passo 2 in circa 160 s, 183,7 MiB (103 di metadati, poi posizioni dei candidati dalla colonna `code` e righe dei 120 candidati), memoria massima 1,1 GB. Nessun errore HTTP. Un `scarica` da zero, con il passo 1 che salva già le posizioni, dovrebbe quindi costare circa 260 MiB (stima: le posizioni non vanno cercate a parte).
- **Riproducibilità:** `data/grezzi/` e `data/catalogo.json` sono versionati; `costruisci` rigenera lo stesso catalogo senza rete, e `scarica` rilanciato da zero con il commit salvato rilegge gli stessi dati.
- Entrambi accettano `--dati <cartella>` (predefinita `data/`). I test dello script usano un piccolo Parquet finto scritto in locale con DuckDB, un server HTTP locale e un orologio finto: nessuna rete e nessuna attesa reale.
