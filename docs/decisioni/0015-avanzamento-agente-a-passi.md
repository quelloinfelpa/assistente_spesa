# 0015. Passi dell'agente mostrati durante l'elaborazione

- **Stato:** accettata (2026-12-15, PR #69)
- **Data:** 2026-12-15
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** agente (nuovo endpoint); web (back-end e pagina, che lo usano)

## Contesto

Un turno dell'agente dura da 30 secondi a 10 minuti con `google/gemma-4-e4b` su CPU (prove del 5/12 e dell'11-12/12). Per tutto quel tempo l'interfaccia mostra soltanto "Elaborazione in corso: può richiedere alcuni minuti", perché `POST /messaggio` ([0011](0011-formato-messaggi-interfaccia-agente.md)) restituisce tutto alla fine. Provando il sistema completo, chi lo usa non sa se l'agente sta cercando un prodotto, consultando le linee guida o è bloccato.

Il contratto [`messaggi.md`](../contratti/messaggi.md), in "Fuori da questa versione", prevede già che lo streaming (consegna 3.3.1, facoltativo) sia "un endpoint separato descritto qui, senza cambiare `POST /messaggio`".

Vincoli: consegna il 16/12, quindi il percorso già provato (`POST /chat/{id}/messaggi` → `POST /messaggio`, con salvataggio nel database) deve cambiare il meno possibile; i passi non devono contenere informazioni inventate dal modello.

## Alternative considerate

Tra agente e back-end:

- *Interrogazione periodica dell'agente* (`GET /avanzamento/{id}` con un identificativo del turno passato a `POST /messaggio`): cambia il corpo di `POST /messaggio` e mette uno stato per turno nell'agente.
- *Flusso SSE* (`text/event-stream`): formato pensato per il browser, che qui non legge l'agente direttamente; il back-end dovrebbe interpretare le righe `data:`.
- *Flusso NDJSON da un nuovo endpoint* (`POST /messaggio/flusso`, una riga JSON per evento): `POST /messaggio` resta invariato, nessuno stato nell'agente, il back-end legge una riga alla volta. **Scelta.**

Tra back-end e pagina (parte di Carlo):

- *W2, flusso fino al browser*: passi immediati, ma cambiano la rotta che salva i messaggi, la gestione degli errori (dopo l'inizio del flusso lo stato HTTP non si può più cambiare) e la pagina in profondità, a un giorno dalla consegna.
- *W1, interrogazione dalla pagina*: il back-end legge il flusso dell'agente e tiene in memoria l'ultimo passo di ogni chat; la pagina, mentre aspetta la risposta della sua `POST` come oggi, chiede l'ultimo passo ogni 1-2 secondi. Ritardo massimo di 1-2 secondi, trascurabile rispetto alla durata di un turno. **Scelta.**
- *Solo un contatore del tempo trascorso nella pagina*: nessun contratto da cambiare, ma non dice a che punto è l'agente.

## Decisione

1. L'agente espone `POST /messaggio/flusso`, con lo stesso corpo di `POST /messaggio`. Risponde con righe NDJSON: zero o più `{"tipo": "passo", "fase", "testo"}` e infine esattamente una riga `{"tipo": "risposta", "risposta": {…}}` (identica al corpo di `POST /messaggio`) oppure `{"tipo": "errore", "stato", "errore": {codice, messaggio}}`. Formato, fasi ed errori nel contratto `messaggi.md`.
2. I testi dei passi sono costanti scritte nel codice dell'agente e scelte in base al nodo del grafo e allo strumento chiamato; il modello non li genera. L'unico dato variabile mostrato è il nome o codice del prodotto cercato, come l'ha passato il modello a `cerca_prodotto`.
3. `POST /messaggio` non cambia.
4. Il back-end di `web/` usa il flusso secondo W1: legge le righe, conserva in memoria l'ultimo passo di ogni chat e lo espone alla pagina con un endpoint di sola lettura; salvataggio e risposte di `POST /chat/{id}/messaggi` restano come sono. Dettagli di implementazione decisi da Carlo.

Dettagli dell'agente: [specifica dell'avanzamento](../agente/specifica-avanzamento.md).

## Conseguenze

- **agente:** il servizio esegue il grafo con `astream` e produce i passi; `POST /messaggio` usa la stessa logica, quindi i due endpoint non possono dare risposte diverse. Un modulo nuovo con i testi dei passi, coperto da test.
- **web:** il client dell'agente legge un flusso invece di un unico JSON; nuovo endpoint di avanzamento nel back-end; la pagina sostituisce la frase fissa con il passo corrente. Il controllo della risposta finale (`_traduci`) resta lo stesso.
- **contratto `messaggi.md`:** nuova sezione `POST /messaggio/flusso`; la voce "Streaming" lascia "Fuori da questa versione", dove resta solo lo streaming del testo della risposta.
- **Più facile:** chi usa l'assistente vede a che punto è il turno; nelle prove si capisce subito dove si spende il tempo.
- **Limiti noti:** i passi dicono cosa l'agente sta facendo, non quanto manca; l'ultimo passo vive nella memoria del back-end, quindi un riavvio del back-end durante un turno lo perde (la risposta, salvata come oggi, non ne risente).
