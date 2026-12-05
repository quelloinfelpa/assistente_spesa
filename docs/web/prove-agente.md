# Prove con l'agente di Emanuele (scheletro)

Data: 2026-12-01. Branch locale `feature/compose-agente`, agente del commit `e1055b4` (PR #17). Docker Desktop su Windows 11, pagina nel browser integrato. Prove eseguite da Claude.

**L'agente risponde ancora con testi fissi: LM Studio e il modello non sono stati provati.** Le prove precedenti, con l'agente finto, sono in [`prove-scheletro.md`](prove-scheletro.md).

## Eseguite

| Prova | Esito osservato |
|---|---|
| `docker compose config -q`, `up -d --build` | immagine di `agente` costruita; `agente`, `backend`, `db`, `frontend` `healthy` |
| `down`, poi `up -d --wait` | tutto pronto in circa 18 secondi |
| conformità: `AGENTE_PROVA_URL=http://agente:8000`, da un container nella rete di Compose | 9 passate su 9 |
| dopo la PR #24 (`dev` a `1561831`, immagini ricostruite, `-p prova-allinea`): conformità con `direttiva` testo o `null` | 16 passate su 16: 9 chiamano l'agente, 7 controllano le regole della prova stessa. Le risposte fisse hanno sempre una direttiva: il caso `null` non è stato visto dall'agente |
| fonte con il collegamento vero al PDF del CREA | mostrato nella pagina (browser integrato) con `#page=189` intatto; il PDF non è stato aperto |
| `/salute` | 2,0 s; `mcp_prodotti` raggiunto davvero (`true`), LM Studio e `mcp_linee_guida` `false` |
| `mcp_prodotti` fermo e indirizzo di LM Studio che non risponde mai | `/salute` in 2,0 s, container `healthy`, controlli riusciti |
| messaggio senza parola chiave (scritto con la tastiera nel browser) | tabella, citazione `[1]`, fonte con pagina ed estratto, tre strumenti con argomenti, esito e durata |
| `#errore-modello`, `#tempo-scaduto`, `#errore-interno` | messaggio dell'agente nella chat, domanda conservata, casella svuotata |
| `#limite` | risposta con l'avviso "si è fermato al numero massimo di passaggi" |
| `#mcp-giu` | `cerca_linee_guida` segnato `errore (strumento_non_disponibile)`, 2,0 s |
| `#vuoto` | `cerca_prodotto` segnato `vuoto (nessun_prodotto)` |
| `#citazione-scartata` | risposta mostrata con la sola fonte `[1]` |
| `down` e `up` | chat identica byte per byte |
| agente fermato e riacceso | `503` "L'assistente non è raggiungibile", poi risponde |
| segreti | password assente da `agente`, `frontend`, `mcp_prodotti` e dai log; porte pubblicate solo `127.0.0.1:8001` e `8002` |

I casi con `#` sono stati inviati con uno script nella pagina, attraverso il suo modulo. Riaccensione e chat dopo il riavvio sono state controllate dall'API.

## Simulate

Un piccolo server sul PC, in ascolto su `127.0.0.1:1234` al posto di LM Studio:

- che elenca il modello: l'agente lo raggiunge con `host.docker.internal` (`raggiungibile: true`);
- che accetta e non risponde: `/salute` in 2,0 s, `false`;
- che manda un byte ogni 1,5 s: `/salute` non risponde in 30 s, più dell'attesa del controllo di Docker. Caso artificiale, lasciato così; nessun altro servizio dipende da quel controllo.

## Non verificato

- LM Studio vero, modello, ciclo dell'agente, strumenti chiamati durante una risposta, chat lunga con allergia.
- I test di `agente/` (chiedono `uv`, non avviati).
- Linux e macOS, clone da GitHub, altri browser.

## 5 dicembre 2026: agente vero con `AGENTE_FINTO=1`, prima della pubblicazione

Branch `feature/web-interfaccia` (da `dev` a `f703d61`), Docker 29.2.0, progetto Compose separato `-p prova-web` con un file di configurazione copiato da `.env.example` (password casuale, `AGENTE_FINTO=1`). Qdrant `v1.20.3` non è sul PC e non è stato scaricato: per la prova un file aggiuntivo toglieva all'agente l'attesa dei server MCP, e sono partiti `frontend`, `backend`, `db`, `agente`, `mcp_prodotti`. Alla fine container, volume e immagini di prova sono stati cancellati.

### Eseguite

| Prova | Esito |
|---|---|
| `docker compose config -q` sul file vero | valido |
| ordine di avvio | `db`, `agente` e `mcp_prodotti` `healthy`, poi `backend` (partito solo dopo l'agente `healthy`), poi `frontend`; tutto pronto in 23 s |
| porte | 8000, 8001, 8080, 8081 solo su `127.0.0.1`; `db` senza porte |
| variabili nei container | `frontend` e `backend` con `AGENTE_TIMEOUT=660`, `agente` con `TEMPO_MASSIMO=600`; password solo nel `backend` (e in `db`), mai nei log del `backend` né la domanda |
| conformità (`tests/test_conformita_agente.py`) dal PC su `http://127.0.0.1:8000` | **16 passati** |
| API passando dal front-end (8080) | domanda normale e `#limite`, `#mcp-giu`, `#vuoto`, `#citazione-scartata` → 200; `#errore-modello` → 503, `#tempo-scaduto` → 504, `#errore-interno` → 502, con il testo per l'utente; 16 messaggi salvati e riletti; chat eliminata (204) |
| pagina nel browser integrato | tabella dei valori, fonte con collegamento al PDF del CREA, "Strumenti utilizzati (3)", errore di tempo scaduto nella conversazione |
| agente fermato | la pagina risponde 503 "L'assistente non è raggiungibile" |
| back-end chiuso dall'interno (SIGTERM) | ripartito da solo (`restart: unless-stopped`) e `healthy` in circa 5 s |
| `down` e `up` | la chat è rimasta |
| controllo di salute dell'agente con un proxy finto (`http_proxy`) | quello di `dev` fallisce, quello nuovo riesce (prova con un server locale, fuori da Docker) |

### Non verificato

- Attesa vera di 660 s: l'agente con risposte fisse risponde subito, e il caso `#tempo-scaduto` restituisce l'errore senza aspettare. Solo i valori nei container sono controllati.
- In Firefox una richiesta senza risposta si interrompe di norma dopo 300 s (`network.http.response.timeout`): con il modello vero una domanda lunga potrebbe mostrare un errore di collegamento prima della risposta; il back-end la salva comunque e dovrebbe comparire ricaricando la chat. Non provato: il browser integrato è Chromium.
- Sistema intero con `qdrant` e `mcp_linee_guida` (immagine da scaricare), LM Studio e modello veri.
