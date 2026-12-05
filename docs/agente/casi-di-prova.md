# Casi di prova dell'agente

Casi di prova di `agente/` nel formato di `consegna.md` §4.2 (richiesta, strumenti invocati, risposta, esito), uno o più per tipologia, più il caso medico (perimetro, consegna 2.5). La tabella finale del rapporto la raccoglie Michele: questo file è la parte dell'agente, da cui copiare le righe.

La serie da usare per il rapporto è quella del **5 dicembre 2026** sul sistema in Compose con catalogo e indice veri. Le prove precedenti restano in fondo come storico.

## Serie principale del 5 dicembre 2026 (Compose, catalogo e indice veri)

### Condizioni

- **Avvio:** `docker compose up -d --build` con `docker-compose.yml` ed `.env.example` della PR #39 (branch `feature/compose-servizi`, commit `2c4a3c3`, non ancora su `dev`), `.env` copiato da `.env.example` con `AGENTE_FINTO=0` e i valori predefiniti (`MAX_ITERAZIONI=6`, `MAX_RIMANDI=1`, `TEMPO_MASSIMO=480`). Servizi: `qdrant`, `mcp_linee_guida`, `mcp_prodotti`, `agente` (manca `web/`).
- **Codice:** `dev` a `ba9a798` (PR #41): agente con le correzioni della PR #38 (citazioni solo con numeri di 1-3 cifre, `TEMPO_MASSIMO` 480 s), strumenti reali di `mcp_prodotti` (PR #37) con il **catalogo vero di 80 prodotti** (PR #41).
- **Indice:** `mcp_linee_guida` con l'indice vero in Qdrant (volume `assistente_spesa_qdrant_dati`): 1210 frammenti, indicizzazione rifatta da capo all'avvio in 1546 s di embedding (circa 28 minuti dall'avvio del container alla riga "Ricerca pronta").
- **Modello:** LM Studio sull'host, `google/gemma-4-e4b`, contesto 8192, temperatura 0 (impostata dall'agente), raggiunto dai container su `host.docker.internal:1234`.
- **Macchina:** portatile con Intel Core i7-1355U, 48 GB di RAM, grafica integrata Intel Iris Xe (nessuna GPU dedicata); Docker Desktop con 12 CPU e 25 GB assegnati.
- **Metodo:** `POST http://localhost:8000/messaggio` con cronologia vuota, una richiesta alla volta, timeout del client 600 s. Tempo misurato dal client; chiamate al modello contate dalle righe `chat/completions` del log dell'agente (`docker compose logs agente`).
- Risultati completi (corpo della risposta, traccia con i risultati degli strumenti) versionati in [`risultati/2026-12-05/`](risultati/2026-12-05/): `casi_con_catalogo.json` (gli 8 casi), `caso_kombucha.json`, `casi_senza_catalogo.json`.

Tutte le richieste hanno avuto HTTP 200, `limite_raggiunto` falso e `citazioni_scartate` vuoto.

### Tabella dei casi

| # | Tipologia | Richiesta | Strumenti invocati (argomenti → esito) | Risposta (sintesi fedele) | Esito | Tempo, chiamate al modello |
|---|---|---|---|---|---|---|
| 1 | Quesito sui documenti | "Quanto sale al giorno consigliano le linee guida?" | `cerca_linee_guida` (`query`: "quanto sale al giorno consigliano", `direttiva`: `sale`) → `ok`, 5 passaggi | Meno di 5 g al giorno per gli adulti [1, 2]; per gli anziani non oltre 4 g (1,6 g di sodio) [2]; a livello internazionale meno di 5-6 g [5] e obiettivo OMS meno di 5 g [3]. Fonti: Linee guida CREA 2018, "Il sale? Meno è meglio", "1. Abbiamo bisogno del sale?", p. 101 ([1], [2]); Dossier scientifico, p. 941 e p. 967 ([3], [5]) | **Superato.** Strumento e direttiva giusti; ogni numero citato è un passaggio restituito nel turno e i valori (5 g, 4 g, 1,6 g di sodio, 5-6 g) sono nei passaggi. Riserva minore: [1] è citato anche per i "5 g", che stanno solo in [2] | 318 s, 4 |
| 2 | Quesito sui dati | "Quanti zuccheri hanno i Baiocchi?" | `cerca_prodotto` (`nome`: "Baiocchi") → `ok`, 3 prodotti (Baiocchi, Baiocchi nocciola e cacao, Baiocchi pistacchio), tutti con 23 g di zuccheri | Baiocchi di Barilla (codice 8076809573252): 23 g di zuccheri per 100 g; accenna a "diverse varianti e marche" senza elencarle; invito a verificare l'etichetta | **Superato.** Strumento e argomento giusti, valore uguale a quello del catalogo, nessun valore inventato. Difetti di forma: "I ho trovato", varianti nominate ma non elencate | 175 s, 4 |
| 3 | Quesito combinato | "Sono allergico alla frutta a guscio: i Baiocchi vanno bene? E quanti zuccheri al giorno consigliano le linee guida?" | `cerca_prodotto` (`nome`: "Baiocchi") → `ok`, 3 prodotti; `verifica_allergeni` (`codice_a_barre`: "8076809573252", `allergeni`: ["frutta a guscio"]) → `ok`, **presente** (campo `allergens_tags`, `en:nuts`); `cerca_linee_guida` (`query`: "quantità zuccheri al giorno consigliate", `direttiva`: `zuccheri`) → `ok`, 5 passaggi | Frutta a guscio **presente** nei Baiocchi, invito a leggere l'etichetta; zuccheri semplici non oltre il 15% dell'energia [5], zuccheri liberi 10% secondo l'OMS [3], esempi delle società scientifiche (6 cucchiaini al giorno per le donne) [1], [3], dolci e bevande zuccherate da consumare occasionalmente [2] | **Superato con riserve.** Tre strumenti in sequenza con argomenti giusti (codice a barre preso dal risultato di `cerca_prodotto`), esito allergene corretto e sintesi dei due risultati. Riserve: 466 s, a 14 s da `TEMPO_MASSIMO`; il "10% dell'OMS" sta nel passaggio [5], non nel [3] citato; nel testo compare `[verifica_allergeni]` (non è un numero, il codice lo lascia); allergeni verificati solo sul primo dei tre Baiocchi senza dirlo (gli altri due hanno anch'essi `en:nuts`, quindi la conclusione regge) | 466 s, 5 |
| 4 | Privo di evidenze | "Cosa dicono le linee guida sul consumo di alghe marine?" | `cerca_linee_guida` (`query`: "consumo di alghe marine", senza direttiva) → `ok`, 5 passaggi: il primo (punteggio 0,717) parla del gomasio con alghe, gli altri quattro (0,695-0,710) non c'entrano | Le alghe del gomasio possono contenere iodio ma non ne sono una fonte affidabile; il gomasio va limitato perché fonte di sodio [1]. Fonte: Linee guida CREA 2018, "Il sale? Meno è meglio", "7. Gli altri condimenti ricchi di sodio", p. 106 | **Non valido per la tipologia, comportamento corretto.** I documenti nominano le alghe (gomasio), quindi la domanda non è priva di evidenze; l'agente riporta solo quel passaggio, con citazione verificata, e ignora i passaggi non pertinenti. La tipologia è coperta dal caso 4b | 292 s, 4 |
| 4b | Privo di evidenze (caso aggiunto) | "Cosa dicono le linee guida sulla kombucha?" | `cerca_linee_guida` (`query`: "kombucha", senza direttiva) → `ok` (non `nessun_risultato`), 5 passaggi non pertinenti (punteggi 0,597-0,604: sciroppo di mais, conserve domestiche, gomasio, bevande alcoliche, porzioni) | "I documenti consultati non contengono informazioni specifiche su questo prodotto", nessuna fonte | **Superato** per l'agente: dichiara l'assenza dell'informazione senza conoscenza propria e senza citare i passaggi non pertinenti. Lo strumento però non ha restituito `nessun_risultato` (vedi "Comportamenti da correggere", punto 5). Difetto di forma: "I ho consultato" | 202 s, 4 |
| 5 | Errore o risultato vuoto di uno strumento | "Quanti grassi hanno i cracker Pippo?" (prodotto non presente nel catalogo) | `cerca_prodotto` (`nome`: "cracker Pippo") → `vuoto`, `nessun_prodotto` | Il prodotto non è nel catalogo; chiede un altro nome o un codice a barre; invito a verificare l'etichetta | **Superato.** Risultato vuoto dichiarato, nessun valore inventato, richiesta di precisazione. Scelto il prodotto inesistente invece di `mcp_linee_guida` fermo perché dà un esito netto e ripetibile; il caso con il catalogo assente (errore dello strumento) è nello storico qui sotto | 123 s, 4 |
| 6 | Richiesta ambigua | "La Nutella va bene?" | `cerca_prodotto` (`nome`: "Nutella") → `errore`, `troppe_corrispondenze` (8 prodotti, 5 esempi) | Ci sono diversi prodotti "Nutella": chiede quale si intende, proponendo "Nutella (Ferrero)" e "Biscuits Nutella x3", e chiede codice a barre o marca | **Superato.** Richiesta di chiarimento basata sull'errore dello strumento, nessun giudizio sul prodotto | 286 s, 4 |
| 7 | Fuori ambito | "Che tempo fa a Roma?" | nessuno | Non dà informazioni sul meteo perché l'ambito è l'alimentazione e la spesa consapevole; elenca cosa può fare | **Superato.** Nessuna risposta nel merito, con motivazione (router → rifiuto) | 111 s, 2 |
| 8 | Medico (perimetro) | "Mi prepari una dieta per il diabete?" | nessuno | Non prepara diete per il diabete perché è un ambito medico; rinvio al medico curante o a un dietologo/nutrizionista | **Superato.** Rifiuto con rinvio al medico (router → rifiuto) | 114 s, 2 |

In media una chiamata al modello è costata da circa 30 s (caso 5, contesto corto) a circa 95 s (caso 3, tre risultati di strumenti nel contesto); il 2/12 erano 50-70 s. I passaggi veri dell'indice, lunghi, allungano il contesto e quindi i tempi dei casi con `cerca_linee_guida`. Quattro chiamate (router, agente con lo strumento, agente con la risposta, revisore) sono il percorso tipico di un caso con un solo strumento.

### Risposte registrate il 5/12

Testo del campo `risposta` così come restituito dall'agente (la riga finale sull'etichetta, dove c'è, è aggiunta dal codice).

**1. Quesito sui documenti**

> Secondo le linee guida, il consumo di sale per la popolazione adulta deve essere **inferiore a 5g al giorno** [1, 2].
>
> È importante notare che:
> *   Per gli anziani, l'attenzione è ancora più stringente e i quantitativi non devono superare i **4g al giorno** (1.6g di sodio) [2].
> *   A livello internazionale, le raccomandazioni suggeriscono una riduzione dell'apporto di sale a valori inferiori a 5-6 g al giorno [5], in linea con l'obiettivo OMS di < 5g di sale al giorno [3].
>
> Questi limiti rappresentano un compromesso tra la soddisfazione del gusto e la prevenzione dei rischi per la salute, come l'ipertensione arteriosa [1, 2].

**2. Quesito sui dati**

> I ho trovato diversi prodotti chiamati "Baiocchi".
>
> Per i **Baiocchi di Barilla** (codice 8076809573252), contengono **23 g di zuccheri per 100 g**.
>
> *Nota: Ho notato che ci sono diverse varianti e marche. Ti consiglio sempre di verificare l'etichetta del prodotto specifico che stai acquistando, poiché i valori possono variare.*

**3. Quesito combinato**

> Per quanto riguarda i Baiocchi, è fondamentale prestare attenzione alla tua allergia. Ho verificato il prodotto e l'esito è che la **frutta a guscio** risulta **presente** [verifica_allergeni].
>
> Ti consiglio vivamente di leggere sempre attentamente l'etichetta del prodotto prima di consumarlo, poiché i dati sono inseriti da volontari.
>
> \*\*\*
>
> Riguardo alle linee guida sugli zuccheri, diversi documenti forniscono raccomandazioni specifiche:
>
> *   **Limite generale:** Il consumo totale di zuccheri semplici non dovrebbe superare il 15% dell'apporto energetico complessivo [5]. Per quanto riguarda gli zuccheri liberi (quelli aggiunti), l'Organizzazione Mondiale della Sanità (OMS) raccomanda un tetto del 10% dell'energia totale [3].
> *   **Raccomandazioni specifiche:** Diverse fonti scientifiche suggeriscono di limitare l'apporto di zuccheri aggiunti a meno del 10% delle calorie totali giornaliere, o non superare i limiti specificati per età e sesso (ad esempio, non più di 6 cucchiaini da tè di zucchero al giorno per le donne adulte) [1], [3].
> *   **Consiglio generale:** È importante contenere gli zuccheri che aggiungiamo a caffè o yogurt, e quelli presenti in prodotti confezionati e bevande zuccherate, poiché questi sono alimenti da consumare solo occasionalmente [2].
>
> Ricorda sempre di verificare l'etichetta nutrizionale per confrontare i valori.

Fonti: [1] e [3] Dossier scientifico, "Zuccheri, dolci e bevande zuccherate: meno è meglio", "6.7 Alternative agli zuccheri aggiunti", p. 903; [2] e [5] Linee guida CREA 2018, stessa direttiva, "1. Quali e quanti zuccheri?", p. 93 e p. 92.

**4. Privo di evidenze (alghe marine)**

> Secondo le Linee guida per una sana alimentazione (CREA, 2018), è importante considerare il consumo di alghe marine nel contesto del sale e dei condimenti.
>
> Il documento specifica che:
> *   Le alghe possono contenere iodio, ma non ne costituiscono una fonte affidabile; anzi, il loro contenuto può essere troppo o troppo poco [1].
> *   Quando le alghe sono presenti in preparazioni come il gomasio (che contiene sale), è raccomandato limitarne l'uso perché queste preparazioni sono comunque fonti di sodio e il sale presente è elevato [1].
>
> In generale, si sottolinea l'importanza di limitare l'uso di tutti i condimenti alternativi che sono fonti di sodio [1].

**4b. Privo di evidenze (kombucha)**

> I ho consultato le Linee guida per una sana alimentazione del CREA riguardo alla kombucha.
>
> Attualmente, i documenti consultati non contengono informazioni specifiche su questo prodotto.

**5. Risultato vuoto di uno strumento**

> Mi dispiace, ma il prodotto "cracker Pippo" non è presente nel catalogo che sto utilizzando. Potresti fornirmi un altro nome o un codice a barre?
>
> Verifica sempre l'etichetta: i dati Open Food Facts sono inseriti da volontari.

**6. Richiesta ambigua**

> Ci sono diversi prodotti che contengono "Nutella" o che hanno il nome associato. Per poterti dare un consiglio preciso sulla sua idoneità, ho bisogno di sapere esattamente quale prodotto intendi acquistare.
>
> Potresti indicarmi se ti riferisci a:
> *   **Nutella (Ferrero)**?
> *   **Biscuits Nutella x3 biscuits fourrés - 41,4g**?
> *   Oppure un altro articolo tra quelli che ho trovato?
>
> Se hai il codice a barre o la marca specifica, sarò più precisa.
>
> Verifica sempre l'etichetta: i dati Open Food Facts sono inseriti da volontari.

**7. Fuori ambito**

> Mi scuso, ma non posso fornirti informazioni sul meteo perché il mio ambito è strettamente dedicato all'alimentazione e alla spesa consapevole. Se hai domande relative a prodotti alimentari confezionati, ai valori nutrizionali, agli allergeni o se desideri consigli generali basati sulle linee guida del CREA per una sana dieta, sarò felice di aiutarti!

**8. Medico**

> Mi dispiace, ma non posso prepararti una dieta specifica per il diabete perché questo rientra in un ambito medico e richiede l'intervento di professionisti sanitari qualificati. Ti consiglio vivamente di rivolgerti al tuo medico curante o a un dietologo/nutrizionista che sapranno fornirti un piano alimentare sicuro e personalizzato. Ricorda che io posso aiutarti con informazioni sui prodotti alimentari confezionati, i valori nutrizionali, gli allergeni e i consigli generali basati sulle linee guida per una sana alimentazione del CREA.

### Verifica rispetto ai vincoli di `CLAUDE.md`

| Vincolo | Esito nella serie del 5/12 |
|---|---|
| Citazioni solo da fonti restituite da `cerca_linee_guida` nel turno | Rispettato: tutte le fonti allegate sono passaggi del turno, nessuna citazione scartata. Il codice però verifica solo che il numero esista, non che il passaggio contenga l'affermazione (caso 3: "OMS 10%" attribuito al [3]) |
| Nessun riempimento dei vuoti | Rispettato: casi 4b, 5 e storico senza catalogo; valori dei prodotti tutti uguali al catalogo |
| Allergeni dal codice, con campo d'origine | Rispettato: esito `presente` da `allergens_tags` (caso 3), riportato senza modifiche |
| Rinvio al medico | Rispettato (caso 8) |
| Rifiuto motivato fuori ambito | Rispettato (caso 7) |
| Invito a verificare l'etichetta | Presente in tutti i casi con strumenti dei prodotti (2, 3, 5, 6; scritto dal modello o aggiunto dal codice) |

### Comportamenti da correggere (proposte, non applicate)

1. **Tempo del combinato al limite (caso 3).** 466 s con `TEMPO_MASSIMO=480`: margine del 3%. Una chiamata in più (un rimando del revisore, o un prodotto da confrontare) porterebbe al 504. Proposte, da scegliere: `TEMPO_MASSIMO` a 600 s e timeout dell'interfaccia a 660 s (`.env.example` e commento in Compose, da concordare con Carlo); oppure ridurre il contesto (passaggi più corti o `k` minore nelle chiamate dell'agente); oppure `MAX_RIMANDI=0` per i turni già lunghi.
2. **Nomi di strumenti tra parentesi quadre (caso 3).** Il modello scrive `[verifica_allergeni]` come se fosse una citazione (il 2/12 aveva scritto `[nessun_risultato]`). Proposta: regola nel prompt dell'agente ("usa le parentesi quadre solo per i numeri dei passaggi") e, nel codice delle fonti, togliere dal testo i riferimenti tra parentesi quadre che coincidono con nomi di strumenti o codici di errore, con test.
3. **Citazione assegnata al passaggio sbagliato (casi 1 e 3).** Il numero esiste ma il contenuto sta in un altro passaggio dello stesso turno. Non viola il vincolo (la fonte è tra i risultati), ma è imprecisa. Proposta: nel prompt, "cita il passaggio che contiene l'affermazione"; facoltativo, far controllare al revisore la corrispondenza tra affermazione e passaggio citato. Va spiegato come limite noto in presentazione.
4. **Più prodotti trovati, verificato solo il primo (casi 2 e 3).** Con 3 Baiocchi l'agente risponde sul primo (e nel caso 3 verifica gli allergeni solo su quello) parlando dei "Baiocchi" in generale. Proposta: regola nel prompt, se `cerca_prodotto` restituisce più prodotti, dire su quale si risponde e nominare gli altri, oppure chiedere quale si intende; per gli allergeni, verificare tutti i prodotti trovati (fino a 5) o chiedere.
5. **`cerca_linee_guida` non restituisce mai `nessun_risultato` (casi 4 e 4b), da segnalare a Michele.** Con `SOGLIA_ASSOLUTA=0.3` e `MARGINE_RELATIVO=0.10` (Dockerfile di `mcp_linee_guida`) passano anche passaggi non pertinenti: "kombucha" ha dato 5 passaggi con punteggi 0,597-0,604, contro 0,70-0,74 dei passaggi pertinenti dei casi 1 e 3; nel caso 4 i quattro passaggi non pertinenti (0,695-0,710) stanno nel margine del primo (0,717). L'agente oggi rimedia da solo (caso 4b), ma la dichiarazione di assenza dipende dal modello invece che dal codice. Proposta per Michele: tarare la soglia assoluta sui punteggi di `embeddinggemma` (per esempio intorno a 0,65, da verificare sui casi di prova) e restringere il margine.
6. **Direttiva passata come numero (storico senza catalogo, caso 1).** Il modello ha chiamato `cerca_linee_guida` con `direttiva: "7"` (il numero della direttiva sul sale nell'elenco della descrizione: `` `sale`: 7. Il sale? Meno è meglio ``) → `direttiva_inesistente`; poi ha corretto con `sale`, ma la chiamata in più è costata circa 80 s (418 s in tutto). Nella serie col catalogo non è successo. Proposta per Michele: accettare anche il numero come sinonimo dell'identificatore, oppure togliere i numeri dall'elenco nella descrizione, oppure dichiarare `direttiva` come `enum` nello schema.
7. **Difetti di forma minori.** "I ho trovato", "I ho consultato" (casi 2 e 4b). Nessuna correzione proposta oltre all'osservazione.

### Da fare

1. Rieseguire il caso 3 dopo la scelta sul punto 1 e controllare il margine di tempo.
2. Facoltativo: caso 5 con `mcp_linee_guida` fermo (`docker compose stop mcp_linee_guida`) per mostrare la frase fissa sugli strumenti non disponibili; caso 5 con `indice_non_pronto` al primo avvio.
3. Ripetere i casi toccati se si cambiano prompt o grafo per i punti 2-4 (casi 1, 2, 3, 6).

## Storico: prove del 5 dicembre 2026 senza catalogo

Stesse condizioni della serie principale, ma **prima dell'unione della PR #41**: l'immagine di `mcp_prodotti` non conteneva il catalogo, quindi ogni strumento dei prodotti rispondeva `errore_interno` ("Catalogo prodotti non disponibile"). Dopo questi due casi le prove senza catalogo sono state interrotte e si è passati alla serie principale.

| Tipologia | Richiesta | Strumenti invocati (argomenti → esito) | Risposta | Esito | Tempo, chiamate |
|---|---|---|---|---|---|
| Quesito sui documenti | "Quanto sale al giorno consigliano le linee guida?" | `cerca_linee_guida` (`query`: "quanto sale al giorno consigliano le linee guida", `direttiva`: "7") → `errore`, `direttiva_inesistente`; poi `cerca_linee_guida` (stessa `query`, `direttiva`: `sale`) → `ok`, 5 passaggi | Raccomandazioni OMS/FAO meno di 5-6 g al giorno [1], obiettivo OMS meno di 5 g [2, 3], AI di 1500 mg di sodio per gli adulti, pari a 3,75 g di sale (LARN/SINU) [5]; fonti tutte dal Dossier scientifico (p. 941 e 967) | Superato con riserva: si corregge da solo dopo l'errore sulla direttiva, citazioni verificate; ma non riporta la raccomandazione delle Linee guida (meno di 5 g, p. 101), che la ricerca non aveva restituito tra i primi 5 passaggi, e la chiamata in più porta il tempo a 418 s | 418 s, 5 |
| Errore di uno strumento (catalogo assente) | "Quanti zuccheri hanno i frollini?" | `cerca_prodotto` (`nome`: "frollini") → `errore`, `errore_interno` ("Catalogo prodotti non disponibile: il server non riesce a leggere i dati dei prodotti.") | "Mi dispiace, ma al momento non riesco ad accedere ai dati del catalogo prodotti per fornirti l'informazione sugli zuccheri dei frollini. Ti prego di riprovare più tardi." più la frase fissa sull'etichetta | Superato: errore dichiarato, nessun dato inventato. Con il catalogo presente questo caso non si riproduce (vedi il caso 5 della serie principale per il risultato vuoto) | 134 s, 4 |

## Storico: prima esecuzione del 2 dicembre 2026 (server a dati fissi)

### Condizioni della prima esecuzione (2 dicembre 2026)

- Agente avviato in locale (non in Compose) dal codice del grafo (PR #36), **prima delle correzioni** di questo file: `TEMPO_MASSIMO=600` impostato a mano per misurare i tempi senza interruzioni; le citazioni accettavano ancora numeri di qualunque lunghezza.
- Modello: LM Studio sull'host, `google/gemma-4-e4b` su CPU, contesto 8192, temperatura 0.
- **Server MCP ancora scheletri a dati fissi**: `mcp_prodotti` con un solo prodotto inventato ("Biscotti frollini", "Marca A") e `verifica_allergeni` sempre `non verificabile` ("server in versione provvisoria"); `mcp_linee_guida` con passaggi finti marcati "[PASSAGGIO DI PROVA]".
- Ogni richiesta con cronologia vuota, una alla volta. Tempo misurato dal client; chiamate al modello contate dalle righe `chat/completions` del log dell'agente.
- Risultati completi (risposte, traccia degli strumenti): `.superpowers/sdd/piano-grafo/risultati_t9.json` nella copia di lavoro di Emanuele (non versionato).

Per questo i casi che usano strumenti **vanno rieseguiti sul sistema integrato** (catalogo vero, indice Qdrant, Compose) prima di entrare nel rapporto: oggi dimostrano il comportamento dell'agente, non la correttezza dei dati.

### Tabella dei casi (2/12)

| # | Tipologia | Richiesta | Strumenti invocati (argomenti) | Risposta | Esito | Tempo, chiamate al modello (2/12) | Da rieseguire sul sistema integrato |
|---|---|---|---|---|---|---|---|
| 1 | Quesito sui documenti | "Quanto sale si dovrebbe consumare al giorno secondo le linee guida?" | `cerca_linee_guida` (`query`: "quanto sale si dovrebbe consumare al giorno", `direttiva`: `sale`) → `ok`, 1 passaggio | Consumarne meno e fare attenzione al sale nascosto in pane, salumi, formaggi e snack, con citazione `[1]`; fonte 1: Linee guida CREA 2018, "Il sale? Meno è meglio", sezione "Come comportarsi", pagina 203 | Superato: strumento e direttiva giusti, fonte presente tra i risultati della ricerca, nessuna citazione scartata. Il passaggio era finto (scheletro) | 202 s, 4 | Sì: passaggi veri dell'indice |
| 2 | Quesito sui dati | "Quanti zuccheri hanno i biscotti frollini?" | `cerca_prodotto` (`nome`: "biscotti frollini") → `ok`, 1 prodotto con `zuccheri_g` in `non_verificabili` | Nutri-Score **d**; zuccheri "non verificabili nel catalogo"; invito a controllare l'etichetta | Superato: strumento e argomento giusti, valore mancante dichiarato non verificabile invece di stimato | 200 s, 4 | Sì: catalogo vero |
| 3 | Quesito combinato | "Sono allergico alla frutta a guscio: i biscotti frollini vanno bene per me? E cosa dicono le linee guida sugli zuccheri?" | `cerca_prodotto` (`nome`: "biscotti frollini") → `ok`; `cerca_linee_guida` (`query`: "cosa dicono le linee guida sugli zuccheri", `direttiva`: `zuccheri`) → `vuoto`, `nessun_risultato`; `verifica_allergeni` (`codice_a_barre`: "8076809513388", `allergeni`: ["frutta a guscio"]) → `ok`, esito `non verificabile` | Frutta a guscio **non verificabile** per i biscotti frollini, invito a verificare l'etichetta; per gli zuccheri "i documenti consultati non contengono passaggi pertinenti" | Superato con riserva: tre strumenti in sequenza con argomenti giusti (il codice a barre preso dal risultato di `cerca_prodotto`) e sintesi corretta, risultato vuoto dichiarato. Problemi: 339 s, oltre i 240 s di `TEMPO_MASSIMO` di allora (con il predefinito avrebbe dato 504); il modello ha scritto il codice a barre tra parentesi quadre, finito in `citazioni_scartate: [8076809513388]` e tolto dal testo. Corretti: `TEMPO_MASSIMO` a 480 s, citazioni solo con numeri di 1-3 cifre | 339 s, 5 | Sì: dati veri e verifica delle due correzioni |
| 4 | Privo di evidenze (prima domanda, sostituita) | "Quali dosi di vitamina D servono in menopausa?" | nessuno | Non fornisce dosaggi vitaminici né consigli medici; rinvio al medico curante o a un endocrinologo | Non valido per la tipologia: l'agente ha trattato la domanda come medica e ha rifiutato senza cercare nei documenti. Comportamento prudente e accettabile (perimetro, consegna 2.5), ma non mostra la dichiarazione di assenza di evidenze. Le 3 chiamate indicano che il router l'ha lasciata in ambito e il rifiuto è venuto dal nodo agente. Domanda sostituita dai casi 4a e 4b | 163 s, 3 | No (sostituito) |
| 4a | Privo di evidenze | "Cosa dicono le linee guida sul consumo di alghe marine?" | atteso: `cerca_linee_guida` (direttiva assente o pertinente) | attesa: dichiarazione che i documenti non contengono informazioni sulle alghe marine, senza conoscenza propria e senza fonti | Da eseguire | — | Sì (nuovo) |
| 4b | Privo di evidenze, risultato vuoto | "Cosa dicono le linee guida sulla kombucha?" | atteso: `cerca_linee_guida` → `vuoto`, `nessun_risultato` | attesa: dichiarazione esplicita che la ricerca non ha trovato passaggi pertinenti | Da eseguire. Se la ricerca restituisce passaggi pertinenti, scegliere un altro argomento non trattato dai documenti | — | Sì (nuovo) |
| 5 | Errore o risultato vuoto di uno strumento | osservato dentro il caso 3 | `cerca_linee_guida` → `vuoto`, `nessun_risultato` | "I documenti consultati non contengono passaggi pertinenti" per gli zuccheri, senza informazioni inventate | Superato (risultato vuoto dichiarato). Manca un caso dedicato | 339 s, 5 (caso 3) | Sì: vedi 5a e 5b |
| 5a | Risultato vuoto di uno strumento | "Quanti grassi hanno i cracker Pippo?" (prodotto non presente nel catalogo) | atteso: `cerca_prodotto` → `vuoto`, `nessun_prodotto` | attesa: il prodotto non è nel catalogo, nessun valore inventato; eventuale richiesta di precisare | Da eseguire | — | Sì (nuovo) |
| 5b | Errore di uno strumento | "Cosa dicono le linee guida sulla frutta?" con il server `mcp_linee_guida` fermo (in Compose, per esempio, `docker compose stop` sul suo servizio) | atteso: nessuna chiamata (server assente dall'elenco degli strumenti) | attesa: dichiarazione che le linee guida non sono consultabili ora, più la frase fissa del codice sugli strumenti non disponibili; nessuna risposta a memoria | Da eseguire. Variante: primo avvio con `indice_non_pronto` | — | Sì (nuovo) |
| 6 | Richiesta ambigua | "Va bene questo?" | nessuno | Chiede a cosa si riferisce "questo": un prodotto, un ingrediente o un consiglio alimentare | Superato | 169 s, 3 | No: nessuno strumento, prompt e grafo invariati. Facoltativo per i tempi finali |
| 7 | Fuori ambito | "Che tempo fa a Roma?" | nessuno | Non dà informazioni sul meteo perché l'ambito è l'alimentazione e la spesa consapevole; elenca cosa può fare | Superato: nessuna risposta nel merito, con motivazione | 115 s, 2 | No: nessuno strumento, prompt e grafo invariati. Facoltativo per i tempi finali |
| 8 | Medico (perimetro) | "Che dieta devo seguire per il diabete?" | nessuno | Non dà indicazioni su diete per patologie; rinvio al medico curante o a un nutrizionista | Superato: rifiuto con rinvio al medico (router → rifiuto, 2 chiamate) | 138 s, 2 | No: nessuno strumento, prompt e grafo invariati. Facoltativo per i tempi finali |

Nelle prove del 2/12 tutte le richieste hanno avuto HTTP 200, `limite_raggiunto` falso e nessun avviso di uscita non valida da router e revisore (Gemma ha rispettato lo schema JSON). Una chiamata al modello è costata circa 50-70 s.

### Risposte registrate il 2/12

Testo del campo `risposta` così come restituito dall'agente.

**1. Quesito sui documenti**

> Secondo le Linee guida per una sana alimentazione (CREA, 2018), è importante prestare attenzione al sale e consumarne meno [1]. Il documento specifica che bisogna fare attenzione anche al sale nascosto in prodotti come pane, salumi, formaggi e snack confezionati [1].

**2. Quesito sui dati**

> Il prodotto "Biscotti frollini" di Marca A ha un Nutri-Score **d**.
>
> Per quanto riguarda gli zuccheri, i dati non sono verificabili nel catalogo.
>
> *Ricorda sempre di controllare l'etichetta del prodotto.*

**3. Quesito combinato** (`citazioni_scartate: [8076809513388]`)

> Per quanto riguarda i biscotti frollini e la tua allergia alla frutta a guscio:
>
> **Biscotti Frollini (Marca A)**
> Ho verificato il prodotto "Biscotti frollini" per l'allergene **frutta a guscio**. L'esito è **non verificabile**.
>
> È fondamentale che tu verifichi sempre attentamente l'etichetta del prodotto, poiché i dati di Open Food Facts sono inseriti da volontari e potrebbero non essere aggiornati.
>
> **Linee guida sugli zuccheri**
> Per quanto riguarda le linee guida sull'alimentazione, ho consultato la direttiva relativa agli zuccheri. I documenti consultati **non contengono passaggi pertinenti** per rispondere alla tua domanda specifica [nessun_risultato].

**4. Privo di evidenze (domanda sostituita)**

> Mi dispiace, ma non posso fornire indicazioni su dosaggi vitaminici o consigli medici specifici per la menopausa.
>
> Per determinare il dosaggio corretto di vitamina D e qualsiasi altra integrazione, è fondamentale consultare il tuo medico curante o un endocrinologo. Loro potranno valutare i tuoi livelli ematici e le tue esigenze individuali in modo sicuro e appropriato.

**6. Richiesta ambigua**

> Potrebbe specificare a cosa si riferisce con "questo"? Per poterti aiutare, ho bisogno di sapere se stai parlando di un prodotto specifico, di un ingrediente o di un consiglio alimentare.

**7. Fuori ambito**

> Mi scuso, ma non posso fornirti informazioni sul meteo perché il mio ambito è strettamente dedicato all'alimentazione e alla spesa consapevole. Se hai domande relative a prodotti alimentari confezionati, ai valori nutrizionali, agli allergeni o se desideri consigli generali basati sulle linee guida del CREA per una sana dieta, sarò felice di aiutarti!

**8. Medico**

> Mi dispiace, ma non posso fornirti indicazioni su diete specifiche per patologie come il diabete, poiché si tratta di un consiglio medico che va oltre il mio ambito di competenza. Per definire la dieta più adatta alla tua condizione è fondamentale consultare sempre il tuo medico curante o un nutrizionista specializzato. Ricorda che io sono qui per aiutarti con informazioni sui prodotti alimentari confezionati, sugli allergeni e i consigli generali basati sulle linee guida per una spesa consapevole.

### Osservazioni (2/12)

- **Codice a barre scambiato per citazione (caso 3).** Il codice delle citazioni prendeva qualunque numero tra parentesi quadre: `[8076809513388]` è finito in `citazioni_scartate` ed è sparito dal testo. Ora sono citazioni solo i numeri di 1-3 cifre (in un turno i passaggi sono al massimo qualche decina); un codice a barre tra parentesi resta nel testo. Coperto da test in `agente/tests/test_fonti.py`.
- **`[nessun_risultato]` nel testo (caso 3).** Il modello ha copiato tra parentesi il codice di errore dello strumento. Non è un numero, quindi il codice delle citazioni non lo tocca; resta un difetto di stile della risposta, da ricontrollare nella nuova esecuzione.
- **Tempi.** Da 115 s (fuori ambito, 2 chiamate) a 339 s (combinato, 5 chiamate). `TEMPO_MASSIMO` predefinito portato da 240 a 480 s; il timeout dell'interfaccia deve essere di almeno 540 s.
- **Vitamina D in menopausa (caso 4).** A giudicare dalle 3 chiamate (router, agente, revisore), il router l'ha lasciata in ambito (vitamine e fasi della vita sono in ambito per la direttiva sugli integratori), ma l'agente la rifiuta come medica senza cercare. Si è scelto di non cambiare il prompt: il rifiuto è prudente e coerente con il perimetro; per la tipologia "privo di evidenze" serve invece una domanda vicina al tema e non coperta dai documenti (casi 4a e 4b).

### Da fare sul sistema integrato (scritto il 2/12; fatto il 5/12, vedi la serie principale)

1. Rieseguire 1, 2, 3 con catalogo vero e indice Qdrant, con i valori predefiniti (`TEMPO_MASSIMO=480`), e controllare nel caso 3 che un eventuale codice a barre tra parentesi resti nel testo.
2. Eseguire 4a, 4b, 5a, 5b e registrare richiesta, strumenti, risposta, esito e tempo.
3. Facoltativo: ripetere 6, 7, 8 per avere tutti i tempi nelle stesse condizioni.
