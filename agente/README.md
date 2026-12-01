# agente

Agente dell'assistente spesa: API HTTP per l'interfaccia web, ciclo modello/strumenti, client verso i server MCP `mcp_prodotti` e `mcp_linee_guida`. Responsabile: Emanuele Oi.

- Formato di richieste, risposte ed errori: [`docs/contratti/messaggi.md`](../docs/contratti/messaggi.md) (decisione [0011](../docs/decisioni/0011-formato-messaggi-interfaccia-agente.md)).
- Stack: Python 3.14, FastAPI, LangGraph, `langchain-mcp-adapters`, uv, pytest (decisione [0010](../docs/decisioni/0010-stack-agente-e-mcp-prodotti.md)).

> **Stato: scheletro provvisorio.** `POST /messaggio` valida la richiesta e risponde nel formato del contratto, ma con **risposte fisse** ([`risposte_fisse.py`](src/agente/risposte_fisse.py)): non chiama ancora il modello né gli strumenti. `GET /salute` è già definitivo e controlla davvero LM Studio e i server MCP. Le parti da sostituire sono segnate `PROVVISORIO` nel codice.

## Collegamento

| | |
|---|---|
| Indirizzo nel container | `http://agente:8000` (`POST /messaggio`, `GET /salute`) |
| Volumi | nessuno: l'agente non conserva stato tra le richieste |

Variabili d'ambiente:

| Variabile | Predefinito | Uso |
|---|---|---|
| `LMSTUDIO_URL` | `http://host.docker.internal:1234/v1` | endpoint compatibile OpenAI di LM Studio sull'host |
| `MODELLO` | `google/gemma-4-e4b` | identificativo del modello in LM Studio |
| `MCP_PRODOTTI_URL` | `http://mcp_prodotti:8001/mcp` | server MCP dei prodotti |
| `MCP_LINEE_GUIDA_URL` | `http://mcp_linee_guida:8002/mcp` | server MCP delle linee guida (porta di `docs/contratti/ricerca.md`) |
| `AGENTE_HOST` | `127.0.0.1` (nell'immagine `0.0.0.0`) | interfaccia di ascolto dell'API |
| `AGENTE_PORT` | `8000` | porta dell'API |

Limite di iterazioni e tempo massimo di risposta si aggiungeranno con il ciclo vero.

## Casi di prova per l'interfaccia (provvisorio)

Finché il ciclo non c'è, chi sviluppa l'interfaccia può provocare ogni caso del contratto scrivendo nel messaggio una di queste parole chiave:

| Parola chiave | Risultato |
|---|---|
| (nessuna) | risposta d'esempio con tabella Markdown, una fonte `[1]` e tre chiamate a strumenti |
| `#errore-modello` | HTTP 503 `modello_non_raggiungibile` |
| `#tempo-scaduto` | HTTP 504 `tempo_scaduto` |
| `#errore-interno` | HTTP 500 `errore_interno` |
| `#limite` | 200 con `limite_raggiunto: true` |
| `#mcp-giu` | 200 con `cerca_linee_guida` in errore `strumento_non_disponibile` |
| `#vuoto` | 200 con `cerca_prodotto` in esito `vuoto` (`nessun_prodotto`) |
| `#citazione-scartata` | 200 con `citazioni_scartate: [4]` |

Una richiesta malformata (messaggio vuoto, ruolo sconosciuto, campo mancante) restituisce già il 422 `richiesta_non_valida` definitivo.

## Scelte

- **Errori nel formato del contratto.** FastAPI valida il JSON con i modelli Pydantic di [`modelli.py`](src/agente/modelli.py) prima di chiamare il nostro codice; il suo 422 standard (`{"detail": [...]}`) viene riscritto come `{"errore": {"codice": "richiesta_non_valida", ...}}`. Ogni eccezione imprevista diventa 500 `errore_interno`, senza dettagli tecnici verso l'utente.
- **Campi in più ignorati** nella richiesta: un campo aggiunto dall'interfaccia non rompe l'agente.
- **`/salute` con controlli veri, sempre 200.** LM Studio è considerato raggiungibile solo se `GET /models` elenca il modello configurato; un server MCP solo se risponde all'elenco degli strumenti. I controlli girano in parallelo con 2 s di timeout ciascuno, così `/salute` resta veloce anche con tutto spento e `docker compose up` non dipende da LM Studio.

## Comandi

Dalla cartella `agente/`, con [uv](https://docs.astral.sh/uv/) installato:

```bash
uv sync                 # crea l'ambiente con le dipendenze bloccate in uv.lock
uv run pytest           # test (nessuna rete: LM Studio e server MCP simulati)
uv run agente           # avvia l'API su http://127.0.0.1:8000
```

Fuori da Docker gli indirizzi predefiniti (`host.docker.internal`, `mcp_prodotti`) non si risolvono: per provare in locale impostare per esempio `LMSTUDIO_URL=http://localhost:1234/v1` e `MCP_PRODOTTI_URL=http://localhost:8001/mcp`.

Con Docker:

```bash
docker build -t agente .
docker run --rm -p 8000:8000 agente
```

Prova rapida con `curl` (API avviata):

```bash
curl -s http://localhost:8000/salute
curl -s -X POST http://localhost:8000/messaggio -H "Content-Type: application/json" \
  -d '{"messaggio": "Questi biscotti contengono latte?", "cronologia": []}'
```

## Struttura

| File | Contenuto |
|---|---|
| `src/agente/app.py` | endpoint FastAPI, conversione degli errori nel formato del contratto, avvio |
| `src/agente/modelli.py` | modelli Pydantic di richiesta, risposta, salute ed errori |
| `src/agente/errori.py` | errori previsti dal contratto (503, 504) e messaggio di errore interno |
| `src/agente/salute.py` | controlli di LM Studio e dei server MCP per `/salute` |
| `src/agente/config.py` | lettura delle variabili d'ambiente |
| `src/agente/risposte_fisse.py` | PROVVISORIO: risposte fisse e parole chiave dei casi di prova |
| `tests/` | contratto di `/messaggio` (`test_messaggio.py`) e controlli di `/salute` (`test_salute.py`) |
