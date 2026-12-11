# mcp_linee_guida

Server MCP con lo strumento `cerca_linee_guida` sulle *Linee guida per una sana alimentazione* (CREA, 2018) e su capitoli scelti del Dossier scientifico. Responsabile: Michele Molent.

- Formato di parametri, risultati ed errori: [`docs/contratti/ricerca.md`](../docs/contratti/ricerca.md) (decisione [0012](../docs/decisioni/0012-formato-ricerca-linee-guida.md)).
- Corpus, scaricamento e indice persistente: decisione [0013](../docs/decisioni/0013-corpus-scaricato-e-indice-persistente.md).
- Specifica e piano: [`docs/mcp_linee_guida/`](../docs/mcp_linee_guida/).
- Stack: Python 3.14, SDK ufficiale `mcp`, uv, pytest (decisione [0010](../docs/decisioni/0010-stack-agente-e-mcp-prodotti.md)).

> **Stato: fase 4 del piano (taratura).** Il server cerca nel corpus vero: PDF scaricati durante il build, testo estratto e diviso in frammenti da circa 400 token, vettori di EmbeddingGemma 2 in Qdrant. Al primo avvio indicizza da solo (intanto risponde `indice_non_pronto`); ai riavvii successivi riusa l'indice. Soglia (0,69) e margine (0,05) vengono dalla taratura dell'11/12: [`taratura.md`](../docs/mcp_linee_guida/taratura.md), criterio nella specifica §3.5.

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
| Variabili d'ambiente | `MCP_LINEE_GUIDA_HOST` (predefinito `127.0.0.1`; nell'immagine `0.0.0.0`), `MCP_LINEE_GUIDA_PORT` (predefinito `8002`), `SOGLIA_ASSOLUTA` (predefinito `0.69`), `MARGINE_RELATIVO` (predefinito `0.05`), `DIMENSIONE_FRAMMENTO` (predefinito `400`, cambia l'impronta) |
| Dipende da | Qdrant (`QDRANT_URL`, predefinito `http://qdrant:6333`), immagine `qdrant/qdrant:v1.20.3` con un volume con nome su `/qdrant/storage`: l'indice sopravvive ai riavvii (decisione 0013) |
| Altre variabili | `CARTELLA_PDF` (predefinito `dati/` nella cartella del componente), `DIMENSIONE_FRAMMENTO` (provvisorio `400`; cambiarlo fa reindicizzare), `HF_HUB_OFFLINE` (`1` nell'immagine: il modello è già dentro) |

Scelte del server (le stesse di `mcp_prodotti`):

- **Senza sessione** (`stateless_http`): ogni richiesta è indipendente; se il container si riavvia l'agente non resta con una sessione scaduta.
- **Risposte JSON** (`json_response`) invece di uno stream SSE: lo strumento non manda aggiornamenti intermedi e le risposte si leggono anche con `curl`.
- **Errori del contratto nel JSON, non come errore MCP**: `isError` resta `false` e il risultato contiene `{"esito": "errore", ...}`, così il modello riceve codice e messaggio intatti. Un'eccezione imprevista diventa `errore_interno`.
- **Regola di ricerca separata dal motore** ([`ricerca.py`](src/mcp_linee_guida/ricerca.py)): validazione, soglia assoluta e margine dal miglior punteggio (specifica §3.5) non dipendono da dove arrivano i candidati. Nel server li fornisce Qdrant, nei test un motore con passaggi fissi: la regola si prova una volta sola.
- **Soglie lette dall'ambiente a ogni chiamata**: si possono cambiare senza ricostruire l'immagine né reindicizzare.
- **Soglia a metà tra fuori tema e risposte** (specifica §3.5): le domande fuori tema prendono al massimo 0,64, quelle con risposta almeno 0,735, e la soglia sta a metà (0,69). Serve a fermare le domande che non c'entrano. Le domande vicine al tema senza risposta hanno punteggi simili a quelle con risposta: le riconosce l'agente leggendo i passaggi.
- **Direttiva anche come numero:** `"7"` vale `sale` (il modello lo faceva leggendo la numerazione, Issue #44); lo schema dei parametri elenca comunque gli identificatori in un `enum`.
- Nell'SDK `mcp` 2.x la classe `FastMCP` si chiama `MCPServer`: è la stessa libreria scelta nella 0010.

## Indice e avvio

- **Modello:** `google/embeddinggemma-2` con revisione fissata, solo la parte testuale (271 M parametri), float32 su CPU, vettori da 768 normalizzati, prefissi `task: search result | query: ` e `title: … | text: …` (specifica §3.2).
- **Impronta:** SHA-256 di impronte dei PDF, intervalli di pagine, parametri di chunking, modello (nome, revisione, dimensioni) e codice di `estrai.py` e `frammenta.py`. Se cambia, l'indice si ricostruisce da solo al riavvio; soglia e margine non ne fanno parte (specifica §3.4).
- **Completamento:** ogni indicizzazione scrive in una collezione nuova `linee_guida_<impronta>_<suffisso>`; l'alias `linee_guida`, su cui si cerca, si sposta solo a lavoro finito. Un'indicizzazione interrotta non è mai quella in uso; le collezioni vecchie si cancellano.
- **Avvio:** il server risponde subito; un thread carica il modello, si collega a Qdrant, confronta l'impronta e se serve indicizza. Qdrant irraggiungibile: `indice_non_pronto` per 120 s, poi `errore_interno`, con tentativi ogni 5 s finché non torna.
- **Reindicizzare a mano:** `docker compose exec mcp_linee_guida mcp-linee-guida-indicizza --forza` (la collezione in uso risponde finché la nuova non è pronta), oppure cancellare il volume di Qdrant.
- **Tempi misurati** (portatile di sviluppo, Docker Desktop): build dell'immagine ~4 minuti (dipendenze, modello 1 minuto, PDF); **primo avvio ~21 minuti** (estrazione ~1,5 minuti, poi 1210 frammenti a circa 1 s l'uno su CPU), con `indice_non_pronto` nel frattempo; **riavvio ~10 s** (caricamento del modello, nessuna reindicizzazione).

## Comandi

Dalla cartella `mcp_linee_guida/`, con [uv](https://docs.astral.sh/uv/) installato (scarica da sé Python 3.14):

```bash
uv sync                          # crea l'ambiente con le dipendenze bloccate in uv.lock
uv run mcp-linee-guida-scarica           # scarica i due PDF in dati/ (~30 MB) e ne verifica l'impronta; una volta sola
uv run mcp-linee-guida-scarica-modello   # scarica il modello di embedding (~1,5 GB) nella cache di Hugging Face; una volta sola
uv run pytest -m "not pdf and not lento" # test veloci (~2 s, nessuna rete, nessun modello)
uv run pytest                            # tutti: con PDF e modello presenti anche pagine vere e modello vero (~3 min)
uv run python valutazione/valuta.py      # taratura: con Qdrant su localhost:6333 e l'indice pronto, ~4 min; riscrive docs/mcp_linee_guida/taratura.md
```

La taratura interroga l'indice già costruito (`QDRANT_URL`, predefinito `http://localhost:6333`) con le domande di [`valutazione/domande.jsonl`](valutazione/domande.jsonl): per ognuna la sezione attesa, o nessuna se la domanda non ha risposta nei documenti. Una sezione attesa che non esiste nell'indice ferma lo script con l'elenco degli errori.

Avvio locale senza Docker, con Qdrant in un container:

```bash
docker run -d --name qdrant -p 6333:6333 -v qdrant-dati:/qdrant/storage qdrant/qdrant:v1.20.3
QDRANT_URL=http://localhost:6333 uv run mcp-linee-guida                     # server su http://127.0.0.1:8002/mcp; indicizza al primo avvio
QDRANT_URL=http://localhost:6333 uv run mcp-linee-guida-indicizza --forza   # reindicizzazione a mano
```

Controlli a mano dell'estrazione e del chunking (con i PDF scaricati), per il confronto a vista con il PDF:

```bash
uv run python -m mcp_linee_guida.estrai --pagine lg:184 dossier:863   # blocchi di alcune pagine del file PDF, con sezione e pagina
uv run python -m mcp_linee_guida.frammenta --statistiche               # numero e lunghezza dei frammenti, 5 esempi (~3 min)
```

L'estrazione completa dura ~2,5 minuti, quasi tutti spesi a cercare le tabelle: `find_tables()` di PyMuPDF 2.x usa un piccolo modello di analisi del layout incluso nel pacchetto (specifica §3.1).

Con Docker (il build scarica modello e PDF: se l'impronta di un PDF non coincide si ferma con file e indirizzo):

```bash
docker build -t mcp_linee_guida .
docker network create prova
docker run -d --network prova --name qdrant -v qdrant-dati:/qdrant/storage qdrant/qdrant:v1.20.3
docker run --rm --network prova -e QDRANT_URL=http://qdrant:6333 -p 8002:8002 mcp_linee_guida
```

Prova rapida con `curl` (server avviato):

```bash
curl -s -X POST http://localhost:8002/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cerca_linee_guida","arguments":{"query":"Quanto sale al giorno?"}}}'
```

Durante la prima indicizzazione si ottiene `indice_non_pronto`. Con `"direttiva":"dolci"` l'errore `direttiva_inesistente`. Su Windows (Git Bash) le lettere accentate passate a `curl -d` possono arrivare corrotte: in quel caso scrivere il JSON in un file UTF-8 e usare `--data-binary @file.json`.

## Struttura

| File | Contenuto |
|---|---|
| `src/mcp_linee_guida/server.py` | registrazione dello strumento MCP (descrizione con le 13 direttive, parametri tipizzati), soglie dall'ambiente, avvio HTTP |
| `src/mcp_linee_guida/ricerca.py` | logica senza MCP: validazione, soglia, margine, forma del risultato, errori; interfacce `Motore`, `Candidato`, `Soglie` |
| `src/mcp_linee_guida/direttive.py` | identificatori e titoli delle 13 direttive, nomi dei due documenti (valori del contratto) |
| `src/mcp_linee_guida/risposte.py` | struttura comune `esito` / `dati` / `errore` |
| `src/mcp_linee_guida/embedding.py` | EmbeddingGemma 2: caricamento solo testo, prefissi, vettori, conteggio dei token; comando di scaricamento del modello |
| `src/mcp_linee_guida/impronta.py` | impronta della configurazione dell'indice |
| `src/mcp_linee_guida/indice.py` | Qdrant: collezione per impronta, alias, indici sul payload, caricamento a lotti, ricerca con filtro |
| `src/mcp_linee_guida/avvio.py` | motore Qdrant del server e preparazione in background; comando `mcp-linee-guida-indicizza` |
| `src/mcp_linee_guida/configurazione.py` | `corpus.toml` e variabili d'ambiente |
| `src/mcp_linee_guida/scarica.py` | scaricamento dei PDF con verifica SHA-256, su file temporaneo, con indirizzo di riserva |
| `src/mcp_linee_guida/estrai.py` | PyMuPDF: blocchi (paragrafo, voce di elenco, tabella) con direttiva, percorso della sezione e pagina; regole tipografiche nella specifica §3.1 |
| `src/mcp_linee_guida/frammenta.py` | chunking dentro la sezione con sovrapposizione, elenchi e tabelle (specifica §3.3); testo per l'embedding con il prefisso `title: … \| text: …` |
| `corpus.toml` | documenti, indirizzi, impronte, pagine e parti del Dossier |
| `valutazione/` | domande di taratura e script che misura hit@1, hit@5, soglia e margine (specifica §3.5) |
| `tests/` | regola di ricerca, direttive contro il contratto, server con client MCP, configurazione, scaricamento senza rete, estrazione (pagine vere, marcati `pdf`), chunking, embedding (modello vero, marcati `lento`), impronta, indice e avvio con Qdrant in memoria; `motore_fisso.py` con passaggi finti per i test |

## Limiti noti

- immagine di circa 3,5 GB: dipendenze 1,8 GB (PyTorch CPU, transformers, PyMuPDF con onnxruntime), modello 1,5 GB, PDF 31 MB; accettato per un prototipo locale;
- la soglia misura se un passaggio parla dell'argomento, non se risponde alla domanda (specifica §3.5, Issue #29): nella taratura 8 domande vicine al tema su 10 la superano, e decide l'agente;
- la dimensione dei frammenti (400 token) non è stata confrontata con 250 token: con 400 la sezione giusta è tra i primi 5 risultati in tutte le domande di taratura, e ogni indice costa circa 20 minuti su CPU;
- le domande di taratura le ha scritte chi ha costruito il sistema: la soglia sta a metà tra i gruppi proprio per non adattarsi troppo a loro, ma domande molto diverse potrebbero prendere punteggi diversi;
- limiti dell'estrazione nella specifica §3.1 ("Regole verificate sui PDF nella fase 2").
