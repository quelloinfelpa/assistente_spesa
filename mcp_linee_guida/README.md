# mcp_linee_guida

Server MCP con lo strumento `cerca_linee_guida` sulle *Linee guida per una sana alimentazione* (CREA, 2018) e su capitoli scelti del Dossier scientifico. Responsabile: Michele Molent.

- Formato di parametri, risultati ed errori: [`docs/contratti/ricerca.md`](../docs/contratti/ricerca.md) (decisione [0012](../docs/decisioni/0012-formato-ricerca-linee-guida.md)).
- Corpus, scaricamento e indice persistente: decisione [0013](../docs/decisioni/0013-corpus-scaricato-e-indice-persistente.md).
- Specifica e piano: [`docs/mcp_linee_guida/`](../docs/mcp_linee_guida/).
- Stack: Python 3.14, SDK ufficiale `mcp`, uv, pytest (decisione [0010](../docs/decisioni/0010-stack-agente-e-mcp-prodotti.md)).

> **Stato: fase 2 del piano.** Lo strumento rispetta già il contratto (validazione, filtro per direttiva, soglia, margine e codici di errore definitivi), ma il server risponde ancora con **quattro passaggi finti** ([`motore_fisso.py`](src/mcp_linee_guida/motore_fisso.py)), riconoscibili dall'inizio `[PASSAGGIO DI PROVA]`, da non citare. Scaricamento, estrazione e chunking del corpus vero sono pronti e provati; embedding, Qdrant e indicizzazione automatica arrivano con la fase 3. Le parti da sostituire sono segnate `PROVVISORIO` nel codice.

## Corpus

*Linee guida per una sana alimentazione*, revisione 2018 (CREA): documento completo, dalla Presentazione (p. 11) all'ultima pagina di testo (p. 229).

*Dossier scientifico*, edizione 2018 (CREA), capitoli e sezioni scelti per il tema dell'assistente (decisione 0013):

| Parte del Dossier | Pagine | Direttiva |
|---|---|---|
| Cap. 4 Più cereali integrali e legumi | 645-706 | `cereali_legumi` |
| Cap. 6 I grassi alimentari | 759-856 | `grassi` |
| Cap. 7 Zuccheri ed edulcoranti naturali e sintetici | 857-930 | `zuccheri` |
| Cap. 8 Sale | 931-978 | `sale` |
| Cap. 10 §4 Porzioni standard e frequenze di consumo | 1117-1126 | `varieta` |
| Cap. 12 §7 Allergie e intolleranze alimentari | 1416-1424 | `sicurezza` |
| Cap. 12 §8 L'etichettatura degli alimenti | 1425-1444 | `sicurezza` |

Indirizzi, impronte SHA-256 e confini sono in [`corpus.toml`](corpus.toml). Le pagine 1415 e 1445, comprese negli intervalli della 0013, si escludono con i titoli di inizio e fine: la §7 inizia a pagina 1416, la §9 all'inizio della 1445. Non si indicizzano bibliografie, sommari, abbreviazioni e sitografie. I PDF non sono nel repository (diritti riservati): li scarica `mcp-linee-guida-scarica` in `dati/` e ne verifica l'impronta.

## Collegamento

| | |
|---|---|
| Trasporto | MCP streamable HTTP |
| Indirizzo nel container | `http://mcp_linee_guida:8002/mcp` (nome del servizio in Docker Compose) |
| Variabili d'ambiente | `MCP_LINEE_GUIDA_HOST` (predefinito `127.0.0.1`; nell'immagine `0.0.0.0`), `MCP_LINEE_GUIDA_PORT` (predefinito `8002`), `SOGLIA_ASSOLUTA` (provvisorio `0.3`), `MARGINE_RELATIVO` (provvisorio `0.10`) |
| Volumi | nessuno per ora; dalla fase 3 l'indice sta nel volume di Qdrant |
| Altre variabili | `CARTELLA_PDF` (predefinito `dati/` nella cartella del componente), `DIMENSIONE_FRAMMENTO` (provvisorio `400`), `QDRANT_URL` (dalla fase 3) |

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
uv sync                          # crea l'ambiente con le dipendenze bloccate in uv.lock
uv run mcp-linee-guida-scarica   # scarica i due PDF in dati/ (~30 MB) e ne verifica l'impronta; una volta sola
uv run pytest -m "not pdf"       # test veloci (~1 s, nessuna rete)
uv run pytest                    # tutti i test: con i PDF in dati/ anche quelli sulle pagine vere (~3 min)
uv run mcp-linee-guida           # avvia il server su http://127.0.0.1:8002/mcp
```

Controlli a mano dell'estrazione e del chunking (con i PDF scaricati), per il confronto a vista con il PDF:

```bash
uv run python -m mcp_linee_guida.estrai --pagine lg:184 dossier:863   # blocchi di alcune pagine del file PDF, con sezione e pagina
uv run python -m mcp_linee_guida.frammenta --statistiche               # numero e lunghezza dei frammenti, 5 esempi (~3 min)
```

L'estrazione completa dura ~2,5 minuti, quasi tutti spesi a cercare le tabelle: `find_tables()` di PyMuPDF 2.x usa un piccolo modello di analisi del layout incluso nel pacchetto (specifica §3.1). Lo scaricamento è pensato per il build dell'immagine (fase 3) e non va ripetuto senza motivo.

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
| `src/mcp_linee_guida/configurazione.py` | `corpus.toml` e variabili d'ambiente |
| `src/mcp_linee_guida/scarica.py` | scaricamento dei PDF con verifica SHA-256, su file temporaneo, con indirizzo di riserva |
| `src/mcp_linee_guida/estrai.py` | PyMuPDF: blocchi (paragrafo, voce di elenco, tabella) con direttiva, percorso della sezione e pagina; regole tipografiche nella specifica §3.1 |
| `src/mcp_linee_guida/frammenta.py` | chunking dentro la sezione con sovrapposizione, elenchi e tabelle (specifica §3.3); testo per l'embedding con il prefisso `title: … \| text: …` |
| `corpus.toml` | documenti, indirizzi, impronte, pagine e parti del Dossier |
| `tests/` | regola di ricerca, direttive contro il contratto, server con client MCP, configurazione, scaricamento senza rete, estrazione (funzioni e pagine vere, marcati `pdf`), chunking |

## Prossimi passi

Dal [piano](../docs/mcp_linee_guida/piano.md): embedding EmbeddingGemma 2, Qdrant, impronta e indicizzazione automatica al primo avvio, Dockerfile che scarica PDF e modello durante il build (fase 3); taratura di dimensione dei frammenti e soglie (fase 4).

Limiti noti finora: immagine di ~1,2 GB già senza modello di embedding (PyMuPDF porta con sé onnxruntime e numpy); limiti dell'estrazione elencati nella specifica §3.1 ("Regole verificate sui PDF nella fase 2").
