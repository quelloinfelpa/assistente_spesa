# Piano di implementazione di `mcp_linee_guida`

- **Responsabile:** Michele Molent
- **Data:** 2026-12-01
- **Specifica:** [`specifica.md`](specifica.md) (approvata). In caso di dubbio fa fede la specifica; il formato lo fissa il contratto [`ricerca.md`](../contratti/ricerca.md).
- **Convenzioni riprese da `mcp_prodotti`:** SDK `mcp` 2.x (`MCPServer`, cioè FastMCP), `stateless_http` e `json_response`, errori del contratto nel JSON e non come errore MCP, uv con `uv.lock`, pytest con client MCP in memoria, Dockerfile a due strati.

## Come leggere il piano

- Ogni compito è piccolo: **test che fallisce → codice minimo → test che passa → commit**.
- Comandi da eseguire dalla cartella `mcp_linee_guida/` salvo indicazione diversa.
- Commit in Conventional Commits con ambito `mcp-linee-guida`.
- Quattro fasi, **una PR verso `dev` per fase**, ciascuna su un branch nato da `dev` aggiornato. Le PR toccano solo `mcp_linee_guida/` e `docs/mcp_linee_guida/`: nessun revisore obbligatorio (decisione 0008), le unisce Michele. Fanno eccezione le modifiche a `CLAUDE.md` e al README principale (fase 4), che richiedono un'approvazione.

| Fase | Branch | Risultato | Entro |
|---|---|---|---|
| 1 | `feature/mcp-linee-guida-scheletro` | server conforme al contratto con passaggi fissi, immagine Docker, Issue a Carlo | subito (traguardo del 30/11 in ritardo) |
| 2 | `feature/mcp-linee-guida-corpus` | scaricamento, estrazione e chunking con test | 3/12 |
| 3 | `feature/mcp-linee-guida-indice` | embedding, Qdrant, impronta, indicizzazione automatica | 4/12 |
| 4 | `feature/mcp-linee-guida-taratura` | domande, misure, valori definitivi, documentazione | 7/12 |

---

## Fase 1. Scheletro conforme al contratto

Obiettivo: Emanuele e Carlo possono integrare `cerca_linee_guida` con dati fissi ma nel formato definitivo. La logica di validazione, soglia e margine è già quella vera; cambia solo il "motore" che fornisce i candidati.

### Compito 1.1. Progetto uv

File: `mcp_linee_guida/pyproject.toml`, `.python-version`, `.gitignore`, `.dockerignore`, `src/mcp_linee_guida/__init__.py`, `tests/conftest.py`.

1. Creare `pyproject.toml` sul modello di `mcp_prodotti`:
   ```toml
   [project]
   name = "mcp-linee-guida"
   version = "0.1.0"
   description = "Server MCP con cerca_linee_guida sulle Linee guida CREA 2018 e sul Dossier scientifico"
   readme = "README.md"
   authors = [{ name = "Michele Molent" }]
   requires-python = ">=3.14"
   dependencies = ["mcp>=2.3.0"]

   [project.scripts]
   mcp-linee-guida = "mcp_linee_guida.server:main"

   [build-system]
   requires = ["uv_build>=0.13.10,<0.14.0"]
   build-backend = "uv_build"

   [dependency-groups]
   dev = ["anyio>=4.16.0", "pytest>=9.2.0"]

   [tool.pytest.ini_options]
   testpaths = ["tests"]
   markers = ["pdf: richiede i PDF scaricati", "lento: richiede il modello di embedding vero"]
   ```
2. `.python-version` = `3.14`; `.gitignore`: `.venv/`, `__pycache__/`, `.pytest_cache/`, `dati/` (PDF scaricati in locale); `.dockerignore`: gli stessi più `tests/`, `valutazione/`, `Dockerfile`, `.dockerignore`.
3. `tests/conftest.py` con la fixture `anyio_backend` che restituisce `"asyncio"`, come in `mcp_prodotti`.
4. `uv sync`, poi `uv run pytest`: nessun test raccolto, nessun errore.
5. Commit: `build(mcp-linee-guida): progetto uv del server`.

### Compito 1.2. Risposte comuni

File: `src/mcp_linee_guida/risposte.py`, `tests/test_risposte.py`.

1. Test:
   ```python
   from mcp_linee_guida.risposte import ok, errore

   def test_ok():
       assert ok({"passaggi": []}) == {"esito": "ok", "dati": {"passaggi": []}}

   def test_errore_senza_dettagli():
       assert errore("errore_interno", "x") == {"esito": "errore", "errore": {"codice": "errore_interno", "messaggio": "x"}}

   def test_errore_con_dettagli():
       r = errore("direttiva_inesistente", "x", {"direttive_valide": ["sale"]})
       assert r["errore"]["dettagli"] == {"direttive_valide": ["sale"]}
   ```
2. Implementare come `mcp_prodotti/risposte.py` ma **senza** campo `avviso` (il contratto di ricerca non lo prevede).
3. Commit: `feat(mcp-linee-guida): struttura comune delle risposte`.

### Compito 1.3. Direttive e documenti

File: `src/mcp_linee_guida/direttive.py`, `tests/test_direttive.py`.

1. Test che legge la tabella "Direttive" di `docs/contratti/ricerca.md` (percorso relativo al repository, `Path(__file__).parents[2] / "docs/contratti/ricerca.md"`) e verifica che `DIRETTIVE` abbia **gli stessi identificatori, numeri e titoli, nello stesso ordine**; idem per i due valori di `documento` della tabella "Corpus". Il test protegge dal disallineamento tra codice e contratto.
2. Implementare `DIRETTIVE: dict[str, Direttiva]` (dataclass con `numero`, `titolo`), `DOCUMENTO_LINEE_GUIDA`, `DOCUMENTO_DOSSIER`.
3. Commit: `feat(mcp-linee-guida): identificatori delle direttive del contratto`.

### Compito 1.4. Logica della ricerca, indipendente dal motore

File: `src/mcp_linee_guida/ricerca.py`, `tests/test_ricerca.py`.

Interfaccia (scelta dal piano, usata anche nelle fasi successive):
```python
@dataclass(frozen=True)
class Candidato:
    punteggio: float
    passaggio: dict[str, Any]   # i campi del contratto: id, testo, documento, direttiva, ...

class Motore(Protocol):
    def pronto(self) -> bool: ...
    def cerca(self, query: str, direttiva: str | None, limite: int) -> list[Candidato]: ...

@dataclass(frozen=True)
class Soglie:
    assoluta: float
    margine: float              # differenza di punteggio dal migliore

def cerca_linee_guida(motore: Motore, soglie: Soglie, query: str, direttiva: str | None = None, k: int | None = None) -> dict: ...
```

1. Test, uno per comportamento, con un `MotoreFinto` costruito nel test:
   - `query` vuota o di soli spazi → `parametri_non_validi`; `query` di 501 caratteri → `parametri_non_validi`; 500 caratteri → accettata;
   - `k` = 0 o 11 → `parametri_non_validi`; `k` assente → il motore riceve `limite=5`;
   - `direttiva="dolci"` → `direttiva_inesistente` con `dettagli.direttive_valide` uguale all'elenco dei 13 identificatori in ordine;
   - motore non pronto → `indice_non_pronto` (controllato **dopo** la validazione dei parametri);
   - candidati 0,80 / 0,75 / 0,40 con soglia 0,5 e margine 0,1 → restano i primi due, in ordine decrescente;
   - candidati 0,80 / 0,65 con margine 0,1 → resta solo il primo;
   - candidati tutti sotto soglia → `nessun_risultato` con `dettagli` `{"direttiva": ..., "miglior_punteggio": 0.31}`;
   - nessun candidato → `nessun_risultato` con `miglior_punteggio` `null`;
   - risultato ok: `dati.direttiva` uguale al filtro ricevuto (anche `null`), ogni passaggio ha **esattamente** i campi del contratto più `punteggio` arrotondato a 4 decimali;
   - eccezione del motore → `errore_interno` (con log, senza far cadere il chiamante).
2. Implementare. La validazione usa `DIRETTIVE`; i messaggi sono in italiano.
3. Commit: `feat(mcp-linee-guida): validazione, soglia e margine di cerca_linee_guida`.

### Compito 1.5. Motore fisso provvisorio

File: `src/mcp_linee_guida/motore_fisso.py`, `tests/test_motore_fisso.py`.

1. Test: almeno 3 passaggi fissi (uno per `zuccheri`, uno per `sale`, uno del Dossier), tutti con i campi del contratto e valori plausibili segnati come finti nel `testo` ("[PASSAGGIO DI PROVA] ..."); `cerca` con filtro restituisce solo quella direttiva; una query che contiene "tiramisù" restituisce punteggi bassi (per provare `nessun_risultato` in integrazione).
2. Implementare con un punteggio fittizio deterministico (parole della query presenti nel testo). Il modulo è segnato `PROVVISORIO` come in `mcp_prodotti`.
3. Commit: `feat(mcp-linee-guida): motore con passaggi fissi per lo scheletro`.

### Compito 1.6. Server MCP

File: `src/mcp_linee_guida/server.py`, `tests/test_server.py`.

1. Test con `mcp.Client(server)` in memoria, sul modello di `mcp_prodotti/tests/test_server.py`:
   - un solo strumento, `cerca_linee_guida`, con descrizione non vuota che contiene tutti i 13 identificatori;
   - schema: `query` obbligatorio di tipo stringa, `direttiva` e `k` facoltativi (`k` intero);
   - chiamata `{"query": "zuccheri"}` → JSON con `esito` `ok`;
   - chiamata `{"query": ""}` → `esito` `errore`, `codice` `parametri_non_validi`, e `is_error` falso;
   - eccezione imprevista (monkeypatch) → `errore_interno`.
2. Implementare: `MCPServer(name="mcp_linee_guida", instructions=...)`, strumento con parametri `Annotated[..., Field(description=...)]`, `main()` con `MCP_LINEE_GUIDA_HOST` (predefinito `127.0.0.1`) e `MCP_LINEE_GUIDA_PORT` (predefinito `8002`), `stateless_http=True`, `json_response=True`, percorso `/mcp`. Soglie lette da `SOGLIA_ASSOLUTA` e `MARGINE_RELATIVO` (provvisori: 0,3 e 0,10 con il motore fisso).
3. Prova a mano: `uv run mcp-linee-guida`, poi la `curl` del README di `mcp_prodotti` adattata (porta 8002, `cerca_linee_guida`, `{"query":"zuccheri"}`).
4. Commit: `feat(mcp-linee-guida): server MCP con cerca_linee_guida`.

### Compito 1.7. Docker e README

File: `mcp_linee_guida/Dockerfile`, `mcp_linee_guida/README.md`.

1. Dockerfile uguale a quello di `mcp_prodotti` con nomi, variabili e porta 8002.
2. README del componente: stato ("scheletro provvisorio, passaggi fissi"), collegamento (trasporto, indirizzo `http://mcp_linee_guida:8002/mcp`, variabili), comandi (`uv sync`, `uv run pytest`, `uv run mcp-linee-guida`, `docker build`/`docker run -p 8002:8002`, `curl`), struttura dei file.
3. Verifica: `docker build -t mcp_linee_guida .` e `docker run --rm -p 8002:8002 mcp_linee_guida`, poi la `curl`.
4. Commit: `build(mcp-linee-guida): immagine Docker e README dello scheletro`.

### Compito 1.8. Chiusura della fase

1. `uv run pytest` tutto verde.
2. Push, PR verso `dev` (titolo `feat(mcp-linee-guida): scheletro del server MCP con passaggi fissi`).
3. Issue a Carlo (`gh issue create --assignee Giacooo`): servizi `qdrant` (immagine ufficiale con versione fissata, volume con nome su `/qdrant/storage`, porta 6333 solo interna) e `mcp_linee_guida` (build `./mcp_linee_guida`, porta 8002, `QDRANT_URL=http://qdrant:6333`, `depends_on: qdrant`); controllo di salute che consideri il servizio vivo anche durante l'indicizzazione (per esempio una connessione TCP alla porta 8002); entro il 4/12. Riferimenti: 0013 e specifica §7.
4. Commento a Emanuele (Issue o PR dell'agente) con l'indirizzo e la nota sulla seconda difesa nel prompt (specifica §3.5, "Limite noto").

---

## Fase 2. Corpus: scaricamento, estrazione, chunking

### Compito 2.1. Configurazione del corpus

File: `mcp_linee_guida/corpus.toml`, `src/mcp_linee_guida/configurazione.py`, `tests/test_configurazione.py`.

1. `corpus.toml` con: per ciascun documento `id` (`lg`, `dossier`), nome del contratto, file locale, elenco di indirizzi in ordine, SHA-256, scarto tra pagina del file e pagina stampata (`lg` = 1, `dossier` = 0); per il Dossier le sette parti della 0013 con `pagina_inizio`, `pagina_fine`, `direttiva`, e per le parti limitate a una sezione il titolo da cui partire e quello a cui fermarsi (es. `fine_al_titolo = "9."` per la §8 del cap. 12). Valori presi dalla 0013; nessun valore inventato.
2. Test: il file si carica; ogni `direttiva` esiste in `DIRETTIVE`; gli intervalli non si sovrappongono; le impronte sono esadecimali di 64 caratteri.
3. Implementare il caricamento con `tomllib` e dataclass; variabili d'ambiente in `Impostazioni` (host, porta, `QDRANT_URL`, soglie, `DIMENSIONE_FRAMMENTO`, cartella dei PDF con predefinito `dati/`).
4. Commit: `feat(mcp-linee-guida): configurazione del corpus`.

### Compito 2.2. Scaricamento con verifica

File: `src/mcp_linee_guida/scarica.py`, `tests/test_scarica.py`; voce `mcp-linee-guida-scarica` in `[project.scripts]`.

1. Test con un `apri_url` iniettato (nessuna rete): file già presente con impronta giusta → nessuno scaricamento; primo indirizzo in errore → si usa il secondo; contenuto con impronta sbagliata → eccezione che nomina documento, indirizzo, impronta attesa e ottenuta, e nessun file lasciato al posto finale (si scrive su un file temporaneo e si rinomina solo se l'impronta coincide); tutti gli indirizzi falliti → eccezione chiara.
2. Implementare con `urllib.request`, User-Agent `assistente-spesa/0.1 (progetto didattico)`, timeout, uscita con codice diverso da 0 in caso di errore (così il build si ferma).
3. Prova reale una volta sola: `uv run mcp-linee-guida-scarica` scarica in `dati/` (30 MB). Non ripeterla senza motivo.
4. Commit: `feat(mcp-linee-guida): scaricamento dei PDF con verifica SHA-256`.

### Compito 2.3. Estrazione

File: `src/mcp_linee_guida/estrai.py`, `tests/test_estrai.py`; dipendenza `pymupdf`.

Uscita: elenco ordinato di `Blocco(documento, tipo, testo, pagina, pagina_pdf, direttiva, percorso_sezione)` dove `tipo` è `paragrafo`, `voce_elenco` o `tabella`.

1. Test sulle pagine reali, marcati `pdf` e saltati se `dati/` non contiene i PDF (valori verificati il 2026-12-01):
   - Linee guida, pagina PDF 146: direttiva `consigli_speciali`; un blocco con percorso che contiene "Come comportarsi"; `pagina` = 145;
   - Linee guida, pagina PDF 184: direttiva `diete_integratori`, sezione "Come comportarsi", le voci dell'elenco come `voce_elenco`;
   - Linee guida, pagina PDF 140: le celle della tabella 9.3 **non** diventano titoli; c'è almeno un blocco `tabella` con "Dolci e snack";
   - Dossier, pagina 863: sezioni "1.2.2 Zuccheri totali", "1.2.3 Zuccheri liberi", direttiva `zuccheri`, `pagina` = 863; nessun blocco con "CAPITOLO 7" o con il numero di pagina da solo;
   - Dossier, pagina 864: "1.3 Zuccheri e salute" è di livello 1;
   - Dossier, pagina 1445: nessun blocco della §9 ("La pianificazione dei controlli");
   - Dossier, pagine 706, 930 e 978 (bibliografie di fine capitolo): nessun blocco estratto;
   - nessun blocco con `direttiva` diversa da quella dell'intervallo, per tutte le parti del Dossier.
2. Implementare:
   - lettura con `page.get_text("dict")` riga per riga, con dimensione e grassetto del primo span;
   - margini: scartare righe nel 7% alto e nell'8% basso della pagina e il testo nel margine laterale del Dossier (intestazione del capitolo); i valori esatti si verificano sulle pagine dei test;
   - titoli secondo la specifica §3.1 (stili e gerarchia), normalizzazione della forma (§3.1, "Forma di `sezione`");
   - tabelle con `page.find_tables()` → Markdown, e righe dentro l'area della tabella escluse dal testo normale;
   - bibliografie: dal titolo che contiene "bibliografia" o "riferimenti bibliografici" (senza distinzione di maiuscole) fino al titolo successivo di livello pari o superiore; in più una pagina in cui la maggior parte delle righe inizia con un numero di riferimento ("123.") e contiene "et al." o un anno tra parentesi è considerata bibliografia;
   - ricomposizione dei paragrafi tra righe e tra pagine (riga che non finisce con punto e riga successiva che inizia in minuscolo → stesso paragrafo; sillabazione con trattino a fine riga riunita).
3. Strumento di controllo a mano: `uv run python -m mcp_linee_guida.estrai --pagine lg:184 dossier:863` stampa i blocchi con sezione e pagina, per il confronto a vista con il PDF.
4. Commit (anche più d'uno): `feat(mcp-linee-guida): estrazione del testo con sezioni e pagine`.

### Compito 2.4. Chunking

File: `src/mcp_linee_guida/frammenta.py`, `tests/test_frammenta.py`.

Interfaccia: `frammenta(blocchi, conta_token, dimensione, massimo) -> list[Frammento]`, dove `conta_token` è iniettato (nei test conta le parole; nel sistema usa il tokenizer di EmbeddingGemma).

1. Test con blocchi costruiti a mano (specifica §3.3):
   - nessun frammento contiene blocchi di due sezioni diverse;
   - paragrafi raggruppati fino a `dimensione`, nessun frammento oltre `massimo`;
   - paragrafo più lungo del massimo diviso tra frasi;
   - sovrapposizione: il frammento successivo inizia con l'ultimo paragrafo del precedente se è breve, altrimenti con le sue ultime frasi entro il 15%;
   - voci di elenco insieme, con la frase introduttiva;
   - tabella da sola, con la didascalia; tabella troppo grande divisa per righe con l'intestazione ripetuta;
   - frammento sotto 30 token unito al precedente della stessa sezione;
   - `id` stabile (`<documento>-p<pagina:04d>-<progressivo:02d>`) e uguale tra due esecuzioni; `pagina`/`pagina_fine`, `ordine`, `tipo` corretti;
   - campo per l'embedding: `title: <titolo direttiva o documento> › <percorso> | text: <testo>`, separato dal `testo` restituito.
2. Implementare.
3. Controllo: `uv run python -m mcp_linee_guida.frammenta --statistiche` (con i PDF scaricati) stampa numero di frammenti, distribuzione delle lunghezze e 5 frammenti a caso con sezione e pagina; risultato atteso tra ~1000 e ~1600 frammenti a 400 token.
4. Push, PR della fase 2.

---

## Fase 3. Embedding, Qdrant, indicizzazione automatica

### Compito 3.1. Verifica preliminare delle dipendenze pesanti

Prima di scrivere codice: in un container `python:3.14-slim` installare `torch` (indice CPU di PyTorch), `sentence-transformers`, `pymupdf`, `qdrant-client`. Se manca un pacchetto precompilato per 3.14, passare a 3.13 in `.python-version`, `requires-python` e Dockerfile, e scriverne il motivo nel README (specifica §10). In `pyproject.toml`, l'indice CPU di PyTorch si dichiara con `[[tool.uv.index]]` (`https://download.pytorch.org/whl/cpu`, `explicit = true`) e `[tool.uv.sources] torch = { index = "pytorch-cpu" }`.

### Compito 3.2. Embedding

File: `src/mcp_linee_guida/embedding.py`, `tests/test_embedding.py`.

1. Test veloci: formato dei prefissi di domanda e documento; il modello si carica in float32 e senza le parti per immagini e audio (`config_kwargs={"vision_config": None, "audio_config": None}`), verificato con un caricatore finto.
2. Test `lento` (modello vero, saltato se non presente): 768 dimensioni, norma 1; "Quanto sale al giorno?" più vicino a un testo sul sale che a uno sui grassi.
3. Implementare con `sentence-transformers` (`normalize_embeddings=True`, a lotti).
4. Comando `mcp-linee-guida-scarica-modello` che scarica il modello nella cache (usato dal Dockerfile).

### Compito 3.3. Impronta

File: `src/mcp_linee_guida/impronta.py`, `tests/test_impronta.py`.

1. Test: stessa configurazione → stessa impronta; cambia se cambia un'impronta di PDF, un intervallo, `DIMENSIONE_FRAMMENTO`, il nome del modello o la sua revisione; non cambia se cambiano soglia o margine (non richiedono reindicizzazione).
2. Implementare: SHA-256 di un JSON canonico (chiavi ordinate) con questi elementi.

### Compito 3.4. Indice Qdrant

File: `src/mcp_linee_guida/indice.py`, `tests/test_indice.py`; dipendenza `qdrant-client`.

Scelta del piano per impronta e completamento (lasciata al costruttore dalla specifica §3.4): **collezione `linee_guida_<primi 12 caratteri dell'impronta>`** più un **alias `linee_guida`** che punta alla collezione completa. L'alias si sposta solo a indicizzazione finita, quindi una collezione interrotta non è mai quella in uso; le collezioni senza alias si cancellano.

1. Test con `QdrantClient(":memory:")` ed embedding finto (vettori deterministici):
   - indice vuoto → `serve_indicizzare()` vero; dopo `indicizza()` → falso e l'alias punta alla nuova collezione;
   - impronta diversa → vero; dopo la nuova indicizzazione la vecchia collezione non esiste più;
   - collezione con l'impronta giusta ma senza alias (interrotta) → vero;
   - indici sul payload `direttiva` e `documento` presenti;
   - `cerca` con filtro restituisce solo quella direttiva; i passaggi contengono i campi del contratto; l'id di Qdrant è un UUID derivato dall'`id` del frammento.
2. Implementare `MotoreQdrant` che rispetta il protocollo `Motore` della fase 1.

### Compito 3.5. Avvio automatico

File: `src/mcp_linee_guida/server.py`, `src/mcp_linee_guida/avvio.py`, test relativi.

1. Test: durante l'indicizzazione (simulata e bloccata con un evento) la chiamata risponde `indice_non_pronto`, poi `ok`; Qdrant irraggiungibile all'avvio → tentativi per un tempo limitato e poi `errore_interno` alle chiamate, senza che il server cada.
2. Implementare: il server parte subito; un thread controlla l'impronta e, se serve, esegue estrazione, chunking, embedding e caricamento a lotti, con log di avanzamento. Comando `mcp-linee-guida-indicizza --forza` per la reindicizzazione a mano (README, decisione 0004).
3. Il motore fisso resta solo nei test; il server usa `MotoreQdrant`.

### Compito 3.6. Dockerfile completo e prova end-to-end

1. Dockerfile: dipendenze; `mcp-linee-guida-scarica` (il build fallisce se l'impronta non coincide); `mcp-linee-guida-scarica-modello`; `ENV HF_HUB_OFFLINE=1`.
2. Prova: `docker network create prova`, `docker run -d --network prova --name qdrant qdrant/qdrant:<versione>`, `docker run --network prova -e QDRANT_URL=http://qdrant:6333 -p 8002:8002 mcp_linee_guida`; durante l'indicizzazione la `curl` riceve `indice_non_pronto`; dopo, "Quanto sale al giorno?" restituisce passaggi di `sale` con sezione e pagina da confrontare con il PDF; riavvio del container → nessuna reindicizzazione (log); tempo della prima indicizzazione annotato nel README.
3. Push, PR della fase 3.

---

## Fase 4. Taratura e documentazione

### Compito 4.1. Domande di taratura

File: `mcp_linee_guida/valutazione/domande.jsonl`.

1. Bozza di 25 domande con risposta (almeno una per ciascuna parte del corpus e per i temi del rapporto: dolci, sale, grassi, cereali integrali, porzioni, etichetta, allergeni) e 12 senza risposta (6 fuori tema, 6 vicine al tema). Formato per riga: `{"domanda": ..., "direttiva": ... | null, "sezioni_attese": [...], "senza_risposta": false}`; sezioni scritte nella forma normalizzata della specifica e verificate sul PDF.
2. **Revisione di Michele** prima della taratura definitiva (punto da mettere in calendario).

### Compito 4.2. Script di misura

File: `mcp_linee_guida/valutazione/valuta.py`, comando `uv run python valutazione/valuta.py --dimensioni 250 400`.

1. Per ogni dimensione: indice temporaneo (collezione separata, non tocca l'alias), hit@1 e hit@5 sulle domande con risposta (sezione e documento attesi).
2. Con la dimensione migliore (pari merito: la più piccola): miglior punteggio per ogni domanda con e senza risposta; `SOGLIA_ASSOLUTA` = la più alta che conserva il 90% delle domande con risposta; quante domande senza risposta la superano; `MARGINE_RELATIVO` = il più piccolo che non toglie mai la sezione attesa.
3. Scrive `docs/mcp_linee_guida/taratura.md` con tabelle e valori, per la presentazione.

### Compito 4.3. Valori definitivi e documentazione

1. Prima esecuzione sulla bozza → valori provvisori nel Dockerfile (specifica §6); dopo la revisione delle domande → valori definitivi.
2. Aggiornare: specifica §3.3 e §3.5 con i valori e la misura; README del componente (comandi, tempi, limiti noti: tabelle appiattite, soglia che misura l'argomento e non la risposta, Linee guida senza indirizzo di riserva); sezione "Comandi" di `CLAUDE.md` (richiede approvazione: PR separata o insieme, con revisore).
3. Verificare che i casi di prova del rapporto legati ai documenti restino validi.
4. Push, PR della fase 4.

---

## Rischi e cosa fare

| Rischio | Segnale | Risposta |
|---|---|---|
| Nessun pacchetto precompilato per Python 3.14 | compito 3.1 | passare a 3.13 con motivazione nel README |
| Regole tipografiche diverse in qualche pagina | test `pdf` o controllo a vista | eccezione mirata per pagina in `estrai.py`, documentata |
| Prima indicizzazione troppo lenta su CPU | prova del compito 3.6 | lotti più grandi, dimensione 512 dei vettori (specifica §3.2), oppure frammenti calcolati durante il build: in quest'ultimo caso aggiornare la specifica |
| Soglia che non separa domande con e senza risposta | taratura | proporre il reranker (specifica, non obiettivi) come miglioramento, dopo confronto con Michele |
| Immagine troppo grande (modello da 1,5 GB) | build | accettato per un prototipo locale; scritto tra i limiti |
