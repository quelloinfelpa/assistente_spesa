# 0014. Client MCP dell'agente con l'SDK `mcp` 2.x

- **Stato:** accettata (2026-12-01, PR #33)
- **Data:** 2026-12-01
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** agente; mcp_prodotti e mcp_linee_guida (server a cui l'agente si collega, nessun cambiamento richiesto)
- **Sostituisce in parte:** [0010](0010-stack-agente-e-mcp-prodotti.md), solo il punto 3 "l'agente si collega ai due server con `langchain-mcp-adapters`"

## Contesto

La [0010](0010-stack-agente-e-mcp-prodotti.md) sceglie `langchain-mcp-adapters` come client MCP dell'agente. Preparando il ciclo dell'agente ([specifica del grafo](../agente/specifica-grafo.md)) è emerso un conflitto di dipendenze, verificato sui metadati di PyPI il 2026-12-01:

| Pacchetto | Versione più recente | Richiede |
|---|---|---|
| `langchain-mcp-adapters` | 0.3.2 | `mcp>=1.24.0,<2.0.0` |
| `agente` (controlli di `GET /salute`, già su `dev`) | — | `mcp>=2.3.0` |
| `mcp_prodotti`, `mcp_linee_guida` | — | `mcp>=2.3.0` |

`langchain-mcp-adapters` e l'SDK `mcp` 2.x non possono stare nello stesso ambiente. `langgraph` (1.2) e `langchain-openai` (1.8) non sono coinvolti.

La specifica del grafo chiede inoltre di caricare l'elenco degli strumenti a ogni turno e di avvolgere ogni strumento in un involucro che misura la durata, legge il JSON `esito` / `dati` / `errore` e scrive la traccia per l'interfaccia: buona parte di ciò che offrirebbe l'adattatore va comunque scritta da noi.

## Alternative considerate

- *Tenere `langchain-mcp-adapters` e riportare l'agente a `mcp` 1.x*: la 0010 resta invariata, ma `GET /salute` e i suoi test vanno riscritti con le API 1.x, nel repository convivono due versioni dell'SDK e va verificato che un client 1.x funzioni con server 2.x (la versione del protocollo si negozia, ma non è garantito).
- *Aspettare un `langchain-mcp-adapters` compatibile con `mcp` 2.x*: nessuna data annunciata, incompatibile con la scadenza del 4/12.
- *Client scritto da noi con l'SDK `mcp` 2.x* (alternativa già elencata nella 0010: "adattatore scritto da noi verso LangGraph: più codice, tutto visibile"): una sola versione dell'SDK in tutto il progetto, `GET /salute` invariato, test con veri server MCP in memoria; costa la conversione degli strumenti MCP in strumenti LangChain (circa 40 righe). **Scelta.**

## Decisione

1. L'agente si collega ai server MCP con il `Client` dell'SDK ufficiale `mcp` 2.x (lo stesso già usato da `GET /salute`), con trasporto streamable HTTP su `/mcp` come nella 0010.
2. A ogni turno l'agente chiede `tools/list` a ciascun server e, per ogni strumento ricevuto, crea uno `StructuredTool` di LangChain con nome e descrizione dello strumento MCP e, come schema dei parametri, lo schema JSON (`inputSchema`) dichiarato dal server. L'esecuzione chiama `tools/call` sullo stesso server e passa il risultato all'involucro descritto nella specifica del grafo.
3. `langchain-mcp-adapters` non entra tra le dipendenze dell'agente. Tutti gli altri punti della 0010 restano validi.

## Conseguenze

- **agente:** un modulo in più (`strumenti.py`, già previsto dalla specifica) con caricamento, conversione e involucro; nessun cambiamento a `GET /salute`. I test del ciclo possono collegarsi a server MCP veri istanziati in memoria (`MCPServer` dell'SDK), come già fanno quelli di `/salute`.
- **mcp_prodotti, mcp_linee_guida:** nessun cambiamento; restano su `mcp` 2.x.
- **web:** nessun effetto.
- **0010:** all'accettazione di questa decisione, la riga di stato della 0010 diventa "accettata (2026-11-30, PR #11); il punto sul client MCP dell'agente è sostituito da 0014", e la conseguenza sui risultati passati "come testo" vale per il nostro client allo stesso modo (il modello riceve il JSON dello strumento intatto).
- **Più facile:** una sola versione dell'SDK da spiegare; ogni riga del collegamento tra MCP e LangGraph è nostra e coperta da test.
- **Limiti noti:**
  - la conversione supporta gli schemi dei parametri che usano i nostri server (oggetti con campi di tipo stringa, intero, elenco, campi facoltativi); schemi più complessi andrebbero verificati;
  - che `StructuredTool` accetti lo schema JSON del server così com'è, e che `ChatOpenAI` lo trasmetta correttamente a LM Studio, si verifica nel primo passo del piano di implementazione; se non fosse così, lo schema si converte in un modello Pydantic nel codice, senza cambiare questa decisione.
