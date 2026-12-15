# Specifica: passi dell'agente durante l'elaborazione

Decisione: [0015](../decisioni/0015-avanzamento-agente-a-passi.md). Contratto: [`messaggi.md`](../contratti/messaggi.md), sezione `POST /messaggio/flusso`.

## 1. Scopo

Un turno dura da 30 secondi a 10 minuti (prove del 5/12 e dell'11-12/12 con `google/gemma-4-e4b` su CPU). Oggi l'interfaccia mostra solo "Elaborazione in corso" fino alla fine: chi usa l'assistente non sa a che punto è l'agente. L'agente espone quindi, oltre a `POST /messaggio`, un endpoint che restituisce i **passi** del turno mentre avvengono e alla fine la stessa risposta.

I passi descrivono cosa sta facendo l'agente ("Cerco il prodotto «nutella»"), non il contenuto della risposta: il testo della risposta arriva ancora tutto insieme alla fine (niente streaming parola per parola, vedi punto 9).

## 2. Endpoint

`POST /messaggio/flusso`, stesso corpo di `POST /messaggio` (`Richiesta`: `messaggio`, `cronologia`).

- Corpo non valido: HTTP 422 `richiesta_non_valida`, come `POST /messaggio`. Il flusso non parte.
- Altrimenti HTTP 200 con `Content-Type: application/x-ndjson`: una riga per evento, ognuna un oggetto JSON in UTF-8 terminato da `\n`, inviata appena è pronta.
- Il flusso contiene zero o più righe `passo` e termina con **esattamente una** riga `risposta` oppure `errore`, poi la connessione si chiude. Un flusso che finisce senza una di queste due righe è interrotto (il client lo tratta come errore di comunicazione).
- `TEMPO_MASSIMO` vale per l'intero flusso, come per `POST /messaggio`.

`POST /messaggio` non cambia: per lo stesso turno il suo corpo è identico al campo `risposta` dell'ultima riga del flusso.

## 3. Righe

| `tipo` | Altri campi | Quando |
|---|---|---|
| `passo` | `fase` (codice, punto 4), `testo` (frase in italiano da mostrare) | a ogni passo del turno |
| `risposta` | `risposta`: oggetto `Risposta`, identico al corpo di `POST /messaggio` | fine normale (anche rifiuto fuori ambito e limite di iterazioni) |
| `errore` | `stato` (503, 504 o 500, lo stato HTTP che avrebbe avuto `POST /messaggio`), `errore`: `{codice, messaggio}` come nella tabella "Errori" del contratto | il turno non può produrre una risposta |

Esempio di turno con uno strumento:

```
{"tipo": "passo", "fase": "avvio", "testo": "Collego gli strumenti"}
{"tipo": "passo", "fase": "lettura", "testo": "Leggo la domanda"}
{"tipo": "passo", "fase": "ragionamento", "testo": "Scelgo come rispondere"}
{"tipo": "passo", "fase": "strumento", "testo": "Cerco il prodotto «nutella»"}
{"tipo": "passo", "fase": "ragionamento", "testo": "Leggo i risultati e preparo la risposta"}
{"tipo": "passo", "fase": "revisione", "testo": "Controllo la risposta"}
{"tipo": "risposta", "risposta": {"risposta": "...", "fonti": [], "strumenti": [...], "citazioni_scartate": [], "limite_raggiunto": false}}
```

`fase` è stabile: l'interfaccia può usarla (per esempio per un'icona). `testo` può cambiare, come il `messaggio` degli errori.

## 4. Fasi e testi

Ogni passo annuncia ciò che **sta per succedere**, così l'interfaccia mostra il lavoro in corso e non quello già finito.

| Momento | `fase` | `testo` |
|---|---|---|
| prima di chiedere gli strumenti ai server MCP | `avvio` | Collego gli strumenti |
| per ogni server MCP che non ha risposto | `avvio` | Strumenti dei prodotti non disponibili: proseguo senza · Linee guida non disponibili: proseguo senza |
| prima del grafo (nodi `riassunto` e `router`) | `lettura` | Leggo la domanda |
| `router` → fuori ambito (segue `rifiuto`) | `rifiuto` | La richiesta è fuori ambito: preparo la risposta |
| `router` → in ambito (segue `agente`) | `ragionamento` | Scelgo come rispondere |
| `agente` chiede strumenti, sotto il limite (segue `strumenti`) | `strumento` | un passo per chiamata, testo dalla tabella sotto |
| `agente` chiede strumenti all'ultima iterazione (segue `limite`) | `limite` | Raggiunto il limite di iterazioni |
| `agente` risponde senza strumenti (segue `revisore`) | `revisione` | Controllo la risposta |
| `strumenti` finito (segue `agente`) | `ragionamento` | Leggo i risultati e preparo la risposta |
| `revisore` rimanda all'agente | `correzione` | Correggo la risposta |
| `revisore` approva, `rifiuto` o `limite` finiti | — | nessun passo: segue la riga `risposta` |

Testi degli strumenti (scelti da Emanuele il 15/12):

| Strumento | `testo` |
|---|---|
| `cerca_prodotto` | Cerco il prodotto «‹nome›»; se manca `nome`, «‹codice_a_barre›»; se mancano entrambi, "Cerco il prodotto" |
| `verifica_allergeni` | Verifico gli allergeni |
| `confronta_prodotti` | Confronto tra i prodotti disponibili |
| `cerca_linee_guida` | Cerco nelle linee guida |
| altro nome | Uso lo strumento «‹nome›» |

Regole:

- Tutti i testi sono costanti nel codice (modulo `agente/src/agente/passi.py`): il modello non scrive nessun passo, quindi i passi non possono contenere informazioni inventate.
- L'argomento mostrato (nome o codice) è quello passato dal modello, ridotto a una riga e tagliato a 60 caratteri con "…". Non è un dato verificato: dice solo cosa l'agente sta cercando.
- Il ramo limite/strumenti si decide con la stessa funzione del grafo (`instrada_dopo_agente`), così passo e percorso reale non possono divergere.

## 5. Come si ricavano i passi

`servizio.py` esegue il grafo con `grafo.astream(ingresso, stream_mode=["updates", "values"], ...)` invece di `ainvoke`: alla fine di ogni nodo LangGraph produce prima l'evento `updates` (il nome del nodo appena finito) e poi `values` (lo stato completo dopo quel nodo). Il servizio tiene l'ultimo stato (per ricavare il testo finale come oggi) e, a ogni `values`, chiede a `passi.py` i passi da annunciare in base al nodo appena finito e allo stato (tabella del punto 4).

Struttura:

- `passi.py`: dataclass `Passo(fase, testo)` e funzioni pure `passi_dopo(nodo, stato, impostazioni) -> list[Passo]` e `testo_strumento(nome, argomenti) -> str`. Nessun I/O, testabili da sole.
- `servizio.py`: `esegui_turno(richiesta, ...)` diventa un generatore asincrono che produce `Passo` e, per ultimo, la `Risposta`; contiene tutta la logica attuale (registro, caricamento degli strumenti, tempo massimo, citazioni, aggiunte finali). `rispondi(...)` resta con la firma di oggi: consuma il generatore e restituisce la `Risposta`. I test attuali di `rispondi` valgono senza modifiche.
- `app.py`: `POST /messaggio/flusso` restituisce uno `StreamingResponse` che trasforma gli elementi del generatore in righe NDJSON e le eccezioni `ErroreAgente` (e quelle impreviste) nella riga `errore`.

## 6. Errori

| Situazione | Esito |
|---|---|
| corpo non valido | HTTP 422 `richiesta_non_valida`, nessun flusso |
| LM Studio spento, irraggiungibile o senza il modello | riga `errore`, `stato` 503, codice `modello_non_raggiungibile` |
| `TEMPO_MASSIMO` superato | riga `errore`, `stato` 504, codice `tempo_scaduto` |
| errore imprevisto | riga `errore`, `stato` 500, codice `errore_interno`; l'eccezione va nel log come oggi |
| server MCP non disponibile, limite di iterazioni, fuori ambito | non sono errori: passi corrispondenti e riga `risposta`, come per `POST /messaggio` |
| il client chiude la connessione | il generatore viene cancellato e l'esecuzione del grafo si interrompe: il modello non continua a lavorare per nessuno |

I codici e i messaggi sono gli stessi di `POST /messaggio` (modulo `errori.py`).

## 7. Modalità finta (`AGENTE_FINTO=1`)

Il flusso produce i passi `avvio`, `lettura`, `ragionamento`, un passo `strumento` coerente con la risposta fissa scelta e `revisione`, a circa 1 secondo l'uno dall'altro, poi la stessa risposta fissa di `POST /messaggio`. Serve a Carlo per provare la pagina senza LM Studio. Le parole chiave dei casi fissi (README di `agente/`) valgono anche qui.

## 8. Test (`agente/tests/`, senza rete)

Con il modello finto a risposte scriptate e i server MCP finti già usati dai test del grafo:

1. turno con strumento: sequenza `avvio`, `lettura`, `ragionamento`, `strumento`, `ragionamento`, `revisione`, poi `risposta`;
2. fuori ambito: `avvio`, `lettura`, `rifiuto`, poi `risposta`;
3. limite: strumenti chiesti all'ultima iterazione → passo `limite`, risposta con `limite_raggiunto` vero;
4. rimando del revisore → passo `correzione` seguito da un nuovo `revisione`;
5. server MCP non disponibile → passo `avvio` con il testo del server;
6. `testo_strumento`: i quattro strumenti, nome mancante, codice al posto del nome, nessun argomento, strumento sconosciuto, argomento lungo o su più righe;
7. errori: modello non raggiungibile → riga `errore` 503; tempo scaduto → riga `errore` 504; eccezione imprevista → riga `errore` 500;
8. endpoint: `Content-Type` NDJSON, ogni riga è JSON valido, l'ultima riga `risposta` è uguale al corpo di `POST /messaggio` per la stessa richiesta;
9. corpo non valido → 422 senza flusso;
10. `AGENTE_FINTO=1` → almeno due passi e poi la risposta fissa.

I test esistenti di `POST /messaggio` e del grafo restano verdi.

## 9. Fuori da questo lavoro

- **Streaming del testo della risposta** parola per parola: con il revisore la risposta può essere rimandata e riscritta, e le citazioni si verificano solo alla fine; mostrare un testo che poi cambia confonderebbe.
- **Interfaccia e back-end:** come `web/` usa il flusso lo decide Carlo (Issue dedicata). La scelta concordata il 15/12 (decisione 0015, "W1") è che il back-end legga il flusso, tenga in memoria l'ultimo passo di ogni chat e lo esponga con un endpoint che la pagina interroga ogni 1-2 secondi; `POST /chat/{id}/messaggi` e il salvataggio restano come sono.
- Tempo stimato al termine, percentuale di avanzamento: il numero di passi di un turno non è noto in anticipo.
