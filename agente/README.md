# agente

Agente dell'assistente spesa: API HTTP per l'interfaccia web, ciclo modello/strumenti, client verso i server MCP `mcp_prodotti` e `mcp_linee_guida`. Responsabile: Emanuele Oi.

- Formato di richieste, risposte ed errori: [`docs/contratti/messaggi.md`](../docs/contratti/messaggi.md) (decisione [0011](../docs/decisioni/0011-formato-messaggi-interfaccia-agente.md)).
- Stack: Python 3.14, FastAPI, LangGraph, `langchain-openai` verso LM Studio, uv, pytest (decisione [0010](../docs/decisioni/0010-stack-agente-e-mcp-prodotti.md)); client MCP scritto con l'SDK `mcp` 2.x (decisione [0014](../docs/decisioni/0014-client-mcp-agente-sdk-mcp.md)).
- Grafo, nodi, prompt e scelte: [`docs/agente/specifica-grafo.md`](../docs/agente/specifica-grafo.md); piano di implementazione: [`docs/agente/piano-grafo.md`](../docs/agente/piano-grafo.md).
- Casi di prova dell'agente (richiesta, strumenti, risposta, esito, tempi misurati con LM Studio): [`docs/agente/casi-di-prova.md`](../docs/agente/casi-di-prova.md); gli stessi casi dall'interfaccia web con tutti i servizi (11-12/12): [`docs/agente/prove-sistema-completo.md`](../docs/agente/prove-sistema-completo.md).

## Come risponde

A ogni `POST /messaggio` l'agente chiede l'elenco degli strumenti ai due server MCP, poi esegue il grafo (stesso modello in tutti i nodi, con prompt diversi in [`src/agente/prompt/`](src/agente/prompt/)):

```
START → riassunto → router ──fuori_ambito──→ rifiuto → END
                       │ in_ambito
                       ↓
          ┌──────→  agente  ⇄  strumenti
          │            │  └── iterazioni = MAX_ITERAZIONI ──→ limite → END
          │   nessuna chiamata a strumenti
          │            ↓
          └─ non_coerente (rimandi < MAX_RIMANDI) ── revisore ── coerente / rimandi esauriti → END
```

| Nodo | Cosa fa |
|---|---|
| `riassunto` | solo oltre `SOGLIA_RIASSUNTO` messaggi: riassume i più vecchi, tiene intatti gli ultimi `MESSAGGI_RECENTI` |
| `router` | `in_ambito` / `fuori_ambito` (richieste mediche e non alimentari); uscita non valida → in ambito |
| `rifiuto` | rifiuto motivato, rinvio al medico se serve; nessuno strumento |
| `agente` ⇄ `strumenti` | il modello sceglie gli strumenti (tool calling), `ToolNode` li esegue; si ferma quando risponde senza strumenti |
| `revisore` | controlla la risposta sui risultati degli strumenti; se non è coerente la rimanda all'agente con il motivo (al massimo `MAX_RIMANDI` volte) |
| `limite` | testo fisso scritto dal codice quando le chiamate all'agente arrivano a `MAX_ITERAZIONI`; imposta `limite_raggiunto` |

Dopo il grafo il **codice**, non il modello, costruisce il resto della risposta ([`servizio.py`](src/agente/servizio.py)): verifica le citazioni `[n]` sui passaggi restituiti da `cerca_linee_guida` nel turno (le altre finiscono in `citazioni_scartate`; sono citazioni solo i numeri di 1-3 cifre, così un codice a barre tra parentesi quadre resta nel testo), toglie dal testo i nomi di strumenti e i codici di esito scritti tra parentesi quadre come se fossero citazioni (vedi sotto), costruisce le fonti, aggiunge la frase sui server MCP non disponibili e l'invito a verificare l'etichetta dopo gli strumenti dei prodotti, allega la traccia degli strumenti (nome, argomenti, esito, codice, durata, risultato).

Nomi di strumenti e codici di esito tra parentesi quadre: nelle prove con LM Studio il modello ha scritto `[nessun_risultato]` (2/12) e `[verifica_allergeni]` (5/12) come se fossero citazioni. Il codice toglie dal testo, con lo spazio che li precede, i riferimenti tra parentesi fatti solo di nomi presenti nell'elenco chiuso `NOMI_NON_CITAZIONI` di [`fonti.py`](src/agente/fonti.py): i quattro strumenti della consegna e i codici di esito ed errore dei contratti `prodotti.md`, `ricerca.md` e `messaggi.md`. Ogni altra parola tra parentesi resta. **Non finiscono in `citazioni_scartate`**: il contratto ne fa un elenco di numeri (cambiarlo richiederebbe un accordo con Carlo) e non sono tentativi di citare una fonte non recuperata, ma etichette copiate dai risultati degli strumenti; l'esito vero di ogni strumento resta comunque nella traccia.

Citazioni nella cronologia: prima di passare la cronologia al modello il codice toglie le citazioni `[n]` dai testi dell'assistente dei turni precedenti (`togli_citazioni` di [`fonti.py`](src/agente/fonti.py), stessa regola: i codici a barre restano). Ogni turno rinumera da 1 i passaggi di `cerca_linee_guida`, quindi un `[2]` di una risposta vecchia, ripreso dal modello, indicherebbe un altro passaggio. I testi dell'utente restano invariati. Se dopo la pulizia delle citazioni il testo resta vuoto (per esempio il modello ha scritto solo `[5]` senza passaggi), la risposta diventa la frase fissa `RISPOSTA_VUOTA` di [`servizio.py`](src/agente/servizio.py), mai una stringa vuota.

Errori: LM Studio spento o senza il modello → 503 `modello_non_raggiungibile`; turno oltre `TEMPO_MASSIMO` → 504 `tempo_scaduto`; errore imprevisto → 500 `errore_interno`. Un server MCP che non risponde non è un errore: l'agente prosegue con l'altro e lo dichiara.

Server MCP non disponibile all'inizio del turno: i suoi strumenti mancano, e il prompt del nodo `agente` riceve in fondo un avviso (`avviso_server` in [`nodi.py`](src/agente/nodi.py), testi in [`prompt/non_disponibile_mcp_prodotti.md`](src/agente/prompt/non_disponibile_mcp_prodotti.md) e [`prompt/non_disponibile_mcp_linee_guida.md`](src/agente/prompt/non_disponibile_mcp_linee_guida.md)): quale servizio manca, che per le domande che lo richiedono va scritto all'utente che il dato ora non è verificabile, e che non va cercato con l'altro strumento né dato a memoria (per le linee guida: niente contenuti a memoria e niente citazioni). Il perché: nella prova dell'11/12 con `mcp_prodotti` fermo il modello (`google/gemma-4-e4b`), vedendo solo `cerca_linee_guida`, l'ha chiamato cinque volte cercando gli zuccheri dei Baiocchi nei documenti, fino al limite di iterazioni (206 s). La frase fissa in fondo alla risposta resta: l'avviso orienta il modello, la frase garantisce la dichiarazione.

## Collegamento

| | |
|---|---|
| Indirizzo nel container | `http://agente:8000` (`POST /messaggio`, `POST /messaggio/flusso`, `GET /salute`) |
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
| `MAX_ITERAZIONI` | `6` | chiamate massime al nodo agente per turno: un combinato tipico ne usa 4 (prodotto, allergeni, linee guida, risposta), un rimando 1, più 1 di margine |
| `MAX_RIMANDI` | `1` | rimandi massimi del revisore (anche 0): ogni rimando (una risposta e una revisione) costa da 20 a 130 s su CPU secondo la stima iniziale con i server a dati fissi; con i passaggi veri nel contesto fino a circa 350 s (vedi `TEMPO_MASSIMO`) |
| `SOGLIA_RIASSUNTO` | `8` | oltre questo numero di messaggi nella cronologia i più vecchi vengono riassunti; i casi di prova stanno sotto |
| `MESSAGGI_RECENTI` | `4` | messaggi che restano parola per parola quando si riassume (gli ultimi due scambi) |
| `TEMPO_MASSIMO` | `600` | secondi per l'intero turno. Misure del 5/12 in Compose con `google/gemma-4-e4b` su CPU, catalogo e indice veri: con i passaggi veri nel contesto una chiamata al modello costa circa 30-95 s, il caso combinato 466 s con 5 chiamate e, dopo le correzioni dei casi, 547 s. Con 480 s (il valore precedente) il combinato scadrebbe; con 600 s passa, ma con soli 53 s di margine: un rimando del revisore (una risposta e una revisione, circa 350 s con quel contesto) lo farebbe ancora scadere. È un limite noto (`docs/agente/appunti-presentazione.md`), da rivalutare con un modello più veloce o una GPU. Dall'interfaccia, l'11 e il 12/12, il combinato è scaduto a 600 s: gran parte del tempo è il ragionamento (thinking) di Gemma, attivo in ogni chiamata e lasciato acceso per non cambiare i casi già provati (`docs/agente/prove-sistema-completo.md`, caso 3). **Il timeout dell'interfaccia verso `POST /messaggio` deve essere più lungo: almeno 660 s**, così arriva il 504 leggibile dell'agente invece di scadere prima |
| `AGENTE_FINTO` | `0` | con `1` `POST /messaggio` e `POST /messaggio/flusso` usano le risposte fisse (vedi sotto), senza LM Studio né server MCP |

## Risposte fisse per provare l'interfaccia (`AGENTE_FINTO=1`)

Con `AGENTE_FINTO=1` l'agente non chiama il modello né i server MCP: chi sviluppa l'interfaccia può provocare ogni caso del contratto scrivendo nel messaggio una di queste parole chiave:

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

`POST /messaggio/flusso` usa le stesse parole chiave: invia i passi `avvio`, `lettura`, `ragionamento`, uno `strumento` per ogni chiamata della risposta fissa e `revisione`, a un secondo l'uno dall'altro (`RITARDO_PASSI_FINTI`), poi la stessa risposta. Con `#errore-modello`, `#tempo-scaduto` e `#errore-interno` il flusso è la sola riga `errore`.

## Passi durante l'elaborazione (`POST /messaggio/flusso`)

Un turno può durare minuti: `POST /messaggio/flusso` (decisione [0015](../docs/decisioni/0015-avanzamento-agente-a-passi.md), formato nel contratto [`messaggi.md`](../docs/contratti/messaggi.md)) invia in NDJSON una riga per ogni passo ("Cerco il prodotto «nutella»", "Controllo la risposta"…) e per ultima la stessa risposta di `POST /messaggio`, oppure una riga `errore`.

- Il servizio esegue il grafo con `astream` invece di `ainvoke`: a ogni nodo finito [`passi.py`](src/agente/passi.py) traduce "nodo + stato" in passi. I testi sono costanti nel codice: il modello non scrive nessun passo, quindi un passo non può contenere informazioni inventate. Il ramo strumenti/limite si decide con la stessa funzione del grafo (`instrada_dopo_agente`), così passo e percorso reale coincidono.
- NDJSON e non Server-Sent Events: SSE è pensato per il browser, che qui non legge l'agente direttamente. Chi legge è il back-end di `web/`, che con `httpx` (già usato per `POST /messaggio`) prende una riga JSON alla volta; la riga finale porta lo stesso oggetto di `POST /messaggio`.
- Il tempo massimo si controlla attorno a ogni attesa del grafo, mai mentre il flusso aspetta chi legge; se il client chiude la connessione, il generatore viene chiuso e il grafo si ferma.
- Il testo della risposta non arriva parola per parola: il revisore può farlo riscrivere e le citazioni si verificano solo alla fine.

## Scelte

- **Errori nel formato del contratto.** FastAPI valida il JSON con i modelli Pydantic di [`modelli.py`](src/agente/modelli.py) prima di chiamare il nostro codice; il suo 422 standard (`{"detail": [...]}`) viene riscritto come `{"errore": {"codice": "richiesta_non_valida", ...}}`. Ogni eccezione imprevista diventa 500 `errore_interno`, senza dettagli tecnici verso l'utente.
- **Campi in più ignorati** nella richiesta: un campo aggiunto dall'interfaccia non rompe l'agente.
- **Grafo come lo schema della lezione, con tutti i nodi sul modello**; la ricerca nei documenti è uno strumento scelto dall'agente (consegna 1.1.4), non un nodo fisso. Fonti, traccia, server mancanti e invito sull'etichetta li garantisce il codice dopo il grafo.
- **Limite di iterazioni come contatore nostro** delle chiamate all'agente, invece del `recursion_limit` di LangGraph (che conta ogni passo e, quando scatta, perde lo stato): numero spiegabile in una frase e traccia conservata. Il `recursion_limit` resta come rete di sicurezza.
- **Strumenti chiesti ai server a ogni turno**: un server riavviato torna disponibile al turno dopo; uno spento non blocca l'altro (2 s di timeout per l'elenco, 30 s per una chiamata).
- **Un solo messaggio di sistema per chiamata**: il riassunto si unisce al prompt del nodo, perché i template di chat tipo Gemma possono rifiutarne due.
- **Temperatura 0 e nessun nuovo tentativo automatico** verso LM Studio: casi di prova più ripetibili, e un LM Studio spento diventa subito 503.
- **`/salute` con controlli veri, sempre 200.** LM Studio è considerato raggiungibile solo se `GET /models` elenca il modello configurato; un server MCP solo se risponde all'elenco degli strumenti. I controlli girano in parallelo con 2 s di timeout ciascuno, così `/salute` resta veloce anche con tutto spento e `docker compose up` non dipende da LM Studio.

## Comandi

Dalla cartella `agente/`, con [uv](https://docs.astral.sh/uv/) installato:

```bash
uv sync                 # crea l'ambiente con le dipendenze bloccate in uv.lock
uv run pytest           # test (nessuna rete: modello finto, server MCP in memoria)
uv run agente           # avvia l'API su http://127.0.0.1:8000
```

Fuori da Docker gli indirizzi predefiniti (`host.docker.internal`, `mcp_prodotti`) non si risolvono: per provare in locale impostare per esempio `LMSTUDIO_URL=http://localhost:1234/v1`, `MCP_PRODOTTI_URL=http://localhost:8001/mcp` e `MCP_LINEE_GUIDA_URL=http://localhost:8002/mcp`. Per provare solo l'API senza LM Studio: `AGENTE_FINTO=1`.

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
curl -N -X POST http://localhost:8000/messaggio/flusso -H "Content-Type: application/json" \
  -d '{"messaggio": "Questi biscotti contengono latte?", "cronologia": []}'
```

Con `-N` `curl` mostra ogni riga appena arriva.

## Struttura

| File | Contenuto |
|---|---|
| `src/agente/app.py` | endpoint FastAPI, creazione del modello (`ChatOpenAI` verso LM Studio) e del caricatore degli strumenti, conversione degli errori nel formato del contratto, avvio |
| `src/agente/servizio.py` | un turno: strumenti, grafo con tempo massimo, costruzione della risposta; `esegui_turno` produce anche i passi |
| `src/agente/passi.py` | testi dei passi del turno per `POST /messaggio/flusso` |
| `src/agente/grafo.py`, `nodi.py`, `stato.py` | grafo LangGraph, nodi e instradamento, stato del turno |
| `src/agente/prompt/*.md` | prompt di sistema dei nodi (`agente.md` contiene le regole dell'assistente; `non_disponibile_<server>.md` sono gli avvisi aggiunti quando un server MCP non risponde) |
| `src/agente/strumenti.py` | client MCP (elenco e chiamate) e involucro che registra la traccia |
| `src/agente/registro.py`, `fonti.py` | registro del turno; numerazione dei passaggi e verifica delle citazioni |
| `src/agente/modelli.py` | modelli Pydantic di richiesta, risposta, salute ed errori |
| `src/agente/errori.py` | errori previsti dal contratto (503, 504) e messaggio di errore interno |
| `src/agente/salute.py` | controlli di LM Studio e dei server MCP per `/salute` |
| `src/agente/config.py` | lettura delle variabili d'ambiente |
| `src/agente/risposte_fisse.py` | risposte fisse, passi finti e parole chiave dei casi di prova (`AGENTE_FINTO=1`) |
| `tests/` | grafo (`test_grafo.py`), servizio (`test_servizio.py`), client MCP (`test_client_mcp.py`), API con il grafo (`test_api_grafo.py`), contratto con le risposte fisse (`test_messaggio.py`), passi (`test_passi.py`) e flusso NDJSON (`test_flusso.py`), `/salute`, configurazione, fonti, involucro; `finti.py` è il modello finto con risposte preparate |
