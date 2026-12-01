# mcp_linee_guida

Server MCP con lo strumento `cerca_linee_guida` sulle *Linee guida per una sana alimentazione* (CREA, 2018) e su capitoli scelti del Dossier scientifico. Responsabile: Michele Molent.

- Formato di parametri, risultati ed errori: [`docs/contratti/ricerca.md`](../docs/contratti/ricerca.md) (decisione [0012](../docs/decisioni/0012-formato-ricerca-linee-guida.md)).
- Corpus, scaricamento e indice persistente: decisione [0013](../docs/decisioni/0013-corpus-scaricato-e-indice-persistente.md).
- Specifica e piano: [`docs/mcp_linee_guida/`](../docs/mcp_linee_guida/).
- Stack: Python 3.14, SDK ufficiale `mcp`, uv, pytest (decisione [0010](../docs/decisioni/0010-stack-agente-e-mcp-prodotti.md)).

> **Stato: scheletro provvisorio (fase 1 del piano).** Lo strumento rispetta già il contratto: validazione dei parametri, filtro per direttiva, soglia di pertinenza, margine relativo e tutti i codici di errore sono quelli definitivi. I passaggi però sono **quattro testi finti** ([`motore_fisso.py`](src/mcp_linee_guida/motore_fisso.py)), riconoscibili dall'inizio `[PASSAGGIO DI PROVA]`, con un punteggio fittizio (frazione delle parole della query presenti nel testo). Non vanno citati come contenuto delle Linee guida. Le parti da sostituire sono segnate `PROVVISORIO` nel codice; Qdrant non è ancora usato.

## Collegamento

| | |
|---|---|
| Trasporto | MCP streamable HTTP |
| Indirizzo nel container | `http://mcp_linee_guida:8002/mcp` (nome del servizio in Docker Compose) |
| Variabili d'ambiente | `MCP_LINEE_GUIDA_HOST` (predefinito `127.0.0.1`; nell'immagine `0.0.0.0`), `MCP_LINEE_GUIDA_PORT` (predefinito `8002`), `SOGLIA_ASSOLUTA` (provvisorio `0.3`), `MARGINE_RELATIVO` (provvisorio `0.10`) |
| Volumi | nessuno nello scheletro; dalla fase 3 l'indice sta nel volume di Qdrant |

Scelte del server (le stesse di `mcp_prodotti`):

- **Senza sessione** (`stateless_http`): ogni richiesta è indipendente; se il container si riavvia l'agente non resta con una sessione scaduta.
- **Risposte JSON** (`json_response`) invece di uno stream SSE: lo strumento non manda aggiornamenti intermedi e le risposte si leggono anche con `curl`.
- **Errori del contratto nel JSON, non come errore MCP**: `isError` resta `false` e il risultato contiene `{"esito": "errore", ...}`, così il modello riceve codice e messaggio intatti. Un'eccezione imprevista diventa `errore_interno`.
- **Regola di ricerca separata dal motore** ([`ricerca.py`](src/mcp_linee_guida/ricerca.py)): validazione, soglia assoluta e margine dal miglior punteggio (specifica §3.5) non dipendono da dove arrivano i candidati. Nello scheletro li fornisce il motore fisso, dalla fase 3 Qdrant: la regola resta la stessa e i suoi test restano validi.
- **Soglie lette dall'ambiente a ogni chiamata**: si possono cambiare senza ricostruire l'immagine né reindicizzare. I valori provvisori `0.3` e `0.10` valgono solo per il punteggio fittizio; quelli veri vengono dalla taratura (fase 4).
- Nell'SDK `mcp` 2.x la classe `FastMCP` si chiama `MCPServer`: è la stessa libreria scelta nella 0010.

## Comandi

Dalla cartella `mcp_linee_guida/`, con [uv](https://docs.astral.sh/uv/) installato (scarica da sé Python 3.14):

```bash
uv sync                   # crea l'ambiente con le dipendenze bloccate in uv.lock
uv run pytest             # test (nessuna rete: client MCP in memoria)
uv run mcp-linee-guida    # avvia il server su http://127.0.0.1:8002/mcp
```

Con Docker:

```bash
docker build -t mcp_linee_guida .
docker run --rm -p 8002:8002 mcp_linee_guida
```

Prova rapida con `curl` (server avviato):

```bash
curl -s -X POST http://localhost:8002/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cerca_linee_guida","arguments":{"query":"zuccheri"}}}'
```

Con `"arguments":{"query":"tiramisu"}` si ottiene `nessun_risultato`, con `"direttiva":"dolci"` l'errore `direttiva_inesistente`. Su Windows (Git Bash) le lettere accentate passate a `curl -d` possono arrivare corrotte: in quel caso scrivere il JSON in un file UTF-8 e usare `--data-binary @file.json`.

## Struttura

| File | Contenuto |
|---|---|
| `src/mcp_linee_guida/server.py` | registrazione dello strumento MCP (descrizione con le 13 direttive, parametri tipizzati), soglie dall'ambiente, avvio HTTP |
| `src/mcp_linee_guida/ricerca.py` | logica senza MCP: validazione, soglia, margine, forma del risultato, errori; interfacce `Motore`, `Candidato`, `Soglie` |
| `src/mcp_linee_guida/direttive.py` | identificatori e titoli delle 13 direttive, nomi dei due documenti (valori del contratto) |
| `src/mcp_linee_guida/risposte.py` | struttura comune `esito` / `dati` / `errore` |
| `src/mcp_linee_guida/motore_fisso.py` | PROVVISORIO: quattro passaggi finti |
| `tests/` | regola di ricerca (`test_ricerca.py`), direttive confrontate con le tabelle del contratto (`test_direttive.py`), server visto da un client MCP (`test_server.py`) |

## Prossimi passi

Dal [piano](../docs/mcp_linee_guida/piano.md): scaricamento dei PDF con verifica SHA-256, estrazione e chunking (fase 2); embedding EmbeddingGemma 2, Qdrant e indicizzazione automatica al primo avvio (fase 3); taratura di dimensione dei frammenti e soglie (fase 4).
