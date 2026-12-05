# Contratto: messaggi tra interfaccia e agente

Formato delle richieste e delle risposte tra l'interfaccia web e l'agente. Motivazioni e alternative scartate: [decisione 0011](../decisioni/0011-formato-messaggi-interfaccia-agente.md).

- **Espone:** `agente` (Emanuele Oi), servizio HTTP FastAPI (decisione 0010).
- **Usa:** `web` (Carlo Giacomini).
- **Modifiche:** si concordano tra le persone coinvolte prima della PR (decisione 0008); chi cambia il contratto aggiorna nello stesso branch questo file e il proprio codice, e apre una Issue per l'altro.

## Indirizzo

L'agente ascolta sulla porta **8000**. Da un altro container: `http://agente:8000`, dove `agente` è il nome del servizio in Docker Compose. Tutti i corpi sono JSON in UTF-8.

| Metodo e percorso | Uso |
|---|---|
| `POST /messaggio` | invia un messaggio dell'utente e riceve la risposta dell'agente |
| `GET /salute` | controlla che l'agente sia acceso (per l'healthcheck di Compose) |

L'agente non conserva nulla tra una richiesta e l'altra: la memoria della conversazione è la cronologia che manda l'interfaccia (consegna 3.2.2).

## `POST /messaggio`

**Richiesta**

```json
{
  "messaggio": "Questi biscotti contengono latte?",
  "cronologia": [
    { "ruolo": "utente", "testo": "Sono allergico alla frutta a guscio. Cerca i biscotti frollini." },
    { "ruolo": "assistente", "testo": "Ho trovato **Biscotti frollini** (Marca A, codice 8076809513388)..." }
  ]
}
```

| Campo | Tipo | Obbligatorio | Note |
|---|---|---|---|
| `messaggio` | testo | sì | il messaggio nuovo dell'utente; non vuoto |
| `cronologia` | elenco | sì, anche vuoto | i messaggi precedenti della **sola conversazione selezionata**, in ordine cronologico, senza il messaggio nuovo |
| `cronologia[].ruolo` | testo | sì | `utente` oppure `assistente` |
| `cronologia[].testo` | testo | sì | per l'utente il messaggio scritto; per l'assistente il campo `risposta` ricevuto a suo tempo |

- La cronologia contiene **solo i testi**: niente fonti, strumenti o risultati degli strumenti.
- La cronologia contiene **solo gli scambi completati**: un messaggio finito in errore non vi compare, né la domanda né l'errore.
- L'interfaccia manda la cronologia intera. Se è troppo lunga per il modello, la accorcia l'agente tenendo gli ultimi messaggi (quanti, è configurabile nell'agente).

**Risposta** (HTTP 200). Nell'esempio testi, pagine e argomenti di `cerca_linee_guida` sono inventati e servono solo a mostrare il formato.

```json
{
  "risposta": "I **Biscotti frollini** contengono tracce di frutta a guscio...\n\nLe linee guida consigliano di limitare gli zuccheri semplici [2].\n\nVerifica sempre l'etichetta: i dati Open Food Facts sono inseriti da volontari.",
  "fonti": [
    {
      "numero": 2,
      "documento": "Linee guida per una sana alimentazione (CREA, 2018)",
      "direttiva": "Zuccheri, dolci e bevande zuccherate: meno è meglio",
      "sezione": "Come comportarsi",
      "pagina": 187,
      "url": "https://www.crea.gov.it/documents/59764/0/LINEE-GUIDA+DEFINITIVO+%281%29.pdf/3c13ff3d-74dc-88d7-0985-4678aec18537#page=189",
      "estratto": "Limita il consumo di zuccheri semplici..."
    }
  ],
  "strumenti": [
    {
      "nome": "verifica_allergeni",
      "argomenti": { "codice_a_barre": "8076809513388", "allergeni": ["latte", "frutta a guscio"] },
      "esito": "ok",
      "codice": null,
      "durata_ms": 38,
      "risultato": { "esito": "ok", "dati": { } }
    },
    {
      "nome": "cerca_linee_guida",
      "argomenti": { "query": "zuccheri semplici" },
      "esito": "ok",
      "codice": null,
      "durata_ms": 412,
      "risultato": { }
    }
  ],
  "citazioni_scartate": [],
  "limite_raggiunto": false
}
```

| Campo | Tipo | Note |
|---|---|---|
| `risposta` | testo Markdown | elenchi, grassetto, tabelle (consegna 3.1.4); l'interfaccia lo visualizza **senza** eseguire HTML grezzo |
| `fonti` | elenco | solo le fonti citate nella risposta; vuoto se non ce ne sono |
| `strumenti` | elenco | tutte le chiamate agli strumenti del turno, in ordine; vuoto se non ce ne sono |
| `citazioni_scartate` | elenco di numeri | citazioni `[n]` del modello che non corrispondono a nessun passaggio recuperato, tolte dal testo dal codice; normalmente vuoto |
| `limite_raggiunto` | booleano | `true` se l'agente si è fermato al numero massimo di iterazioni (vedi sotto) |

### Fonti

- Nel testo della risposta le fonti sono indicate con `[n]`; `numero` è lo stesso `n`. I numeri possono non essere consecutivi.
- Ogni fonte proviene da un passaggio **effettivamente restituito da `cerca_linee_guida` nello stesso turno**: il codice dell'agente numera i passaggi ricevuti, controlla ogni `[n]` citato dal modello e scarta quelli che non corrispondono a nessun passaggio (riportandoli in `citazioni_scartate`). Il modello non può aggiungere fonti.
- I dati dei prodotti (Open Food Facts) non sono fonti: si vedono in `strumenti`.

| Campo | Tipo | Note |
|---|---|---|
| `numero` | intero | il numero citato nel testo |
| `documento` | testo | titolo del documento (uno dei due del corpus) |
| `direttiva` | testo o `null` | titolo della direttiva delle linee guida; `null` per i passaggi delle parti introduttive, che non appartengono a nessuna direttiva |
| `sezione` | testo | titolo del paragrafo che contiene il passaggio |
| `pagina` | intero o `null` | |
| `url` | testo o `null` | collegamento, se disponibile (consegna 3.1.5) |
| `estratto` | testo o `null` | inizio del passaggio citato, per un'anteprima |

I campi si ricavano dai passaggi restituiti da `cerca_linee_guida`: la corrispondenza campo per campo è in [`ricerca.md`](ricerca.md) (decisione 0012).

### Strumenti

Traccia delle chiamate per il pannello "strumenti utilizzati" (consegna 3.1.6).

| Campo | Tipo | Note |
|---|---|---|
| `nome` | testo | `cerca_prodotto`, `verifica_allergeni`, `confronta_prodotti`, `cerca_linee_guida` |
| `argomenti` | oggetto | gli argomenti passati dal modello allo strumento |
| `esito` | testo | `ok`, `vuoto` oppure `errore` |
| `codice` | testo o `null` | codice dell'errore o del risultato vuoto; `null` se `esito` è `ok` |
| `durata_ms` | intero | durata della chiamata in millisecondi, misurata dall'agente |
| `risultato` | oggetto o `null` | il JSON restituito dallo strumento; `null` se lo strumento non ha risposto |

Come si ricava `esito`:

| Situazione | `esito` | `codice` |
|---|---|---|
| lo strumento risponde con dati | `ok` | `null` |
| nessun risultato (`nessun_prodotto` per i prodotti, `nessun_risultato` per la ricerca) | `vuoto` | il codice dello strumento |
| errore dichiarato dallo strumento (per esempio `parametri_non_validi`, `prodotto_inesistente`, `troppe_corrispondenze`, `direttiva_inesistente`, `indice_non_pronto`, `errore_interno`) | `errore` | il codice dello strumento |
| il server MCP non risponde | `errore` | `strumento_non_disponibile` |

I codici degli strumenti dei prodotti sono in [`prodotti.md`](prodotti.md), quelli della ricerca in [`ricerca.md`](ricerca.md).

### Casi particolari con risposta normale (HTTP 200)

- **Un server MCP non risponde:** l'agente prosegue con gli strumenti disponibili e lo dichiara nella risposta; nella traccia la chiamata ha `esito` `errore` e `codice` `strumento_non_disponibile`.
- **Limite di iterazioni raggiunto:** l'agente si ferma, dichiara nella risposta di non essere riuscito a completare la richiesta senza inventare una conclusione, e imposta `limite_raggiunto` a `true`. La traccia contiene le chiamate fatte fino a quel punto.

## Errori

Quando l'agente non può produrre una risposta, restituisce un codice HTTP di errore con questo corpo:

```json
{ "errore": { "codice": "modello_non_raggiungibile", "messaggio": "Il modello linguistico non risponde: verificare che LM Studio sia avviato." } }
```

- `codice` non cambia; `messaggio` è in italiano, pensato per essere mostrato nella conversazione (consegna 3.2.3), e può cambiare.

| HTTP | `codice` | Quando |
|---|---|---|
| 422 | `richiesta_non_valida` | corpo non conforme (messaggio vuoto, ruolo sconosciuto, campi mancanti) |
| 503 | `modello_non_raggiungibile` | LM Studio spento, irraggiungibile o senza il modello configurato |
| 504 | `tempo_scaduto` | la risposta richiede più del tempo massimo dell'agente |
| 500 | `errore_interno` | errore imprevisto dell'agente |

**Tempi:** l'agente risponde, o restituisce `tempo_scaduto`, entro il suo tempo massimo (`TEMPO_MASSIMO`, configurabile, predefinito 600 secondi). L'interfaccia usa un timeout più lungo (almeno 660 secondi), così di norma riceve l'errore leggibile dell'agente invece di scadere per prima. Valori dalle prove del 5/12 con `google/gemma-4-e4b` su CPU sul sistema in Compose: 30-95 secondi per chiamata al modello, 111-547 secondi per domanda (il caso combinato è il più lungo); dettagli in `docs/agente/casi-di-prova.md`.

## `GET /salute`

Risponde HTTP 200 finché il servizio è acceso, **anche se LM Studio o i server MCP non sono raggiungibili**: così l'avvio di Compose non dipende da LM Studio.

```json
{
  "stato": "ok",
  "modello": { "nome": "google/gemma-4-e4b", "raggiungibile": false },
  "server_mcp": { "mcp_prodotti": true, "mcp_linee_guida": false }
}
```

- `stato` vale sempre `ok`: indica solo che l'agente è acceso.
- `modello` e `server_mcp` riportano lo stato al momento della richiesta, per diagnosi; l'interfaccia può mostrarli ma non è obbligata.

## Fuori da questa versione

- **Streaming** (consegna 3.3.1, facoltativo): la risposta arriva tutta insieme. Se si aggiunge, sarà un endpoint separato descritto qui, senza cambiare `POST /messaggio`.
