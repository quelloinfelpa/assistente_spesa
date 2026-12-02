# 0010. Stack tecnico di `agente` e `mcp_prodotti`

- **Stato:** accettata (2026-11-30, PR #11; trasporto concordato con il responsabile di mcp_linee_guida); il punto sul client MCP dell'agente è sostituito da [0014](0014-client-mcp-agente-sdk-mcp.md)
- **Data:** 2026-11-30
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** agente, mcp_prodotti; mcp_linee_guida (trasporto MCP); web (API dell'agente, Docker Compose)

## Contesto

`consegna.md` chiede un agente con ciclo modello/strumenti, condizione di arresto e numero massimo di iterazioni esplicito (1.1.2), strumenti esposti tramite MCP (1.1.3), un modello eseguito in LM Studio con endpoint compatibile OpenAI (1.1.1) e l'avvio di tutto il sistema con `docker compose up` (1.1.8). La [0002](0002-struttura-repository-e-responsabilita.md) prevede un container per `agente/` e uno per `mcp_prodotti/`; la [0003](0003-server-mcp-separati.md) prevede due server MCP con lo stesso trasporto. L'interfaccia deve poter mostrare la traccia degli strumenti invocati con argomenti, esito e durata (3.1.6).

Restano fuori da questa decisione, e avranno decisioni proprie: il formato e l'archiviazione del catalogo prodotti, la scelta del modello in LM Studio, il contratto dei messaggi tra interfaccia e agente.

## Alternative considerate

**Agente**
- *Ciclo scritto a mano con il client OpenAI*: nessuna dipendenza, ogni riga è nostra; ma stato, arresto e limite di iterazioni vanno costruiti e spiegati da zero.
- *LangGraph* (scelta): il grafo è esplicito (nodo modello, nodo strumenti, arco condizionale di arresto) e il limite di iterazioni è un parametro dell'esecuzione. Costa una libreria in più da conoscere.

**Client MCP nell'agente**
- *SDK MCP ufficiale usato direttamente*, con un adattatore scritto da noi verso LangGraph: più codice, tutto visibile.
- *`langchain-mcp-adapters`* (scelta): `MultiServerMCPClient` si collega a più server e converte gli strumenti MCP in strumenti LangGraph con poche righe.

**Server MCP**
- *FastMCP dell'SDK ufficiale `mcp`* (scelta): strumenti definiti con un decoratore, parametri tipizzati ricavati dai type hint, trasporto HTTP incluso; è la stessa libreria su cui si appoggia il client.
- *`fastmcp` 2.x (progetto separato)*: più funzioni (middleware, client di test), ma è una dipendenza in più e diversa da quella ufficiale.

**Trasporto MCP**
- *`stdio`*: richiede che il client avvii il server come processo figlio, impossibile tra container diversi.
- *SSE*: trasporto HTTP precedente, deprecato nella specifica MCP.
- *Streamable HTTP* (scelta): trasporto HTTP attuale, supportato sia da FastMCP sia da `langchain-mcp-adapters`.

**API dell'agente verso l'interfaccia**
- *FastAPI* (scelta): piccolo servizio scritto da noi, con il formato deciso nel contratto; supporta lo streaming (estensione 3.3.1) e genera la documentazione dell'API.
- *LangGraph Server*: API già pronta, ma impone il proprio formato dei messaggi e una propria gestione dello stato che si sovrappone al database delle conversazioni di `web`.
- *Libreria importata da `web`*: nessuna API da definire, ma contraddice la 0002 (un container per cartella) e lega `web` a Python.

**Dipendenze e versione di Python**
- *pip con `requirements.txt`*: nessuno strumento nuovo, ma niente blocco delle dipendenze indirette e installazioni più lente.
- *uv* (scelta): un `pyproject.toml` e un `uv.lock` per componente, versioni bloccate, installazioni veloci nei Dockerfile.
- *Python 3.12*: massima disponibilità di pacchetti precompilati, ma già nella fase dei soli aggiornamenti di sicurezza.
- *Python 3.14* (scelta): versione stabile da ottobre 2025, supportata più a lungo; il progetto parte da zero e non ha vincoli di compatibilità.

## Decisione

1. **Linguaggio:** Python 3.14 per `agente/` e `mcp_prodotti/`, immagine base `python:3.14-slim`.
2. **Agente:** LangGraph; il modello è raggiunto con `langchain-openai` (`ChatOpenAI` con `base_url` verso LM Studio). Indirizzo di LM Studio, nome del modello e limite di iterazioni vengono da variabili d'ambiente (`.env`).
3. **MCP:** il server `mcp_prodotti` usa FastMCP dell'SDK ufficiale `mcp`; l'agente si collega ai due server con `langchain-mcp-adapters`.
4. **Trasporto:** streamable HTTP per entrambi i server MCP, endpoint `/mcp`, indirizzi da variabili d'ambiente. Si propone lo stesso trasporto per `mcp_linee_guida`, come richiesto dalla 0003.
5. **API dell'agente:** servizio FastAPI nel container `agente`. Endpoint e formato dei messaggi si definiscono nel contratto `docs/contratti/messaggi.md`, da concordare con il responsabile di `web`.
6. **Sviluppo:** uv per le dipendenze (`uv sync --frozen` nei Dockerfile), pytest per i test.

## Conseguenze

- **Traccia degli strumenti:** il nodo strumenti di LangGraph non misura la durata delle chiamate; serve un involucro attorno agli strumenti che registri argomenti, esito e durata per l'interfaccia.
- **Risultati degli strumenti:** `langchain-mcp-adapters` passa i risultati MCP al modello come testo, quindi il formato JSON `esito` / `dati` / `errore` della [0009](0009-formato-strumenti-prodotti.md) arriva intatto; l'agente lo legge anche nel codice per costruire fonti e traccia.
- **Prove:** `mcp_prodotti` si prova in isolamento con un client MCP generico (0003); il ciclo dell'agente con un modello finto, senza LM Studio.
- **mcp_linee_guida:** deve esporre streamable HTTP su `/mcp`. Se il responsabile sceglie un trasporto diverso, questa decisione va sostituita.
- **web / Docker Compose:** servono i servizi `agente` e `mcp_prodotti` con le rispettive porte; l'agente raggiunge LM Studio sull'host tramite `host.docker.internal`.
- **Limiti noti:**
  - Python 3.14 è stato scelto senza verificare in anticipo che tutte le dipendenze con parti compilate (per esempio `pydantic-core`, `tiktoken`) abbiano pacchetti precompilati per Linux. Se il build dell'immagine fallisce o deve compilare, si valuta il passaggio a 3.13 con una nuova decisione.
  - La riuscita del tool calling dipende dal modello caricato in LM Studio, che sarà scelto e provato a parte.
  - LangGraph e `langchain-mcp-adapters` sono strati aggiuntivi che vanno saputi spiegare in presentazione.
