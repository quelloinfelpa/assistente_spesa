# Specifica di `mcp_linee_guida`

- **Responsabile:** Michele Molent
- **Data:** 2026-12-01
- **Stato:** approvata da Michele Molent (2026-12-01)
- **Decisioni a monte:** 0012 e 0013 sono state approvate e unite (PR #16 e #19); resta da aggiornare la loro riga di stato in `accettata`, con una PR a parte.
- **Riferimenti:** consegna 1.1.3-1.1.6, 2.2, 2.4; decisioni [0003](../decisioni/0003-server-mcp-separati.md), [0004](../decisioni/0004-dati-versionati-e-indicizzazione-automatica.md), [0010](../decisioni/0010-stack-agente-e-mcp-prodotti.md), [0012](../decisioni/0012-formato-ricerca-linee-guida.md), [0013](../decisioni/0013-corpus-scaricato-e-indice-persistente.md); contratto [`ricerca.md`](../contratti/ricerca.md)

## 1. Scopo

Il componente rende le Linee guida CREA 2018 e una selezione del Dossier scientifico interrogabili dall'agente tramite lo strumento MCP `cerca_linee_guida`. È la base del requisito più delicato della consegna: ogni informazione tratta dai documenti va citata con documento e sezione, e la fonte deve comparire tra i risultati restituiti dallo strumento. Per questo l'obiettivo principale non è "trovare qualcosa", ma restituire **passaggi con sezione e pagina esatte**, e dichiarare apertamente quando nel corpus non c'è nulla di pertinente.

### Obiettivi

- Estrarre dai PDF testo pulito, con la sezione e la pagina corrette per ogni frammento.
- Indicizzare i frammenti in Qdrant con i metadati necessari al filtro per direttiva e alle citazioni.
- Esporre `cerca_linee_guida` esattamente come descritto nel contratto `ricerca.md`.
- Indicizzare automaticamente al primo avvio e non rifarlo finché la configurazione non cambia (0004, 0013).
- Motivare con una misura, non a sensazione, la dimensione dei frammenti e la soglia di pertinenza.

### Non obiettivi

- OCR: i PDF hanno testo nativo; le 25 pagine senza testo delle Linee guida sono copertina, pagine bianche e separatori (verificato a vista).
- Riclassificazione con un secondo modello (reranker), ricerca ibrida con parole chiave: possibili miglioramenti, da valutare solo se i casi di prova lo richiedono.
- Generare risposte: il componente restituisce passaggi, non testo riassunto.
- Interpretare la domanda (sinonimi, riscrittura): la `query` arriva già formulata dall'agente.

### Cose da evitare (anche se "funziona")

- Un frammento che attraversa due sezioni: la citazione sarebbe sbagliata.
- Un passaggio restituito con pagina o sezione sbagliate: è peggio di nessun passaggio.
- Restituire passaggi deboli pur di non dire "nessun risultato".
- Download o chiamate di rete mentre il sistema è in uso.
- Un indice costruito con impostazioni vecchie che resta in uso senza che nessuno se ne accorga.

## 2. Vincoli

- **Contratto:** formato, parametri, codici di errore, porta 8002 e trasporto streamable HTTP su `/mcp` sono fissati da `ricerca.md` e dalla 0012. Ogni modifica è un cambio di contratto.
- **Corpus e scaricamento:** fissati dalla 0013 (documenti, intervalli di pagine, impronte SHA-256, scaricamento durante il build).
- **Avvio:** `docker compose up` su una macchina pulita deve bastare; dopo il build nessuna dipendenza dalla rete (a parte LM Studio, che non riguarda questo componente).
- **Hardware:** CPU, senza GPU. Lo stesso codice deve funzionare sulle macchine dei tre membri e su quella della presentazione.
- **Stack comune (0010):** Python, uv con `pyproject.toml` e `uv.lock`, pytest, FastMCP dell'SDK ufficiale `mcp`.
- **Cartella:** tutto il codice sta in `mcp_linee_guida/`. Il servizio nel Docker Compose e il volume di Qdrant sono di Carlo: si chiedono con una Issue.

## 3. Scelte di progetto

Per ogni scelta: alternative considerate, scelta, motivo. Sono le scelte da saper spiegare alla lavagna.

### 3.1 Estrazione del testo

| Alternativa | Pro | Contro |
|---|---|---|
| Testo semplice (pdftotext, pypdf) e regole sul testo | leggero | perde dimensione e grassetto dei caratteri: nelle Linee guida i titoli si distinguono solo così |
| **PyMuPDF con regole su dimensione e stile dei caratteri** (scelta) | sezione e pagina precise; intestazioni, numeri di pagina e bibliografie si tolgono per posizione; regole spiegabili | regole specifiche per i due PDF; licenza AGPL (accettabile per un progetto didattico pubblico) |
| Analisi del layout con modelli (Docling, Unstructured) | generici, buone tabelle | PyTorch e modelli di qualche GB in più, build lento su CPU, difficili da spiegare |
| OCR con modelli (es. Unlimited-OCR) | tabelle strutturate | il testo nativo c'è già: rileggerlo da immagine aggiunge errori, perde gli stili, richiede GPU |

Le tabelle si estraggono con `find_tables()` di PyMuPDF e si convertono in Markdown. Da PyMuPDF 2.x `find_tables()` usa un piccolo modello ONNX di analisi del layout, incluso nel pacchetto (niente download, CPU, deterministico): **scelta di Michele (2026-12-01) di tenerlo acceso**, perché senza modello le tabelle senza bordi del Dossier (porzioni standard e frequenze di consumo, classi di carboidrati, lipidi per età) non vengono trovate e finiscono come righe di testo sparse. Costo: ~2,5 minuti per estrarre l'intero corpus, una volta per indicizzazione; per contenerlo `find_tables()` si chiama solo sulle pagine con almeno 3 tratti vettoriali nell'area del testo (si perdono solo sommari ed elenchi di abbreviazioni, già esclusi).

**Regole osservate sui PDF** (misurate il 2026-12-01; il costruttore le verifica e le affina):

| | Linee guida | Dossier |
|---|---|---|
| Pagine PDF | 231 | 1570 nel file (la 0013 riporta 1557: conteggio errato, gli intervalli restano validi); usate solo quelle della 0013 |
| Pagina stampata | pagina PDF − 1 | uguale alla pagina PDF (verificato sulla prima e sull'ultima pagina di ogni intervallo della 0013) |
| Titolo di direttiva | grassetto ~13,9 pt, "N. TITOLO" | dato dal capitolo (intervallo di pagine della 0013) |
| Titolo di sezione | grassetto ~11 pt, maiuscolo (es. "COME COMPORTARSI"); anche titoli numerati nel testo (es. "1. L'obesità: malattia cronica") | numerati: ~15 pt maiuscolo per il livello 1 ("1.3 ZUCCHERI E SALUTE"), ~12 pt grassetto per i livelli successivi ("1.2.2 Zuccheri Totali") |
| Corpo del testo | ~11 pt, una colonna | ~12 pt, una colonna |
| Da togliere | numero di pagina in basso | intestazione ripetuta del capitolo (anche nel margine laterale), numero di pagina |

**Gerarchia dei titoli nelle Linee guida:** tutti i titoli di sezione sono in grassetto ~11 pt, in tre forme: numerati ("1. LE ETÀ DELLA DONNA", nelle direttive divise in parti), maiuscoli ("COME COMPORTARSI", "FALSE CREDENZE…") e normali ("Ripartizione giornaliera dei pasti"). Regola: un titolo numerato è di livello 1; gli altri sono di livello 2 sotto l'ultimo titolo numerato della stessa direttiva, oppure di livello 1 se nella direttiva non ce ne sono. **Non sono titoli:** le didascalie ("Tabella 9.3 - …") e il grassetto ~10,1 pt dentro le tabelle.

**Forma di `sezione`** (scelta di Claude, coerente con l'esempio del contratto): i titoli tutti maiuscoli si riportano con la sola iniziale maiuscola ("COME COMPORTARSI" → "Come comportarsi"); la numerazione del Dossier si conserva ("1.3 Zuccheri e salute"); il resto si lascia com'è scritto. La stessa forma si usa nelle sezioni attese di `domande.jsonl`.

**Intervalli che finiscono a metà pagina:** le parti della 0013 limitate a una sezione (cap. 10 §4, cap. 12 §7 e §8) si fermano al titolo della sezione successiva anche se è sulla stessa pagina; per esempio la pagina 1445 contiene già l'inizio della §9, da escludere.

**Bibliografie escluse:** dal titolo "Bibliografia" o "Riferimenti bibliografici" (e simili) fino al titolo successivo di pari livello, il testo non si indicizza. Nelle parti scelte del Dossier ci sono circa 53 pagine con bibliografia su 334.

**Direttiva di ogni pagina:**
- Linee guida: dal titolo di direttiva più recente; le pagine prima della direttiva 1 e le premesse ai gruppi di direttive hanno direttiva `null` (contratto, sezione "Direttive").
- Dossier: dall'intervallo di pagine della 0013.

**Regole verificate sui PDF nella fase 2 (2026-12-01)**, che precisano o correggono quelle sopra. Il codice è in `estrai.py`, i valori sono controllati dai test marcati `pdf`.

- **Gerarchia del Dossier, corretta:** i titoli hanno tre stili, non due. DIN ~20 pt è il livello 1 ("1. Carboidrati e zuccheri: definizioni", ma anche "Premessa", "Stato dell'arte", "Bibliografia"); DIN ~15 pt è il livello 2 ("1.3 Zuccheri e salute"); grassetto ~12 pt è il livello 3 o più profondo, secondo la numerazione ("1.2.2 Zuccheri Totali"). Quindi "1.3 Zuccheri e salute" ha percorso `["1. Carboidrati e zuccheri: definizioni", "1.3 Zuccheri e salute"]`: non sta sotto "1.2.x". La `sezione`, cioè l'ultimo elemento, è quella attesa.
- **Forma di `sezione`:** "com'è scritto" vale anche per le iniziali maiuscole del Dossier ("1.2.2 Zuccheri Totali"). Le sigle dentro i titoli tutti maiuscoli diventano minuscole ("Indagine minisal-gircsi"): è un limite accettato della regola.
- **Linee guida, pagine estratte:** dalla pagina stampata 11 (Presentazione) alla 229. Copertina, crediti e indice restano fuori (`corpus.toml`).
- **Linee guida, casi particolari:**
  - "COME COMPORTARSI" è un titolo anche quando non è in grassetto (direttiva 12);
  - un riquadro che `find_tables()` legge come tabella a una sola colonna è testo, non una tabella (direttiva 3);
  - le pagine con la tabella girata di 90° (131-141 e Dossier 664, 666, 681) si leggono ruotate e se ne tiene solo la tabella con la didascalia;
  - alcuni titoli hanno cifre con codifica rotta ("ϰ." per "4."), che si correggono;
  - il testo tra il titolo di una direttiva e il primo titolo di sezione ha come `sezione` il titolo della direttiva ("10. Consigli speciali per…").
- **Elenchi:** sono voci le righe che iniziano con un simbolo (•, , trattino seguito da spazio, "o" per i sotto-elenchi) o con "1." / "1)" dopo una frase conclusa.
- **Paragrafi:** nelle Linee guida si separano per stacco verticale, nel Dossier per rientro della prima riga. Un paragrafo continua nella pagina successiva se non finisce con un segno di fine frase.
- **Confini delle parti del Dossier (`corpus.toml`):** la §7 del cap. 12 inizia a pagina **1416** (la 1415 è ancora la fine della §6, una figura sui nitriti) e la §8 finisce alla 1444 (la 1445 inizia con il titolo della §9). Gli intervalli della 0013 restano validi: a escludere quelle pagine bastano `inizio_dal_titolo` e `fine_al_titolo`.
- **Esclusioni:** oltre alle bibliografie si escludono sommari, indici, abbreviazioni, sitografie e gli elenchi "Banche dati consultate" e "Keywords adoperate". Nel Dossier si esclude anche il testo prima del primo titolo di una parte (copertina del capitolo con gli autori). Una pagina fatta per almeno il 60% di riferimenti bibliografici si salta anche senza titolo, ma i suoi titoli si leggono, per non perdere l'inizio della sezione successiva.
- **Margini:** si scartano le righe sopra il 7,5% dell'altezza (intestazioni, che nelle pagine orizzontali del Dossier stanno a ~6,6%) e sotto il 93%; le righe di sole cifre sotto l'85% (numero di pagina del Dossier, a ~92%); il testo oltre l'88% della larghezza (margine laterale del Dossier); le righe sotto 8,5 pt (etichette dei grafici).
- **Limiti noti:**
  - nella direttiva 10 i sottogruppi senza numero ("Gli anziani", "Gli sportivi e gli atleti") stanno allo stesso livello di "Come comportarsi", come vuole la regola a due livelli. La `sezione` resta corretta, ma il percorso dei consigli per anziani e sportivi è "2. Le età della crescita › Come comportarsi";
  - le tabelle senza bordi possono avere celle accorpate;
  - qualche carattere di font simbolici esce sbagliato ("1Ò4" nelle formule chimiche).

### 3.2 Modello di embedding

**Scelta: EmbeddingGemma 2** (`google/embeddinggemma-2`), solo la parte testuale, vettori a 768 dimensioni.

| Caratteristica | Valore | Conseguenza |
|---|---|---|
| Licenza e accesso | Apache 2.0, non soggetto a richiesta di accesso | il build lo scarica senza account né token |
| Lingue | oltre 100, italiano compreso | adatto a domande e testi in italiano (la scheda non riporta punteggi specifici per l'italiano: lo verifica la taratura, §3.5) |
| Lunghezza massima | 8192 token | nessun frammento viene troncato |
| Dimensioni | 768, riducibili a 512/256/128 | con ~1200 frammenti non serve ridurre |
| Peso | ~1,5 GB su disco (include le parti per immagini e audio) | immagine più grande; in memoria si carica solo la parte testuale (~270 M parametri) |
| Precisione numerica | bfloat16 o float32, **mai float16** (produce vettori errati senza errori) | su CPU si usa float32 |
| Prefissi | domanda: `task: search result \| query: {query}`; documento: `title: {titolo} \| text: {testo}` | il titolo del documento è "titolo direttiva › percorso della sezione", così il vettore sa di che argomento parla il frammento |

Similarità: coseno, con vettori normalizzati.

**Verificato nella fase 3 (2026-12-01).**
- Revisione fissata `f9972ac` (28/10/2026): entra nell'impronta, così un aggiornamento del modello su Hugging Face non cambia i vettori di nascosto.
- Caricato con `config_kwargs={"vision_config": None, "audio_config": None}` e `dtype=float32`: 271 M parametri in memoria. Il processore del modello richiede comunque Pillow e torchvision anche senza le parti per immagini e video: sono nelle dipendenze (torchvision dall'indice solo CPU, pochi MB).
- Servono `sentence-transformers` ≥ 6.1 e una versione di `transformers` che conosca l'architettura `embedding_gemma2` (usata la 5.24). Python 3.14 va bene: PyTorch 2.15 CPU ha pacchetti precompilati per Linux.
- Velocità su CPU (portatile di sviluppo): circa 0,8 s per frammento da ~400 token, quindi la prima indicizzazione dura una quindicina di minuti; il caricamento del modello circa 10 s.

### 3.3 Divisione in frammenti (chunking)

| Alternativa | Pro | Contro |
|---|---|---|
| Blocchi di lunghezza fissa | semplice | un frammento può stare a cavallo di due sezioni: citazione ambigua |
| Un frammento per paragrafo | confini naturali | negli elenchi "COME COMPORTARSI" ogni voce è un paragrafo di una riga: centinaia di frasi isolate senza contesto; nel Dossier alcuni paragrafi superano le 400 parole |
| **Paragrafi raggruppati dentro la sezione** (scelta) | citazioni sempre esatte; frammenti di senso compiuto | dimensioni un po' variabili |
| Divisione "semantica" con embedding | segue l'argomento | dimensioni imprevedibili, costosa, difficile da spiegare e riprodurre |

**Regole:**
1. L'unità minima è il paragrafo (o la voce di un elenco).
2. Si raggruppano paragrafi consecutivi **della stessa sezione** fino alla dimensione obiettivo; un frammento non attraversa mai un titolo di sezione.
3. Un paragrafo più lungo del massimo si divide tra una frase e l'altra.
4. Sovrapposizione: il frammento successivo ripete l'ultimo paragrafo del precedente se è breve, altrimenti le sue ultime frasi, per un massimo indicativo del 15% della dimensione obiettivo.
5. Le voci di un elenco restano insieme finché stanno nel massimo; l'eventuale frase che introduce l'elenco resta con le prime voci.
6. Ogni tabella è un frammento a sé (tipo `tabella`) con la sua didascalia; se supera il massimo si divide per righe ripetendo l'intestazione.
7. Frammenti troppo corti (indicativamente sotto 30 token) si uniscono al precedente della stessa sezione; se non c'è, restano da soli.
8. La lunghezza si misura in token del tokenizer di EmbeddingGemma.

**Dimensione: ~400 token** (massimo ~500). I candidati erano ~250 e ~400 token, da confrontare con la prova del §3.5. L'11/12 Michele ha deciso di non fare il confronto: ogni indice richiede circa 20 minuti su CPU, e con 400 token la ricerca trova già la sezione giusta tra i primi 5 risultati in tutte le 49 domande con risposta della taratura (hit@5 100 %, hit@1 82 %, `taratura.md`). Il confronto con 250 token resta un miglioramento possibile, non misurato. Con il tokenizer vero l'indice ha 1210 frammenti.

Motivo dei limiti: il modello locale riceve `k` passaggi (5 se non indicato): con ~400 token sono ~2000 token di contesto, compatibili con un modello piccolo in LM Studio; sotto ~200 token i frammenti diventano frasi isolate.

**Stima:** corpus di ~245.000 parole (~400.000 token), quindi ~1000-1600 frammenti.

**Prima misura (fase 2, 2026-12-01)**, con i token stimati come parole / 0,75 in attesa del tokenizer vero. Il corpus estratto ha ~214.000 parole in ~2100 blocchi.

| Dimensione | Frammenti (LG + Dossier) | Mediana | Oltre il massimo |
|---|---|---|---|
| 400 | 1024 (527 + 497) | 315 | 0 |
| 250 | 1522 (796 + 726) | 209 | 6 tabelle |

Dettagli di applicazione delle regole:
- **Righe di tabella:** una riga non si divide. Con celle lunghissime (tabelle 11.x delle Linee guida) il pezzo può superare il massimo, ma resta molto sotto il limite del modello.
- **Sovrapposizione:** si omette se farebbe superare il massimo.
- **Frase introduttiva di un elenco:** passa con le prime voci solo se ci sta.
- **Pagina dei pezzi:** un paragrafo diviso tra frasi porta in ogni pezzo la pagina in cui inizia il paragrafo. Lo scarto possibile è di una pagina, solo per i paragrafi più lunghi del massimo.

**Con il tokenizer vero (fase 3, 2026-12-01):** a 400 token i frammenti sono **1210** (2121 blocchi), non i 1024 della stima a parole: in italiano EmbeddingGemma produce più token di quanti ne preveda il rapporto 0,75 parole per token. La dimensione resta provvisoria fino alla taratura.

### 3.4 Qdrant: collezione e metadati

- Una collezione, distanza coseno, vettori da 768.
- **Indici sul payload** (tipo keyword) per `direttiva` e `documento`.
- Il filtro `direttiva` del contratto diventa un filtro esatto su `direttiva`.

**Payload di ogni frammento:**

| Campo | Tipo | Note |
|---|---|---|
| `id` | testo | stabile tra un'indicizzazione e l'altra a parità di configurazione (es. `lg-p0187-02`: documento, pagina, progressivo); va anche convertito in un id valido per Qdrant (es. UUID derivato) |
| `testo` | testo | pulito, senza prefisso; è quello restituito e citato |
| `documento` | testo | uno dei due valori del contratto |
| `direttiva` | testo o null | identificatore del contratto |
| `titolo_direttiva` | testo o null | |
| `sezione` | testo | ultimo elemento di `percorso_sezione` |
| `percorso_sezione` | elenco di testi | titoli dal livello più alto al più basso |
| `pagina`, `pagina_fine` | interi | pagine stampate di inizio e fine |
| `url` | testo | PDF pubblico con `#page=` (pagina del file PDF, non quella stampata) |
| `tipo` | testo | `testo`, `elenco` o `tabella` |
| `ordine` | intero | posizione del frammento nel documento |

**Persistenza e impronta (0013):**
- L'impronta è lo SHA-256 di: impronte dei PDF, intervalli di pagine, regole e parametri di chunking, nome e revisione del modello di embedding, dimensione dei vettori.
- All'avvio: se esiste una collezione **completa** con l'impronta attuale, si usa; altrimenti si indicizza da capo.
- "Completa" significa che l'indicizzazione è arrivata in fondo: un'indicizzazione interrotta (container fermato a metà) non deve essere scambiata per buona. Come registrare impronta e completamento (nome della collezione, alias di Qdrant, collezione di servizio) è lasciato al costruttore, purché valgano queste due regole e le collezioni vecchie vengano cancellate.
- Durante l'indicizzazione il server è già in ascolto e `cerca_linee_guida` risponde `indice_non_pronto`.

**Come sono registrati impronta e completamento (scelta della fase 3):**
- ogni indicizzazione scrive in una collezione nuova `linee_guida_<primi 12 caratteri dell'impronta>_<suffisso casuale>`;
- l'alias `linee_guida`, su cui si fanno le ricerche, si sposta sulla nuova collezione **solo a indicizzazione finita**: l'indice è completo e aggiornato se e solo se l'alias punta a una collezione con l'impronta attuale. Una collezione interrotta non ha l'alias, quindi al riavvio si ricomincia;
- finita l'indicizzazione si cancellano tutte le altre collezioni `linee_guida_*`;
- il suffisso casuale serve alla reindicizzazione forzata (`mcp-linee-guida-indicizza --forza`): con la stessa impronta la collezione in uso non si tocca e continua a rispondere finché la nuova non è pronta. Il piano prevedeva il solo nome con l'impronta, che in quel caso avrebbe cancellato l'indice in uso.

**Cosa entra nell'impronta, oltre a quanto detto sopra:** il codice di `estrai.py` e `frammenta.py` (fine riga normalizzati). Le regole di estrazione e di chunking stanno lì, e un numero di versione da aumentare a mano si dimentica; il prezzo è che anche una modifica solo estetica di quei due file fa reindicizzare. Restano fuori soglia e margine (si applicano dopo la ricerca) e gli indirizzi dei PDF (il contenuto è garantito dall'impronta del file).

**Qdrant irraggiungibile:** per i primi 120 s le chiamate ricevono `indice_non_pronto`, poi `errore_interno`; i tentativi continuano ogni 5 s e, quando Qdrant torna, il server prosegue da solo (indicizza se serve e diventa pronto).

### 3.5 Soglia di pertinenza e taratura

| Alternativa | Pro | Contro |
|---|---|---|
| Soglia scelta a occhio | immediata | indifendibile; la scala del coseno dipende dal modello |
| Soglia assoluta tarata sui dati | un numero motivato da una misura | da ricalcolare se cambiano modello o chunking |
| **Soglia assoluta tarata più taglio relativo** (scelta) | evita che 1 passaggio buono arrivi con 4 mediocri | un secondo parametro da tarare |
| Reranker | giudica meglio la pertinenza | un altro modello, ricerche più lente su CPU |

**Regola di ricerca:**
1. Si cercano in Qdrant i migliori `k` frammenti (con il filtro, se c'è).
2. Si scartano quelli con punteggio sotto `SOGLIA_ASSOLUTA`.
3. Si scartano quelli con punteggio inferiore al migliore di oltre `MARGINE_RELATIVO`.
4. Se non resta nulla: errore `nessun_risultato` con `miglior_punteggio` (contratto).

**Insieme di taratura** (`mcp_linee_guida/valutazione/domande.jsonl`, versionato):
- 20-30 domande con risposta nel corpus, ciascuna con direttiva e sezione attese (una o più sezioni accettabili);
- 10-15 domande senza risposta: fuori tema (es. "ricetta del tiramisù", "migliore marca di pasta") e vicine al tema ma non coperte (es. "dosi di vitamina D in menopausa");
- domande scritte come le farebbe un utente, non copiate dal testo; una bozza la prepara il costruttore, la versione finale la rivede Michele.

**Misure** (script `valutazione`, rieseguibile, risultati salvati in `docs/mcp_linee_guida/taratura.md`):
- per ogni dimensione di frammento: percentuale di domande con risposta in cui la sezione attesa è tra i primi 5 risultati (hit@5) e tra i primi 1 (hit@1); si sceglie la dimensione con hit@5 maggiore, a pari merito la più piccola;
- con la dimensione scelta: distribuzione del miglior punteggio per domande con e senza risposta, divise in fuori tema e vicine al tema;
- `SOGLIA_ASSOLUTA` sta **a metà tra la domanda fuori tema con il punteggio più alto e la domanda con risposta con il punteggio più basso**; si riporta quante domande senza risposta la superano;
- `MARGINE_RELATIVO` è il più piccolo che non toglie la sezione attesa in nessuna domanda con risposta, più un centesimo di scorta.

**Perché questo criterio** (deciso da Michele l'11/12, al posto del "90 % delle domande con risposta" scritto prima). La misura mostra tre gruppi:
- le domande fuori tema (bicicletta, treni, calcio) prendono al massimo 0,64;
- le domande con risposta prendono almeno 0,735;
- le domande vicine al tema senza risposta (alghe, insetti, vitamina D in menopausa) stanno tra 0,60 e 0,76, mescolate con quelle con risposta.

Il terzo gruppo nessuna soglia lo può separare, perché il punteggio dice se un testo parla dello stesso argomento, non se contiene la risposta. Alla soglia resta quindi un compito solo: fermare le domande che non c'entrano. Il criterio del 90 % spingeva la soglia a 0,75, e così si perdevano tre domande con risposta, tra cui la query vera del caso di prova sul sale ("quanto sale al giorno consigliano", 0,738): l'agente avrebbe detto che i documenti non ne parlano. Con una soglia a ridosso della domanda di prova peggiore (0,73) il valore si sarebbe adattato alle domande di questo file, e una domanda vera formulata in modo un po' diverso sarebbe rimasta fuori. A metà del vuoto tra i due gruppi c'è spazio da entrambe le parti.

Le domande di taratura comprendono anche le query che l'agente ha scritto davvero nei casi di prova del 5/12 e altre query brevi nello stesso stile: il modello non passa allo strumento la domanda dell'utente, ma poche parole chiave, che prendono punteggi più bassi delle frasi complete.

**Valori (11/12):** `SOGLIA_ASSOLUTA` 0,69 (tra 0,642 e 0,735), `MARGINE_RELATIVO` 0,05 (minimo misurato 0,04). Nessuna domanda con risposta persa; 0 domande fuori tema su 8 e 8 vicine al tema su 10 superano la soglia. Tabelle complete e confronto con altre soglie in `taratura.md`.

**Limite noto, da comunicare all'agente:** la soglia misura se un passaggio parla dell'argomento, non se risponde alla domanda. Una domanda vicina al tema ma non coperta può superarla, e la taratura conferma che succede spesso (8 su 10). La seconda difesa sta nel prompt dell'agente (di Emanuele, regola 4): se i passaggi non rispondono, dichiarare l'assenza di evidenze.

## 4. Strumento MCP

- Server FastMCP (SDK `mcp`), streamable HTTP, `/mcp`, porta 8002, come `mcp_prodotti`.
- Parametri, risultato ed errori **esattamente** come `ricerca.md`.
- La **descrizione dello strumento** per il modello dice cosa contiene il corpus, che `direttiva` è facoltativa, e riporta l'elenco degli identificatori con il titolo breve (il modello la legge per decidere argomenti e filtri).
- **Direttiva come numero** (Issue #44, 11/12). Nei casi di prova il modello ha passato `"7"` invece di `sale`, leggendo la numerazione nella descrizione. Ci sono due rimedi insieme: lo schema dei parametri elenca gli identificatori in un `enum` (il tipo resta testo, così un valore sbagliato arriva al codice e riceve `direttiva_inesistente` invece di un errore MCP), e il server accetta il numero della direttiva nelle Linee guida come sinonimo dell'identificatore. In `dati.direttiva` torna l'identificatore.
- Ogni eccezione imprevista diventa `errore_interno`, senza far cadere il server.
- La domanda si codifica con il prefisso `task: search result | query: `.

## 5. Struttura della cartella (indicativa)

```
mcp_linee_guida/
  Dockerfile
  pyproject.toml, uv.lock, .python-version
  README.md                 # come si avvia, si reindicizza, si tara; limiti noti
  corpus.toml               # indirizzi, impronte, intervalli di pagine, direttive (0013)
  src/mcp_linee_guida/
    configurazione.py       # variabili d'ambiente e corpus.toml
    scarica.py              # scaricamento con verifica SHA-256 (eseguito nel build)
    estrai.py               # PyMuPDF: blocchi di testo con stile, pagina, sezione
    frammenta.py            # chunking
    embedding.py            # EmbeddingGemma 2, prefissi
    indice.py               # Qdrant: impronta, creazione, caricamento, ricerca
    ricerca.py              # soglie e formato del contratto
    server.py               # FastMCP
  valutazione/
    domande.jsonl
    valuta.py
  tests/
```

## 6. Configurazione (variabili d'ambiente)

| Variabile | Predefinito | Uso |
|---|---|---|
| `MCP_LINEE_GUIDA_HOST` | `127.0.0.1` (nell'immagine `0.0.0.0`) | come `mcp_prodotti` |
| `MCP_LINEE_GUIDA_PORT` | `8002` | contratto |
| `QDRANT_URL` | `http://qdrant:6333` | |
| `SOGLIA_ASSOLUTA` | `0.69` | §3.5, taratura dell'11/12 |
| `MARGINE_RELATIVO` | `0.05` (differenza di punteggio) | §3.5, taratura dell'11/12 |
| `DIMENSIONE_FRAMMENTO` | `400` | §3.3; cambia l'impronta |

Fino all'11/12 i valori erano provvisori (soglia 0,3, margine 0,10): la soglia non scartava nulla, perché con questo modello anche le domande fuori tema prendono 0,59-0,64 (Issue #44). Soglia e margine non entrano nell'impronta: cambiarli non fa reindicizzare.

## 7. Build e avvio

**Build dell'immagine:**
1. dipendenze con `uv sync --frozen`; PyTorch nella variante **solo CPU** (la variante con CUDA aggiunge GB inutili);
2. `scarica.py` scarica i PDF e ne verifica l'impronta: se non coincide, il build fallisce con un messaggio che dice quale file e quale indirizzo;
3. scaricamento del modello di embedding nella cache dell'immagine; all'esecuzione la libreria lavora offline (es. `HF_HUB_OFFLINE=1`).

**Avvio del container:**
1. il server MCP parte subito;
2. in parallelo: controllo dell'impronta; se serve, estrazione, chunking, embedding e caricamento in Qdrant; fino alla fine, `indice_non_pronto`;
3. Qdrant non raggiungibile all'avvio: si riprova per un tempo limitato, poi le chiamate rispondono `errore_interno` finché non torna.

**Comandi da documentare nel README** del componente e in `CLAUDE.md` (sezione Comandi): test, indicizzazione forzata, taratura, avvio locale senza Docker.

**Da chiedere a Carlo (Issue):** servizi `qdrant` (immagine ufficiale con versione fissata, volume con nome su `/qdrant/storage`) e `mcp_linee_guida` (porta 8002, `QDRANT_URL`, dipende da `qdrant`); un controllo di salute che consideri il servizio vivo anche durante l'indicizzazione.

## 8. Verifica

**Test automatici (pytest), senza rete né modello vero:**
- `ricerca`: soglie, margine, filtro, ogni codice di errore e forma del risultato conforme al contratto (con un embedding finto e Qdrant in memoria o simulato);
- `frammenta`: nessun frammento attraversa due sezioni; limiti di dimensione; elenchi e tabelle; sovrapposizione;
- `estrai`: su poche pagine campione dei PDF (test saltati se i PDF non sono presenti): titolo di direttiva, sezioni, pagina stampata, assenza di intestazioni e bibliografie;
- impronta: cambia se cambia un parametro, non cambia altrimenti.

**Controlli a mano, scritti nel README:** elenco di frammenti a campione con sezione e pagina confrontate con il PDF; chiamata dello strumento con un client MCP generico (0003).

**Taratura (§3.5)** prima di fissare dimensione e soglia; i casi di prova del rapporto (quesito sui documenti, privo di evidenze, errore) devono restare validi.

## 9. Ordine di lavoro

La pianificazione prevedeva lo scheletro per il 30/11 e il componente reale per il 4/12. Per non bloccare l'integrazione:
1. **scheletro:** server MCP conforme al contratto con passaggi fissi, Dockerfile, Issue a Carlo per il Compose;
2. scaricamento, estrazione e chunking, con test;
3. embedding, Qdrant, impronta, avvio automatico;
4. taratura, scelta di dimensione e soglie, aggiornamento di questa specifica e del README.

## 10. Lasciato al costruttore

- Le soglie esatte delle regole tipografiche (dimensioni, margini delle intestazioni), da verificare sui PDF.
- Come registrare impronta e completamento in Qdrant (§3.4).
- Formato dell'`id` stabile, purché rispetti il contratto.
- Versioni delle librerie e della versione di Python (0010 usa 3.14; se PyTorch o PyMuPDF non hanno pacchetti precompilati per Linux, si usa 3.13 e si scrive il motivo nel README).
- Struttura interna dei moduli.
