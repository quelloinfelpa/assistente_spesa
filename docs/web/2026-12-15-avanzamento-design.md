# Passi dell'agente nella pagina

- **Data:** 2026-12-15
- **Responsabile:** Carlo Giacomini
- **Stato:** approvata da Carlo il 2026-12-15
- **Riferimenti:** Issue #68 (scelta W1), PR #69, decisione [0015](../decisioni/0015-avanzamento-agente-a-passi.md), contratto [`messaggi.md`](../contratti/messaggi.md) sezione `POST /messaggio/flusso`
- **Componenti:** `web/` (back-end, pagina, agente finto, copia del contratto), `docs/web/`, README, `CLAUDE.md` (riga "Stato attuale")

## Perché

Un turno dell'agente dura da 30 secondi a 10 minuti su CPU. Oggi la pagina mostra soltanto "Elaborazione in corso: può richiedere alcuni minuti": chi usa l'assistente non sa a che punto è l'agente. Con la PR #69 l'agente invia i passi del turno su `POST /messaggio/flusso`; questa modifica li porta nella pagina.

## Obiettivi, esclusioni, cose da evitare

**Obiettivo:** mentre l'agente lavora, la pagina mostra **un passo alla volta**: l'ultimo ricevuto prende il posto del precedente. I testi sono **solo quelli inviati dall'agente** (tabella "Fasi" di `messaggi.md`), mostrati così come arrivano.

**Esclusioni:** niente elenco dei passi; niente testo della risposta parola per parola (fuori dalla 0015); i passi non si salvano nel database; non cambiano `POST /chat/{id}/messaggi` né il proxy del front-end.

**Da evitare:** testi dei passi inventati nell'interfaccia; un passo che resta visibile dopo la fine del turno; una risposta persa o un errore diverso da oggi a causa del flusso.

## Approcci

| | Approccio | Esito |
|---|---|---|
| **A** | Il back-end legge il flusso dell'agente e tiene in memoria l'ultimo passo di ogni chat; la pagina lo chiede ogni secondo con una nuova rotta di sola lettura | **scelto** (è la W1 concordata con Emanuele in #68) |
| B | I passi arrivano fino al browser in diretta | scartato: il proxy del front-end attende la risposta intera (`r.content`) e andrebbe riscritto; cambierebbe la forma di `POST /chat/{id}/messaggi`, quindi copia del contratto, `api.js` e molti test; troppo rischioso a un giorno dalla consegna |
| C | Server-Sent Events dal back-end alla pagina | scartato: stessi problemi di B sul proxy, più un tipo di connessione nuovo |

## Come funziona (deciso)

### Back-end

- `AgenteRemoto.invia` chiama `POST /messaggio/flusso` (stesso corpo di oggi) e legge le righe NDJSON man mano che arrivano.
  - riga `passo` → richiama una funzione passata dalla rotta, con il `testo`;
  - riga `risposta` → lo stesso controllo di oggi (`_traduci`) sull'oggetto `risposta`;
  - riga `errore` → lo stesso `ErroreAgente` di oggi (`_errore_http`) con lo `stato` della riga;
  - flusso finito senza riga `risposta` né `errore` → 502 `INTERROTTA`;
  - riga che non è JSON standard e salvabile → 502 `NON_CONFORME`;
  - riga `passo` malformata (testo mancante, vuoto o non stringa) → si ignora: il passo è solo informativo;
  - stato HTTP diverso da 200 (per esempio 422) → come oggi.
- Ultimo passo di ogni chat in memoria: dizionario chat → testo, protetto da un lock (le rotte girano in thread diversi). Si scrive durante il turno e si cancella a fine turno in un `finally`, qualunque sia l'esito. Il back-end è un solo processo uvicorn, quindi la memoria è condivisa da tutte le richieste.
- Nuova rotta `GET /chat/{id}/avanzamento` → `{"passo": "Cerco nelle linee guida"}` oppure `{"passo": null}` se non c'è un passo in corso.

### Pagina

- Mentre questa pagina aspetta la risposta, ogni secondo chiede l'avanzamento e scrive il passo nella riga "Elaborazione in corso", come testo semplice (non Markdown). Con `passo` `null` resta la frase di oggi.
- Chat in attesa di una risposta che questa pagina non riceverà (altra scheda, pagina ricaricata): il ricontrollo già esistente legge anche il passo.
- L'elenco delle conversazioni resta com'è ("in attesa di risposta…").

```
  [Tu] Cerco biscotti senza frutta a guscio
  •••  Leggo la domanda
        ↓ (sostituito)
  •••  Cerco il prodotto «biscotti»
        ↓
  •••  Controllo la risposta
```

### Contorno

- Copia del contratto `web/frontend/contratto/openapi-backend.json` rigenerata dal back-end acceso; nuova operazione in `api.js` (un test controlla che coincidano).
- `web/agente_finto/`: `POST /messaggio/flusso` con passi e le stesse parole chiave d'errore di `POST /messaggio`.
- Prova di conformità (`test_conformita_agente.py`): il flusso termina con esattamente una riga `risposta` o `errore`.
- `docs/web/` e README aggiornati; PR verso `dev` con "Chiude #68".

## Scelte di Carlo per conto suo (marcate come proposta, correggibili)

- **[P]** `GET /chat/{id}/avanzamento` legge solo la memoria: una chat sconosciuta dà `{"passo": null}` e non 404, così una domanda al secondo non pesa sul database né fallisce se il database è giù.
- **[P]** Intervallo di un secondo: l'agente finto invia un passo al secondo.
- **[P]** Limite di tempo totale nel back-end (`AGENTE_TIMEOUT`) oltre a quello di lettura tra una riga e l'altra: tra due righe possono passare minuti, e l'errore "fuori tempo" del back-end deve arrivare prima che il proxy del front-end smetta di aspettare.
- La decisione 0015 è `accettata` dal 15/12 (PR #70 di Emanuele, approvata da Carlo): questa PR non la tocca.
- **[P]** README ("Stato") e `CLAUDE.md` ("Stato attuale") dicono che l'interfaccia "finora usa `POST /messaggio`" (PR #70 e #71): la PR li aggiorna, quindi serve l'approvazione di Emanuele o Michele.

## Lasciato a chi realizza

Nomi interni di funzioni e variabili, struttura dei test, testo esatto delle note nel README, come la pagina annulla il controllo dell'avanzamento quando il turno finisce.

## Da provare

Con `AGENTE_FINTO=1` dell'agente vero e con LM Studio vero dall'interfaccia. Emanuele ha provato il flusso con `google/gemma-4-e4b` e un client `httpx` (commento del 15/12 sulla PR #69), non dalla pagina.
