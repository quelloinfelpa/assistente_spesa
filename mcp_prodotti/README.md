# mcp_prodotti

Server MCP con gli strumenti `cerca_prodotto`, `verifica_allergeni` e `confronta_prodotti` sul catalogo locale dei prodotti. Responsabile: Emanuele Oi.

- Formato di parametri, risultati ed errori: [`docs/contratti/prodotti.md`](../docs/contratti/prodotti.md) (decisione [0009](../docs/decisioni/0009-formato-strumenti-prodotti.md)).
- Stack: Python 3.14, SDK ufficiale `mcp`, uv, pytest (decisione [0010](../docs/decisioni/0010-stack-agente-e-mcp-prodotti.md)).

> **Stato: scheletro provvisorio.** Gli strumenti rispettano già il formato del contratto e validano i parametri, ma leggono un catalogo fisso di due prodotti finti ([`catalogo_fisso.py`](src/mcp_prodotti/catalogo_fisso.py)). `verifica_allergeni` risponde sempre `non verificabile` e la colonna `migliore` di `confronta_prodotti` è copiata dall'esempio del contratto. Le parti da sostituire sono segnate `PROVVISORIO` nel codice.

## Collegamento

| | |
|---|---|
| Trasporto | MCP streamable HTTP |
| Indirizzo nel container | `http://<servizio>:8001/mcp` |
| Variabili d'ambiente | `MCP_PRODOTTI_HOST` (predefinito `127.0.0.1`; nell'immagine `0.0.0.0`), `MCP_PRODOTTI_PORT` (predefinito `8001`) |
| Volumi | nessuno: il catalogo è versionato nel repository (decisione 0004) |

Scelte del server:

- **Senza sessione** (`stateless_http`): ogni richiesta è indipendente; se il container si riavvia l'agente non resta con una sessione scaduta.
- **Risposte JSON** (`json_response`) invece di uno stream SSE: gli strumenti non mandano aggiornamenti intermedi e le risposte si leggono anche con `curl`.
- **Errori del contratto nel JSON, non come errore MCP**: `isError` resta `false` e il risultato contiene `{"esito": "errore", ...}`, così il modello riceve codice e messaggio intatti. Un'eccezione imprevista diventa `errore_interno`.
- Nell'SDK `mcp` 2.x la classe `FastMCP` si chiama `MCPServer`: è la stessa libreria scelta nella 0010.

## Comandi

Dalla cartella `mcp_prodotti/`, con [uv](https://docs.astral.sh/uv/) installato (scarica da sé Python 3.14):

```bash
uv sync                 # crea l'ambiente con le dipendenze bloccate in uv.lock
uv run pytest           # test (nessuna rete: client MCP in memoria)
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
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cerca_prodotto","arguments":{"nome":"biscotti"}}}'
```

## Struttura

| File | Contenuto |
|---|---|
| `src/mcp_prodotti/server.py` | registrazione degli strumenti MCP (descrizioni, parametri tipizzati), avvio HTTP |
| `src/mcp_prodotti/strumenti.py` | logica degli strumenti senza MCP: validazione, ricerca, errori |
| `src/mcp_prodotti/risposte.py` | struttura comune `esito` / `dati` / `errore` e avviso sull'etichetta |
| `src/mcp_prodotti/catalogo_fisso.py` | PROVVISORIO: due prodotti finti |
| `tests/` | formato del contratto (`test_strumenti.py`) e server visto da un client MCP (`test_server.py`) |

## Dati

Il catalogo definitivo sarà acquisito una sola volta da [Open Food Facts](https://world.openfoodfacts.org) e salvato in `data/` (decisione 0004); i dati di Open Food Facts sono rilasciati con licenza [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). I due prodotti dello scheletro sono inventati.
