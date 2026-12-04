# mcp_prodotti

Server MCP con gli strumenti `cerca_prodotto`, `verifica_allergeni` e `confronta_prodotti` sul catalogo locale dei prodotti. Responsabile: Emanuele Oi.

- Formato di parametri, risultati ed errori: [`docs/contratti/prodotti.md`](../docs/contratti/prodotti.md) (decisione [0009](../docs/decisioni/0009-formato-strumenti-prodotti.md)).
- Stack: Python 3.14, SDK ufficiale `mcp`, uv, pytest (decisione [0010](../docs/decisioni/0010-stack-agente-e-mcp-prodotti.md)).

> **Stato:** strumenti definitivi, che leggono il catalogo locale `data/catalogo.json`. Il catalogo non è ancora stato acquisito: finché manca, ogni strumento risponde `errore_interno` ("catalogo prodotti non disponibile"). Per provare il server in locale si può puntare `MCP_PRODOTTI_CATALOGO` al catalogo finto dei test: `MCP_PRODOTTI_CATALOGO=tests/dati/catalogo_finto.json uv run mcp-prodotti`.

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
| `scripts/acquisisci_catalogo.py` | acquisizione una tantum del catalogo da Open Food Facts (`scarica` / `costruisci`), fuori dal pacchetto del server |
| `tests/` | strumenti sul catalogo finto `tests/dati/catalogo_finto.json`, un prodotto per ogni caso (`test_strumenti.py`), tabella degli allergeni (`test_allergeni.py`), server visto da un client MCP e catalogo mancante (`test_server.py`), script di acquisizione con una finta Open Food Facts (`test_acquisizione.py`) |

## Dati

I prodotti provengono da [Open Food Facts](https://world.openfoodfacts.org), base di dati aperta compilata da volontari. I dati sono rilasciati con licenza [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/) e i contenuti dei singoli prodotti con [Database Contents License (DbCL) 1.0](https://opendatacommons.org/licenses/dbcl/1-0/): © contributori di Open Food Facts. Il catalogo derivato (`data/catalogo.json`) resta sotto la stessa licenza e ne riporta l'attribuzione nel campo `meta`. I prodotti del catalogo finto dei test sono inventati.

Il catalogo si acquisisce **una sola volta** (decisione 0004; formato, categorie e limiti in [`docs/mcp_prodotti/decisione-catalogo.md`](../docs/mcp_prodotti/decisione-catalogo.md)) e si versiona insieme alle risposte grezze, così nessuno deve rifarlo:

```bash
uv run python scripts/acquisisci_catalogo.py scarica      # RETE: al massimo 8 ricerche, una ogni 7 s (circa 1 minuto)
uv run python scripts/acquisisci_catalogo.py costruisci   # senza rete: data/grezzi/ -> data/catalogo.json
```

- **`scarica` non va rilanciato** se `data/grezzi/` è già completa: l'aula condivide lo stesso indirizzo IP e Open Food Facts blocca chi supera 10 ricerche al minuto. Si esegue solo con il consenso del responsabile e mai durante le prove degli altri gruppi. User-Agent `AssistenteSpesa/0.1 (progetto didattico)`; su 429, 5xx o errori di rete attende 60 s e ritenta al massimo due volte, poi si ferma. Rilanciato, riprende saltando le pagine già salvate.
- **`costruisci`** è deterministico: per ogni categoria tiene i primi 20 prodotti con codice e nome in ordine di popolarità, scarta i doppioni e conserva i campi grezzi di Open Food Facts senza completarli né correggerli. Si riesegue quando si vuole.
- Entrambi accettano `--dati <cartella>` (predefinita `data/`). I test dello script usano una finta Open Food Facts e un orologio finto: nessuna rete e nessuna attesa reale.
