# Prove reali dello scheletro

Prove della sezione 11 della [specifica](2026-11-30-applicazione-design.md), eseguite il **1 dicembre 2026** tra le 9:50 e le 10:05 sul commit `4feed75` (branch locale `feature/compose-avvio`).

**LM Studio e agente vero: non verificati.** Risponde l'agente finto (`[AGENTE FINTO]`).

Sistema: Windows 11, Docker Desktop con Engine 29.2.0 e Compose 5.0.2, browser integrato nell'app di Claude (1280×900). Copia pulita: `git clone` del solo branch in una cartella nuova, avviata con `docker compose -p prova-pulita …`, quindi con container, rete e volume propri.

Tre limiti da conoscere:

- il clone viene dal repository **locale**, non da GitHub: il branch non è pubblicato;
- l'unica aggiunta rispetto al README è `-p prova-pulita`;
- la creazione della prima chat e le prime due domande sono state fatte con mouse e tastiera veri; gli altri invii riempiono la stessa casella e inviano lo stesso modulo con uno script nella pagina.

## Tabella della specifica

| Prova | Cosa è stato fatto | Esito osservato |
|---|---|---|
| Avvio da copia pulita, seguendo il README | senza `.env`: `docker compose config -q` | si ferma: `required variable POSTGRES_USER is missing a value: copiare .env.example in .env` |
| | `Copy-Item .env.example .env`, password casuale, `up -d --build` | riuscito in 28 s con gli strati già in cache; `frontend`, `backend`, `agente` e `db` diventano `healthy`, `mcp_prodotti` attivo; pagina e `/docs` rispondono `200`; `.env` ignorato da Git |
| | immagini del progetto cancellate, `build --no-cache`, poi `up -d --build` | riuscito in 18 s di costruzione (in cache solo le tre immagini di base, già sul PC), elenco chat vuoto |
| Conversazione con fonte, tabella e strumenti | `Cosa dicono le linee guida?`, `Quali allergeni ci sono?` | fonte `[1]` con documento, direttiva, sezione, pagina ed estratto; una tabella; 1 e 2 strumenti con argomenti, esito, durata e risultato |
| Due conversazioni alternate | A, B, di nuovo A, di nuovo B | contenuti separati; turni ricevuti dall'agente: A 0, 1, 2 e B 0, 1 |
| `down`, poi `up` | impronta SHA-1 delle chat prima e dopo | identiche; anche la pagina le mostra |
| Agente fermato | `docker compose stop agente`, poi una domanda | dopo 4,1 s "L'assistente non è raggiungibile. Riprovare tra poco." nella conversazione; cambio chat funzionante; riacceso, risponde |
| `errore modello` | domanda nel browser | "Il modello linguistico non risponde: verificare che LM Studio sia avviato. [agente finto]"; domanda conservata |
| `rotto` | domanda nel browser | "L'assistente ha dato una risposta non valida. Riprovare."; domanda conservata |
| Fuori tempo | `AGENTE_TIMEOUT=5` in `.env`, `up -d`, poi `lento` | dopo 5,1 s "L'assistente non ha risposto in tempo. Riprovare."; domanda conservata; la successiva riceve risposta |
| Ricarica durante `lento` | ricarica dopo 2 s | a 4,4 s la chat riaperta mostra "Elaborazione in corso"; a 20,8 s compare la risposta senza altre azioni |
| Chat lunga con allergia nel primo messaggio | | **non verificato**: serve l'agente vero |
| `curl` alla porta 8000 dal PC | `curl http://127.0.0.1:8000/` | connessione rifiutata: agente non esposto. Nemmeno PostgreSQL pubblica porte |

Le domande fallite non vanno all'agente: dopo `errore modello` e `rotto` i turni ricevuti passano da 1 a 2, contando solo la risposta riuscita.

## Back-end ucciso durante `lento`

`docker compose kill backend` a risposta in corso, poi `up -d --wait backend`.

| Caso | Esito osservato |
|---|---|
| Pagina aperta che aspetta | dopo l'arresto: "Back-end non raggiungibile: controllare che sia avviato." e testo di nuovo nella casella. Al riavvio il log dice `risposte interrotte dal riavvio: 1`. Domanda ed errore "La risposta è stata interrotta da un riavvio. Ripeti la domanda." compaiono al primo invio successivo, o ricaricando, nell'ordine giusto; la chat funziona |
| Pagina ricaricata, in ricontrollo ogni 3 s | l'errore "interrotta da un riavvio" compare da solo dopo il riavvio; l'attesa finisce |

Osservazione, conforme alla specifica e lasciata così: nel primo caso la pagina non si aggiorna da sola al riavvio. Reinviando il testo rimasto nella casella, la domanda compare due volte: la prima con l'errore, la seconda con la risposta.

## Prove automatiche, dalla stessa copia pulita

| Comando | Esito |
|---|---|
| `py -3.13 -m venv .venv`, `pip install -r requirements-dev.txt`, `npm ci --prefix tests/js` | riusciti, Node 24.15.0 |
| `python -m pytest` | 545 passati, 80 saltati (quelli con PostgreSQL) |
| `PROVE_POSTGRES=1` con `compose.prove.yml` | 625 passati |
| `TZ=UTC node --test` in `web/tests/js` | 149 passati, 0 falliti |
| conformità con `AGENTE_PROVA_URL=http://agente:8000`, da un container `python:3.13-slim` nella rete `prova-pulita_default` | 9 passati |
| controprova: le stesse con l'indirizzo del back-end | 8 falliti, 1 passato: le prove interrogano davvero quell'indirizzo |

Per la controprova e la conformità le librerie di `requirements-dev.txt` sono state installate in un container usa e getta: le immagini del progetto non contengono pytest.

## Altre verifiche

- **Porta 8002 occupata** da un altro programma: `ports are not available`, come scritto nel README. Gli altri servizi restano accesi; liberata la porta, `up -d` completa l'avvio.
- **Log**, letti per i container rimasti accesi dopo il cambio di `AGENTE_TIMEOUT` (136 righe): nessuna password, nessun traceback, nessun testo di domande. L'errore `504` è registrato senza la domanda.
- `down -v` ha cancellato il volume di prova; alla fine nessun container, volume o immagine `prova-pulita`.

## Non verificato

- LM Studio, agente vero, strumenti MCP chiamati dall'agente, chat lunga con allergia.
- Clone da GitHub, PC senza immagini di base, Linux e macOS, Docker Desktop spento.
- Altri browser, telefono vero, lettori di schermo, due schede vere, finestra di conferma vera di "Elimina".

Nessun difetto trovato, quindi nessuna modifica al codice. Un esito negativo durante le prove è stato un errore dello script di prova (una funzione non più definita), ripetuto correttamente.
