# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Progetto

Prototipo di assistente agentico per la scelta consapevole di prodotti alimentari confezionati (progetto finale di gruppo, consegna **16 dicembre 2026**). Specifica completa in `consegna.md`: in caso di dubbio sui requisiti, fa fede quel file.

Lingua del progetto: italiano (documentazione, messaggi all'utente, nomi degli strumenti MCP). I nomi degli strumenti sono fissati dalla traccia e non vanno cambiati: `cerca_linee_guida`, `cerca_prodotto`, `verifica_allergeni`, `confronta_prodotti` (facoltativo).

**Stato attuale (15/12, consegna il 16/12):** sistema completo su `dev`: `mcp_prodotti` con strumenti reali e catalogo di 80 prodotti, `agente` con il grafo LangGraph e il limite di iterazioni, `mcp_linee_guida` con indice Qdrant e indicizzazione automatica, interfaccia web con back-end e database delle conversazioni (`web/`, servizi `frontend`, `backend`, `db`), Compose con tutti i servizi; i tre contratti in `docs/contratti/` sono uniti. Casi di prova eseguiti anche dall'interfaccia con il modello vero (11-12/12) e avvio provato da un clone pulito (Issue #59); rapporto di valutazione definitivo in `docs/valutazione/rapporto.md`, resoconto dell'interfaccia in `docs/web/resoconto-applicazione.md`. L'agente espone anche `POST /messaggio/flusso` con i passi del turno (decisione 0015); l'interfaccia lo usa e mostra l'ultimo passo durante l'elaborazione (Issue #68). Resta il rilascio: PR da `dev` verso `main` con il tag `v1.0` (`docs/pianificazione.md`). `web/agente_finto/` serve solo ai test di `web/`. Quando una scelta viene presa, aggiornare questo file (sezioni "Comandi" e "Architettura") invece di lasciarla implicita nel codice.

## Procedura di lavoro (ogni sessione)

**Prima di iniziare**

1. Partire da `dev` aggiornato (`git switch dev && git pull --ff-only`) e creare un branch secondo la sezione Git. Mai lavorare su `main` o `dev`.
2. Controllare le PR aperte (`gh pr list`) e le decisioni in stato `proposta`. Se il lavoro richiesto dipende da una PR non ancora unita o da una decisione non accettata, fermarsi e dirlo all'utente invece di procedere.
3. Controllare le Issue assegnate all'utente (`gh issue list --assignee @me`): sono richieste degli altri membri.
4. Verificare che il lavoro stia nella cartella di cui l'utente è responsabile (tabella in "Architettura prevista"). Se tocca la cartella di un altro, un contratto o una decisione, dirlo **prima** di scrivere codice (vedi "Come collaboriamo").

**Prima di chiudere**

1. Verificare che il lavoro funzioni (test o avvio del componente, quando esistono).
2. Aggiornare nello stesso branch README, contratti, decisioni e `docs/<componente>/` se il lavoro li riguarda, e la sezione "Comandi" di questo file se i comandi sono cambiati.
3. Commit secondo Conventional Commits, push del proprio branch, PR verso `dev`. Revisori: nessuno se la PR tocca solo la cartella dell'utente; altrimenti quelli chiesti da `CODEOWNERS` più chi è coinvolto. Se la PR risolve una Issue, scrivere `Chiude #n` nella descrizione.
4. Se il lavoro richiede qualcosa a un altro membro, aprirgli una Issue assegnata (vedi "Come collaboriamo").
5. Riportare all'utente il link alla PR e cosa resta in attesa (approvazioni, Issue aperte). Non approvare e non unire PR: lo fa una persona da GitHub.

**Blocchi automatici** (non aggirarli: se scattano, cambiare branch o chiedere all'utente)

- GitHub: `main` e `dev` sono protetti per tutti, amministratori compresi. Si entra solo con PR e conversazioni risolte; su `dev` serve l'approvazione dei proprietari in `.github/CODEOWNERS` quando la PR tocca file condivisi; una nuova modifica annulla le approvazioni precedenti; niente force push né cancellazione; su `dev` solo storia lineare (squash merge).
- Claude Code: l'hook `.claude/hooks/proteggi-branch.sh` (in `.claude/settings.json`) blocca commit, merge, push e rebase su `main` o `dev`, i push espliciti verso `main` o `dev` e l'unione di PR da riga di comando. Scatta anche se quelle parole compaiono solo nel testo del comando (per esempio nel corpo di una PR): in quel caso riformulare il testo.

## Decisioni, documentazione e storico

- Prima di lavorare leggere le decisioni in `docs/decisioni/` (indice nel suo README) e il calendario in `docs/pianificazione.md`. Una decisione `accettata` vincola. Una `proposta` non vincola, ma non si scrive codice che ne dipende finché non è accettata.
- Se una modifica tocca un formato di scambio, il confine tra componenti, la struttura del repository o una scelta già registrata, **non procedere in silenzio**: proporre una nuova decisione con il modello di `docs/decisioni/README.md` e segnalarla all'utente. Le decisioni accettate non si riscrivono: si sostituiscono con una nuova, cambiando solo la riga di stato della vecchia.
- Le decisioni interne a un componente vanno in `docs/<componente>/` insieme a specifiche e piani di quel componente (non in `docs/superpowers/`).
- Codice, contratti, README e decisioni cambiano nella stessa PR: se il codice cambia un formato, la stessa PR aggiorna il contratto in `docs/contratti/` (e la decisione, se c'è).
- Tutto entra tramite Pull Request verso `dev`, con le approvazioni descritte in "Come collaboriamo" (decisioni 0006, 0007 e 0008). Guida pratica per aprire, rivedere e unire le PR: `docs/guida-pull-request.md`.

## Come collaboriamo

Regola di fondo (decisione 0008): **nella propria cartella ognuno fa quello che vuole; dove c'è di mezzo qualcun altro, approva chi è coinvolto.**

| Situazione | Cosa fa Claude |
|---|---|
| Lavoro solo nella cartella dell'utente o nel suo `docs/<componente>/` | Procede. PR senza revisori obbligatori; la unisce l'utente da GitHub. |
| Serve un cambiamento nella cartella di un altro | Non lo fa. Apre una Issue assegnata al responsabile (`gh issue create --assignee <login>`) con cosa serve, perché ed entro quando, e lo dice all'utente. Lo fa direttamente solo se l'utente lo chiede esplicitamente, mettendo il responsabile come revisore. |
| Serve cambiare un contratto (`docs/contratti/`) | Prepara la proposta e la fa concordare all'utente con l'altra persona coinvolta prima della PR. Nella PR aggiorna contratto, README e codice dell'utente; per il codice dell'altro, apre una Issue. GitHub chiede l'approvazione dell'altro proprietario. |
| Serve cambiare decisioni, README, Compose, `.env.example`, `CLAUDE.md`, `.claude/` | PR con l'approvazione di uno degli altri due (GitHub la chiede); revisore preferito: chi la modifica riguarda. |

Chi è coinvolto in cosa sta in `.github/CODEOWNERS`. Login GitHub: Michele Molent `quelloinfelpa`, Emanuele Oi `emanueleoi25-debug`, Carlo Giacomini `Giacooo`.

Claude può aprire, aggiornare, commentare e chiudere PR e Issue (permessi in `.claude/settings.json`). Non approva PR e non le unisce: lo fanno le persone, da GitHub. Prima di chiudere una PR o una Issue di un altro membro, chiede all'utente.

## Architettura prevista

Tutto il sistema deve partire con un solo `docker compose up` su una macchina pulita. Struttura e responsabilità complete nella decisione 0002; in sintesi una cartella per container, un responsabile per cartella:

| Cartella | Responsabile | Contenuto |
|---|---|---|
| `web/` + `docker-compose.yml` | Carlo Giacomini | interfaccia web, API, database delle conversazioni, integrazione con l'agente |
| `agente/` | Emanuele Oi | grafo dell'agente, prompt di sistema, client verso i server MCP |
| `mcp_prodotti/` | Emanuele Oi | server MCP con `cerca_prodotto`, `verifica_allergeni`, `confronta_prodotti`; script di acquisizione Open Food Facts |
| `mcp_linee_guida/` | Michele Molent | server MCP con `cerca_linee_guida`; corpus CREA, chunking, metadati, embedding, indicizzazione in Qdrant |

Non modificare una cartella di cui l'utente corrente non è responsabile se non lo chiede esplicitamente.

Flusso: interfaccia web → agente (ciclo modello/strumenti con numero massimo di iterazioni esplicito) → due server MCP (decisione 0003) → Qdrant (linee guida) e catalogo prodotti locale. Il modello gira in **LM Studio sull'host**, non in un container, ed è raggiunto tramite endpoint compatibile OpenAI: dai container serve un indirizzo che punti all'host (es. `host.docker.internal`), configurato via `.env`.

### Stack e indirizzi

- `agente/` e `mcp_prodotti/`: Python 3.14, uv (`pyproject.toml` + `uv.lock` per componente), pytest (decisione 0010).
- `agente`: API FastAPI sulla porta **8000** (`POST /messaggio`, `GET /salute`, decisione 0011; `POST /messaggio/flusso` con i passi del turno in NDJSON, decisione 0015); LangGraph per il grafo, `langchain-openai` verso LM Studio, client MCP scritto con l'SDK `mcp` 2.x (0014, sostituisce `langchain-mcp-adapters` della 0010). Variabili: `LMSTUDIO_URL`, `MODELLO`, `MCP_PRODOTTI_URL`, `MCP_LINEE_GUIDA_URL` (dettagli nel README di `agente/`).
- Server MCP in streamable HTTP su `/mcp`: `mcp_prodotti` sulla porta **8001** (SDK ufficiale `mcp`, 0010), `mcp_linee_guida` sulla porta **8002** (0012).
- `web/`: Python 3.13 con `requirements.txt` (la 0010 riguarda solo agente e `mcp_prodotti`), FastAPI, PostgreSQL 17. Pagina (`frontend`) sulla porta **8080**, API delle conversazioni (`backend`) sulla **8081**, `db` senza porte sul PC. `AGENTE_TIMEOUT` 660 s, almeno `TEMPO_MASSIMO` + 60 (`messaggi.md`, "Tempi"). Specifica e scelte in `docs/web/`.

### Interfacce tra componenti

Vanno concordate all'inizio e documentate (requisito della consegna). Ogni contratto sta in un file di `docs/contratti/` richiamato dal README. Finché un contratto non è stato unito, non inventarne il formato nel codice: chiedere o proporre una bozza da approvare. Sono tre:

1. `docs/contratti/ricerca.md`: risultati di `cerca_linee_guida` (Michele ↔ Emanuele); per ogni passaggio almeno testo, direttiva, sezione, pagina, punteggio;
2. `docs/contratti/prodotti.md`: prodotti e allergeni (Emanuele ↔ Carlo); codice a barre, nome, marca, Nutri-Score, valori per 100 g (energia, grassi, zuccheri, sale, proteine);
3. `docs/contratti/messaggi.md`: messaggi tra interfaccia e agente (Carlo ↔ Emanuele), comprese fonti citate ed eventuale traccia degli strumenti (argomenti, esito, durata).

Chi modifica un contratto aggiorna nello stesso branch il file del contratto e il proprio codice, e apre una Issue per i consumatori che non sono suoi.

## Vincoli non negoziabili

Sono requisiti valutati: non vanno aggirati per comodità.

- **Citazioni.** Ogni informazione tratta dai documenti riporta documento e sezione, e la fonte deve comparire tra i risultati effettivamente restituiti da `cerca_linee_guida`. Mai citare fonti non recuperate.
- **Deterministico nel codice.** `verifica_allergeni`, i confronti tra prodotti e ogni calcolo sui valori nutrizionali sono eseguiti dal codice, non dal modello.
- **Allergeni.** Esiti possibili: presente / tracce / assente / non verificabile, con il campo del prodotto da cui deriva l'esito. Se i dati mancano l'esito è "non verificabile", **mai** "assente".
- **Assenza di evidenze.** Risultati vuoti ed errori degli strumenti vengono dichiarati esplicitamente; l'agente non riempie i vuoti con conoscenza propria. Valori nutrizionali e allergeni si riportano solo se presenti nei risultati.
- **Perimetro.** Nessuna indicazione medica, dieta per patologie o diagnosi: rinvio al medico. Si raccomanda sempre di verificare l'etichetta (i dati Open Food Facts sono inseriti da volontari).
- **Fuori perimetro:** autenticazione, utenti, profili, deploy pubblico. Non aggiungerli.

## Dati

**Corpus (RAG):** Linee guida per una sana alimentazione CREA 2018 più capitoli selezionati del Dossier scientifico (elenco nel README). Metadati minimi per frammento: `direttiva` (capitolo), `sezione`, `pagina`. La ricerca deve supportare il filtro per direttiva.

**Open Food Facts:** gli strumenti interrogano solo il **catalogo locale** (≥ 50 prodotti, 3-4 categorie), mai l'API dal vivo. Il catalogo è generato una sola volta da uno script di acquisizione che:
- usa uno User-Agent personalizzato (obbligatorio);
- rispetta 15 richieste/min per i prodotti e 10/min per le ricerche;
- tiene conto che l'intera aula condivide lo stesso IP: non lanciarlo in loop o durante le prove degli altri gruppi.

Non rieseguire lo script di acquisizione o di ingestion senza motivo: i risultati vanno versionati o resi riproducibili come indicato nel README.

## Valutazione

La consegna richiede un rapporto con una tabella di casi di prova (richiesta, strumenti invocati, risposta, esito) per ciascuna tipologia: quesito sui documenti, sui dati, combinato, privo di evidenze, errore/risultato vuoto di uno strumento, richiesta ambigua, richiesta fuori ambito. Quando si corregge un comportamento dell'agente, verificare che il caso di prova corrispondente resti valido.

Ogni membro deve saper spiegare anche le parti degli altri: le scelte progettuali non ovvie (modello di embedding, dimensione dei chunk, limite di iterazioni, ecc.) vanno motivate brevemente nel README o in un commento, non solo nel messaggio di commit.

## Comandi

Per `agente/` e `mcp_prodotti/`, dalla cartella del componente, con [uv](https://docs.astral.sh/uv/) installato:

```bash
uv sync                    # ambiente con le dipendenze bloccate in uv.lock
uv run pytest              # test, senza rete
uv run agente              # API su http://127.0.0.1:8000 (in agente/)
uv run mcp-prodotti        # server MCP su http://127.0.0.1:8001/mcp (in mcp_prodotti/)
docker build -t <nome> .   # immagine del componente
```

Fuori da Docker l'agente va avviato con gli indirizzi locali (per esempio `LMSTUDIO_URL=http://localhost:1234/v1`, `MCP_PRODOTTI_URL=http://localhost:8001/mcp`): i valori predefiniti valgono dentro Compose.

Avvio completo, dalla radice (dettagli nella sezione "Avvio" del README):

```bash
cp .env.example .env          # una volta; non si versiona
docker compose up -d --build  # tutti i servizi; mcp_linee_guida indicizza da solo al primo avvio
docker compose exec mcp_linee_guida mcp-linee-guida-indicizza --forza   # reindicizzazione a mano
docker compose down           # senza -v: chat e indice restano nei volumi assistente_spesa_postgres_dati e assistente_spesa_qdrant_dati
```

- `.env` contiene la password del database delle conversazioni: copiarlo da `.env.example` e cambiare `POSTGRES_PASSWORD`. Pagina su <http://localhost:8080>. `docker compose down -v` cancella chat e indice: non usarlo senza chiedere.
- Test di `web/`, da `web/` con l'ambiente `.venv` (Python 3.13): `.venv/Scripts/python -m pytest` (su Linux e macOS `.venv/bin/python`); con PostgreSQL vero (`docker compose -f compose.prove.yml up -d --wait`) aggiungere `PROVE_POSTGRES=1`. Le prove JavaScript chiedono `npm ci` in `web/tests/js`. Dettagli nel README ("Interfaccia web").
- Variabili dell'agente in Compose e `.env.example`: stessi nomi e valori predefiniti di `agente/src/agente/config.py` (lo controlla `web/tests/test_compose.py`: chi ne aggiunge una aggiorna anche gli altri due).

Catalogo prodotti (in `mcp_prodotti/`; dettagli e costo nel README del componente). `data/catalogo.json` e `data/grezzi/` sono versionati: di norma non serve rifare nulla.

```bash
uv run python scripts/acquisisci_catalogo.py costruisci   # senza rete: data/grezzi/ -> data/catalogo.json
uv run python scripts/acquisisci_catalogo.py scarica      # RETE (export Parquet su Hugging Face, ~260 MiB): solo con il consenso del responsabile
```

Linee guida (in `mcp_linee_guida/`, Python 3.14 con uv; dettagli nel README del componente). PDF e modello non sono nel repository: in Docker li scarica il build.

```bash
uv run mcp-linee-guida-scarica && uv run mcp-linee-guida-scarica-modello   # RETE, una volta: PDF in dati/ e modello (~1,5 GB)
uv run pytest -m "not pdf and not lento"   # test veloci; senza filtro anche PDF e modello veri (~3 min)
uv run python valutazione/valuta.py        # taratura di soglia e margine: Qdrant su localhost:6333 con l'indice pronto; riscrive docs/mcp_linee_guida/taratura.md
```

## Git

Flusso completo nella decisione 0006 (che sostituisce la 0005). In breve:

- Mai commit diretti su `main` o `dev`. Si lavora su `feature/<componente>-<descrizione>`, `fix/…`, `docs/…` o `chore/…` (manutenzione del repository) nati da `dev`, con PR verso `dev` (squash merge). `hotfix/…` nasce da `main` e torna in `main` e poi in `dev`.
- Componenti nei nomi dei branch e negli ambiti dei commit: `web`, `agente`, `mcp-prodotti`, `mcp-linee-guida`, `compose` (più `decisioni`, `valutazione` per i commit).
- Conventional Commits in italiano: `<tipo>(<ambito>): <descrizione>`, tipi `feat`, `fix`, `docs`, `refactor`, `test`, `build`, `chore`. Un cambio di formato di scambio usa `!` e `BREAKING CHANGE:` con riferimento alla decisione.
- Il titolo della PR verso `dev` segue lo stesso formato, perché diventa il messaggio dello squash merge.
