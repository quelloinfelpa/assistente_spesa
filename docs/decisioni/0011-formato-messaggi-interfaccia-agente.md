# 0011. Formato dei messaggi tra interfaccia e agente

- **Stato:** accettata (2026-12-01, PR #14; formato concordato con il responsabile di web)
- **Data:** 2026-11-30
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** agente, web; mcp_linee_guida (campi delle fonti)

## Contesto

`consegna.md` chiede che il formato dei messaggi tra interfaccia e agente sia concordato all'avvio e documentato nel README (sezione 1.3, 4.1.3). L'interfaccia deve mostrare la risposta in Markdown (3.1.4), le fonti sotto la risposta con documento, sezione ed eventuale collegamento (3.1.5), gli strumenti invocati con argomenti, esito e durata (3.1.6, facoltativo), e un messaggio di errore senza bloccarsi se il modello o un servizio non risponde (3.2.3, 4.3.3). Alla ripresa di una conversazione l'agente riceve la cronologia della sola conversazione selezionata (3.2.2). Le fonti citate devono essere tra i risultati dello strumento di ricerca (1.1.5).

La decisione [0010](0010-stack-agente-e-mcp-prodotti.md) fissa FastAPI per l'API dell'agente e rimanda il formato a questo contratto. Le domande del responsabile di `web` sul collegamento con l'agente sono state la base della proposta.

## Alternative considerate

**Memoria della conversazione**
- *Stato nell'agente* (l'agente salva le conversazioni): l'interfaccia manda solo il messaggio nuovo, ma ci sarebbero due database delle conversazioni e la 3.2.2 chiede che sia l'agente a ricevere la cronologia.
- *Cronologia con anche i risultati degli strumenti*: l'agente ritroverebbe dati già letti (per esempio i codici a barre), ma il contesto cresce molto con un modello locale piccolo e l'interfaccia dovrebbe conservare e rimandare la memoria interna dell'agente.
- *Cronologia con soli testi* (scelta): formato semplice e stabile; se serve un dato già visto, l'agente lo rilegge dalla risposta precedente o richiama lo strumento, che è locale e veloce.

**Chi accorcia una cronologia lunga**
- *L'interfaccia*: dovrebbe conoscere i limiti del modello.
- *L'agente* (scelta): sa quanto contesto regge il modello configurato; l'interfaccia manda sempre tutto.

**Errori**
- *Sempre HTTP 200 con un campo di errore*: un solo caso da gestire, ma i proxy, i log e gli healthcheck non distinguono un fallimento da una risposta.
- *Codice HTTP con un testo libero*: semplice, ma l'interfaccia deve interpretare il testo per distinguere i casi.
- *Codice HTTP con `{"errore": {"codice", "messaggio"}}`* (scelta): stessa forma degli errori degli strumenti (0009); il `codice` si legge nel codice, il `messaggio` si mostra all'utente.

**Server MCP non disponibile e limite di iterazioni**
- *Errore HTTP*: l'utente non riceve nulla anche quando metà degli strumenti funziona.
- *Risposta normale che dichiara il problema* (scelta): l'agente risponde con ciò che ha, dichiara lo strumento non disponibile o il limite raggiunto e non inventa; un campo `limite_raggiunto` e la traccia permettono all'interfaccia di evidenziarlo.

**Fonti**
- *Tutti i passaggi recuperati*: completo, ma mostra sotto la risposta fonti che la risposta non usa.
- *Fonti indicate liberamente dal modello*: il modello può citare fonti mai recuperate.
- *Solo le fonti citate con `[n]`, verificate dal codice* (scelta): il codice numera i passaggi restituiti da `cerca_linee_guida`, tiene solo i numeri citati che corrispondono a un passaggio e scarta gli altri, riportandoli in `citazioni_scartate`.

**Esito nella traccia degli strumenti**
- *Solo `ok` / `errore`*: un risultato vuoto apparirebbe come un errore.
- *`ok` / `vuoto` / `errore` più il `codice` dello strumento* (scelta): il pannello distingue i tre casi senza conoscere i singoli strumenti, e i casi di prova "errore o risultato vuoto" sono leggibili dalla traccia.

**Streaming**
- *Streaming da subito*: risposta progressiva (3.3.1), ma più complessità sia nell'agente sia nell'interfaccia.
- *Risposta tutta insieme* (scelta): sufficiente per i requisiti minimi; lo streaming resta un'estensione con un endpoint separato.

## Decisione

Il formato completo è nel contratto [`docs/contratti/messaggi.md`](../contratti/messaggi.md), richiamato dal README. In sintesi:

1. L'agente espone `POST /messaggio` e `GET /salute` sulla porta 8000.
2. L'interfaccia manda il messaggio nuovo e la cronologia della sola conversazione selezionata, con soli testi e soli scambi completati; l'agente non conserva stato e accorcia la cronologia se serve.
3. La risposta contiene `risposta` (Markdown), `fonti` (solo citate, verificate dal codice), `strumenti` (nome, argomenti, esito `ok`/`vuoto`/`errore`, codice, durata, risultato), `citazioni_scartate` e `limite_raggiunto`.
4. Server MCP non disponibile e limite di iterazioni producono una risposta normale che lo dichiara; modello irraggiungibile, tempo scaduto, richiesta non valida ed errori imprevisti producono un codice HTTP di errore con `{"errore": {"codice", "messaggio"}}`.
5. `GET /salute` risponde 200 anche senza LM Studio, così l'avvio non dipende dal modello.
6. Niente streaming in questa versione.

## Conseguenze

- **agente**: serve un involucro attorno agli strumenti che misuri la durata e classifichi l'esito; un passaggio dopo il grafo che costruisce le fonti dai risultati di `cerca_linee_guida` e controlla le citazioni; un tempo massimo per richiesta inferiore al timeout dell'interfaccia; gestione esplicita di LM Studio non raggiungibile.
- **web**: salva per ogni risposta i campi `risposta`, `fonti` e `strumenti`, ma rimanda all'agente solo i testi; mostra gli errori nella conversazione senza bloccarsi; non inserisce nella cronologia gli scambi finiti in errore.
- **mcp_linee_guida**: i campi delle fonti (`documento`, `direttiva`, `sezione`, `pagina`, `url`, `estratto`) devono poter essere ricavati dai risultati di `cerca_linee_guida`; restano provvisori finché `docs/contratti/ricerca.md` non è concordato (Issue #9).
- **Limiti noti**: il controllo delle citazioni verifica che il passaggio citato sia stato recuperato, non che dica davvero ciò che la risposta gli attribuisce; con soli testi nella cronologia l'agente può dover richiamare uno strumento già usato nei turni precedenti.
