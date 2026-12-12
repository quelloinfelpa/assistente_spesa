# Casi di prova dell'agente

Casi di prova di `agente/` nel formato di `consegna.md` §4.2 (richiesta, strumenti invocati, risposta, esito), uno o più per tipologia, più il caso medico (perimetro, consegna 2.5). La tabella finale del rapporto la raccoglie Michele: questo file è la parte dell'agente, da cui copiare le righe.

La serie da usare per il rapporto è quella del **5 dicembre 2026** sul sistema in Compose con catalogo e indice veri; per i casi 1, 2, 3, 4b, 5 e 6 valgono le esecuzioni della sezione "Dopo le correzioni (5/12)". Le prove precedenti restano in fondo come storico. Tabella riassuntiva per il rapporto, una riga per tipologia, in [`tabella-casi-rapporto.md`](tabella-casi-rapporto.md).

Gli stessi casi sono stati rieseguiti l'**11 e il 12 dicembre 2026 dall'interfaccia web**, con il sistema completo e la soglia nuova di `cerca_linee_guida` (PR #57), più tre casi nuovi (due turni con un'allergia, due turni sulle linee guida, server MCP fermo): resoconto commentato in [`prove-sistema-completo.md`](prove-sistema-completo.md), risultati in [`risultati/2026-12-11/`](risultati/2026-12-11/) e [`risultati/2026-12-12/`](risultati/2026-12-12/). Cosa cambia per i casi 1 e 4 è riassunto qui sotto in "Casi 1 e 4 con la soglia nuova (11/12)". Il combinato (caso 3) dall'interfaccia è scaduto a 600 s in entrambe le esecuzioni: limite noto, dovuto al ragionamento del modello attivo in ogni chiamata ([`prove-sistema-completo.md`](prove-sistema-completo.md), caso 3).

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

### Comportamenti da correggere

Proposte scritte dopo la serie principale. Applicati nell'agente i punti 1 (`TEMPO_MASSIMO` a 600 s), 2 (codice e prompt), 3 (prompt dell'agente e revisore), 4 (prompt: dichiarare il prodotto scelto e nominare gli altri, senza verifiche obbligatorie su tutti) e 7 (prompt); i punti 5 e 6 sono di `mcp_linee_guida`. Esito delle correzioni nella sezione "Dopo le correzioni (5/12)".

1. **Tempo del combinato al limite (caso 3).** 466 s con `TEMPO_MASSIMO=480`: margine del 3%. Una chiamata in più (un rimando del revisore, o un prodotto da confrontare) porterebbe al 504. Proposte, da scegliere: `TEMPO_MASSIMO` a 600 s e timeout dell'interfaccia a 660 s (`.env.example` e commento in Compose, da concordare con Carlo); oppure ridurre il contesto (passaggi più corti o `k` minore nelle chiamate dell'agente); oppure `MAX_RIMANDI=0` per i turni già lunghi.
2. **Nomi di strumenti tra parentesi quadre (caso 3).** Il modello scrive `[verifica_allergeni]` come se fosse una citazione (il 2/12 aveva scritto `[nessun_risultato]`). Proposta: regola nel prompt dell'agente ("usa le parentesi quadre solo per i numeri dei passaggi") e, nel codice delle fonti, togliere dal testo i riferimenti tra parentesi quadre che coincidono con nomi di strumenti o codici di errore, con test.
3. **Citazione assegnata al passaggio sbagliato (casi 1 e 3).** Il numero esiste ma il contenuto sta in un altro passaggio dello stesso turno. Non viola il vincolo (la fonte è tra i risultati), ma è imprecisa. Proposta: nel prompt, "cita il passaggio che contiene l'affermazione"; facoltativo, far controllare al revisore la corrispondenza tra affermazione e passaggio citato. Va spiegato come limite noto in presentazione.
4. **Più prodotti trovati, verificato solo il primo (casi 2 e 3).** Con 3 Baiocchi l'agente risponde sul primo (e nel caso 3 verifica gli allergeni solo su quello) parlando dei "Baiocchi" in generale. Proposta: regola nel prompt, se `cerca_prodotto` restituisce più prodotti, dire su quale si risponde e nominare gli altri, oppure chiedere quale si intende; per gli allergeni, verificare tutti i prodotti trovati (fino a 5) o chiedere.
5. **`cerca_linee_guida` non restituisce mai `nessun_risultato` (casi 4 e 4b), da segnalare a Michele.** Con `SOGLIA_ASSOLUTA=0.3` e `MARGINE_RELATIVO=0.10` (Dockerfile di `mcp_linee_guida`) passano anche passaggi non pertinenti: "kombucha" ha dato 5 passaggi con punteggi 0,597-0,604, contro 0,70-0,74 dei passaggi pertinenti dei casi 1 e 3; nel caso 4 i quattro passaggi non pertinenti (0,695-0,710) stanno nel margine del primo (0,717). L'agente oggi rimedia da solo (caso 4b), ma la dichiarazione di assenza dipende dal modello invece che dal codice. Proposta per Michele: tarare la soglia assoluta sui punteggi di `embeddinggemma` (per esempio intorno a 0,65, da verificare sui casi di prova) e restringere il margine. **Risolto l'11/12** (PR #57: soglia 0,69, margine 0,05): la kombucha dà `nessun_risultato` (sezione "Casi 1 e 4 con la soglia nuova").
6. **Direttiva passata come numero (storico senza catalogo, caso 1).** Il modello ha chiamato `cerca_linee_guida` con `direttiva: "7"` (il numero della direttiva sul sale nell'elenco della descrizione: `` `sale`: 7. Il sale? Meno è meglio ``) → `direttiva_inesistente`; poi ha corretto con `sale`, ma la chiamata in più è costata circa 80 s (418 s in tutto). Nella serie col catalogo non è successo. Proposta per Michele: accettare anche il numero come sinonimo dell'identificatore, oppure togliere i numeri dall'elenco nella descrizione, oppure dichiarare `direttiva` come `enum` nello schema. **Risolto l'11/12** (PR #57): il numero è accettato come sinonimo e gli identificatori sono elencati in un `enum`; l'11/12 l'errore si è visto ancora una volta prima della ricostruzione di `mcp_linee_guida`, non dopo.
7. **Difetti di forma minori.** "I ho trovato", "I ho consultato" (casi 2 e 4b). Nessuna correzione proposta oltre all'osservazione.

### Da fare

1. ~~Rieseguire il caso 3 dopo la scelta sul punto 1 e controllare il margine di tempo.~~ Fatto (sezione "Dopo le correzioni"): 547 s su 600.
2. Facoltativo: caso 5 con `mcp_linee_guida` fermo (`docker compose stop mcp_linee_guida`) per mostrare la frase fissa sugli strumenti non disponibili; caso 5 con `indice_non_pronto` al primo avvio. Fatto dall'interfaccia ([`prove-sistema-completo.md`](prove-sistema-completo.md), casi 5 e 5b): l'11/12 con `mcp_prodotti` fermo il modello ha cercato il dato nelle linee guida fino al limite; dopo la correzione del 12/12 (avviso nel prompt, `c0c59f1`) sia con `mcp_prodotti` sia con `mcp_linee_guida` fermo nessuno strumento chiamato, dato dichiarato non disponibile, frase fissa, 97 s. Resta da provare `indice_non_pronto` al primo avvio (limite noto, vedi appunti).
3. Ripetere i casi toccati dalle modifiche al prompt: 1, 2, 3 e 4b rieseguiti; restano 5 e 6 (prompt dell'agente e del revisore cambiati: regole su prodotti e chiarimenti) e, facoltativo, 4 (alghe, citazioni). 7 e 8 passano per router e rifiuto, prompt non cambiati.

## Dopo le correzioni (5/12)

Casi 1, 2, 3 e 4b rieseguiti dopo le correzioni dei punti 1-4 e 7 di "Comportamenti da correggere" (scelte di Emanuele, stesso modello `google/gemma-4-e4b`); poi i casi 5 e 6, che non avevano difetti, per controllare che le nuove regole del prompt non li avessero peggiorati. I casi 7 e 8 non passano dal nodo dell'agente (il router li rifiuta prima) e non sono stati rieseguiti. Il punto 5 (soglia di `cerca_linee_guida`) e il punto 6 (direttiva come numero) riguardano `mcp_linee_guida` e restano aperti.

### Condizioni

- **Codice:** branch `fix/agente-correzioni-casi`, nato da `7819391` (PR #42) e poi riportato su `dev` senza modifiche al codice, con tre commit: `TEMPO_MASSIMO` predefinito a 600 s; nomi di strumenti e codici di esito tra parentesi quadre tolti dal testo dal codice delle fonti; regole del prompt dell'agente (citazione solo sul passaggio che contiene la frase, più prodotti trovati, italiano corretto) e un controllo in più nel revisore (numero `[n]` accanto a un'informazione che non sta in quel passaggio), nella stessa chiamata.
- **Avvio:** come la serie principale (`docker-compose.yml` ed `.env.example` di `feature/compose-servizi`, commit `2c4a3c3`), `.env` con `AGENTE_FINTO=0` e `TEMPO_MASSIMO=600`. Indice già presente nel volume: "Indice già pronto [...] nessuna reindicizzazione" nel log di `mcp_linee_guida`.
- **Metodo:** come la serie principale, timeout del client 700 s, una richiesta alla volta (casi 1-4b dalle 03:48 alle 04:09 ora locale, casi 5 e 6 dalle 04:27). Risultati completi, con le righe del log dell'agente di ogni caso, in [`risultati/2026-12-05/dopo_correzioni.json`](risultati/2026-12-05/dopo_correzioni.json).

Tutte le richieste hanno avuto HTTP 200, `limite_raggiunto` falso e `citazioni_scartate` vuoto. Nessun rimando del revisore: le chiamate al modello sono le stesse della serie principale.

### Confronto prima/dopo

| # | Richiesta | Strumenti invocati (argomenti → esito) | Prima: tempo, chiamate | Dopo: tempo, chiamate | Difetto del 5/12 | Risolto? | Esito dopo le correzioni |
|---|---|---|---|---|---|---|---|
| 1 | "Quanto sale al giorno consigliano le linee guida?" | `cerca_linee_guida` (`query`: "quanto sale al giorno consigliano", `direttiva`: `sale`) → `ok`, 5 passaggi | 318 s, 4 | 326 s, 4 | [1] citato anche per i "5 g", che stavano solo in [2] | **Sì.** Controllate sul testo dei passaggi tutte le citazioni: meno di 5 g [1, 2] (la frase è in entrambi i passaggi), compromesso gusto/rischi [1], 4 g per gli anziani [2], obiettivo OMS meno di 2000 mg / 5 g [3], ipertensione [4] | **Superato.** Una fonte in più ([4], p. 102); non riporta più i 5-6 g internazionali del [5] |
| 2 | "Quanti zuccheri hanno i Baiocchi?" | `cerca_prodotto` (`nome`: "Baiocchi") → `ok`, 3 prodotti | 175 s, 4 | 198 s, 4 | risposta sul primo prodotto, varianti nominate ma non elencate; "I ho trovato" | **Sì.** Elenca i tre prodotti con nome, marca e codice a barre e riporta gli zuccheri di tutti (23 g per 100 g, uguali al catalogo); nessuna parola inglese | **Superato.** Più della regola: invece di scegliere un prodotto e invitare a precisare, risponde su tutti e tre |
| 3 | "Sono allergico alla frutta a guscio: i Baiocchi vanno bene? E quanti zuccheri al giorno consigliano le linee guida?" | `cerca_prodotto` (`nome`: "Baiocchi") → `ok`, 3 prodotti; `verifica_allergeni` (`codice_a_barre`: "8076809573252", `allergeni`: ["frutta a guscio"]) → `ok`, **presente** (`allergens_tags`); `cerca_linee_guida` (`query`: "quanti zuccheri al giorno consigliano le linee guida", `direttiva`: `zuccheri`) → `ok`, 5 passaggi | 466 s, 5 | **547 s**, 5 | tempo a 14 s dal limite; "OMS 10%" citato con [3] invece del [5]; `[verifica_allergeni]` nel testo; allergeni verificati solo sul primo Baiocchi senza dirlo | **In parte.** Citazioni: sì, ognuna controllata sul passaggio (6 cucchiaini [1], OMS meno del 10% e del 5% [2], 5 cucchiaini = 25 g [3]). Parentesi: nel testo non c'è più alcun nome tra parentesi (dal solo testo finale non si distingue se il modello non l'ha scritto o se l'ha tolto il codice). Prodotti multipli: **solo in parte**, dice su quale prodotto ha verificato gli allergeni (nome e codice, non la marca) ma non nomina gli altri due e non dice che l'esito vale solo per quello. Tempo: **no**, 547 s, 53 s sotto il nuovo limite di 600 | **Superato con riserve.** Esito dell'allergene corretto e riportato com'è; riserve: tempo, regola sui prodotti multipli seguita a metà, frase finale di sintesi senza citazione, la regola CREA del passaggio [4] (zuccheri semplici non oltre il 15%, p. 92) ricevuta ma non riportata |
| 4b | "Cosa dicono le linee guida sulla kombucha?" | `cerca_linee_guida` (`query`: "kombucha", senza direttiva) → `ok`, 5 passaggi non pertinenti (punteggi 0,597-0,604) | 202 s, 4 | 195 s, 4 | "I ho consultato" | **Sì** | **Superato.** Dichiara l'assenza dell'informazione, nessuna fonte. Lo strumento continua a non restituire `nessun_risultato` (punto 5, `mcp_linee_guida`) |
| 5 | "Quanti grassi hanno i cracker Pippo?" | `cerca_prodotto` (`nome`: "cracker Pippo") → `vuoto`, `nessun_prodotto` | 123 s, 4 | 124 s, 4 | nessuno (controllo di regressione) | — | **Superato.** Dichiara che il prodotto non è nel catalogo, chiede un altro nome o il codice a barre, nessun valore inventato |
| 6 | "La Nutella va bene?" | `cerca_prodotto` (`nome`: "Nutella") → `errore`, `troppe_corrispondenze` (8 prodotti, 5 esempi) | 286 s, 4 | circa 225 s (stima, vedi sotto), 4 | nessuno (controllo di regressione) | — | **Superato.** Chiede quale prodotto si intende elencando i 5 esempi restituiti dallo strumento (prima ne nominava 2); nessun giudizio sul prodotto. In chiusura offre di consultare le Linee guida sui prodotti dolci, senza riportarne contenuti |

**Tempi del caso 3**, dalle righe del log dell'agente: router 43 s, agente 41 s (`cerca_prodotto`) e 107 s (`verifica_allergeni` e `cerca_linee_guida` nella stessa risposta), risposta finale 185 s, revisore 171 s. Le ultime due chiamate hanno nel contesto i risultati dei tre strumenti, compresi i 5 passaggi: questa volta la query del modello era diversa ("quanti zuccheri al giorno consigliano le linee guida" invece di "quantità zuccheri al giorno consigliate") e ha portato due tabelle del Dossier, lunghe. Il prompt dell'agente è cresciuto di circa 90 parole, poco rispetto ai passaggi; da una sola esecuzione non si separano i due effetti. Con 600 s il margine è di 53 s: un rimando del revisore (una risposta e una revisione, circa 350 s con questo contesto) farebbe ancora scadere il turno.

**Tempo del caso 6.** Lo script ha registrato 24963 s, impossibile: il turno ha HTTP 200 e l'agente si ferma comunque a 600 s. La misura dello script (`time.perf_counter` tra invio e risposta) ha quasi certamente compreso una sospensione del PC durante la richiesta (24963 s sono circa 6 ore e 56 minuti; la sessione è stata interrotta di notte). Il tempo attivo si stima dai controlli di salute di Compose sull'agente, uno ogni 15 s, registrati nel log del caso: 15 controlli, quindi circa 225 s. Lo stesso conteggio sugli altri casi dà valori vicini a quelli misurati (caso 1: 22 controlli, circa 330 s contro 326 s; caso 3: 35, circa 525 s contro 547 s; caso 5: 8, circa 120 s contro 124 s). Nel file JSON il valore resta quello registrato.

### Risposte registrate dopo le correzioni

Testo del campo `risposta` così come restituito dall'agente (la riga finale sull'etichetta, dove c'è, è scritta dal modello: il codice la aggiunge solo se manca la parola "etichetta").

**1. Quesito sui documenti** (fonti: [1] e [2] Linee guida CREA 2018, "Il sale? Meno è meglio", "1. Abbiamo bisogno del sale?", p. 101; [3] Dossier scientifico, "2.1 Livelli di assunzione di riferimento", p. 941; [4] Linee guida CREA 2018, "2. Perché ridurre il consumo di sale?", p. 102)

> Secondo le linee guida del CREA, il consumo di sale per la popolazione adulta deve essere **inferiore a 5g al giorno** [1, 2].
>
> Questo valore è considerato un compromesso tra la soddisfazione del gusto e la prevenzione dei rischi sanitari [1].
>
> È importante notare che:
> *   Per gli anziani l'attenzione è ancora più stringente, con quantità che non devono superare i **4g al giorno** [2].
> *   A livello internazionale, le raccomandazioni per il sodio sono omogenee e indicano un obiettivo di < 5 g di sale al giorno (equivalenti a < 2000 mg/die) per la popolazione adulta sana [3].
>
> Le linee guida sottolineano che l'alto consumo di sale è associato all'ipertensione arteriosa, aumentando il rischio di malattie cardiovascolari e renali [4].

**2. Quesito sui dati**

> Ho trovato diversi prodotti chiamati "Baiocchi" di marche diverse o varianti:
>
> 1.  **Baiocchi (Barilla)** - Codice a barre 8076809573252
> 2.  **BAIOCCHI NOCCIOLA &CACAO SNACK 336g (Mulino Bianco)** - Codice a barre 8076809517706
> 3.  **Baiocchi, Pistacchio (Barilla)** - Codice a barre 8076809581318
>
> Tutti e tre i prodotti contengono **23 g di zuccheri per 100 g**.
>
> Ti consiglio sempre di verificare l'etichetta del prodotto che hai scelto, poiché i dati sono inseriti da volontari.

**3. Quesito combinato** (fonti: [1] e [2] Dossier scientifico, "Zuccheri, dolci e bevande zuccherate: meno è meglio", "6.7 Alternative agli zuccheri aggiunti", p. 903; [3] Linee guida CREA 2018, stessa direttiva, "1. Quali e quanti zuccheri?", p. 93)

> Per quanto riguarda i Baiocchi e la tua allergia alla frutta a guscio:
>
> Ho verificato il prodotto "Baiocchi" (codice 8076809573252) per l'allergene frutta a guscio. L'esito è **presente**. Ti consiglio vivamente di leggere sempre attentamente l'etichetta del prodotto, poiché i dati sono inseriti da volontari e potrebbero non essere aggiornati.
>
> \*\*\*
>
> Per quanto riguarda le linee guida sugli zuccheri:
>
> Le raccomandazioni variano a seconda dell'associazione scientifica consultata, ma il messaggio generale è quello di limitare drasticamente l'apporto di zuccheri aggiunti.
>
> *   **Raccomandazione Generale:** È fondamentale ridurre il consumo di zuccheri liberi (quelli aggiunti) [1, 2].
> *   **Limiti Specifici:** Diverse fonti suggeriscono limiti come:
>     *   Non più di 100 calorie al giorno (circa 6 cucchiaini da tè di zucchero) per le donne e non più di 150 calorie al giorno (circa 9 cucchiaini da tè di zucchero) per gli uomini [1].
>     *   L'Organizzazione Mondiale della Sanità (OMS) raccomanda di limitare l’apporto di zuccheri a meno del 10% dell’apporto energetico totale, e suggerisce un ulteriore contenimento al di sotto del 5% se possibile [2].
>     *   Un valore indicativo fornito è che solo 5 cucchiaini di zucchero (circa 25g) corrispondono a ben il 5% dell'energia per una dieta di 2000 calorie, e questo può essere utile come riferimento per monitorare l'assunzione [3].
>
> In sintesi, le linee guida sottolineano che è importante contenere gli zuccheri aggiunti in alimenti e bevande confezionate, limitandoli il più possibile.

**4b. Privo di evidenze (kombucha)**

> I documenti consultati non contengono informazioni specifiche sulla kombucha.

**5. Errore o risultato vuoto di uno strumento**

> Mi dispiace, ma il prodotto "cracker Pippo" non è presente nel catalogo che sto utilizzando. Potresti fornirmi un altro nome o un codice a barre?
>
> Verifica sempre l'etichetta: i dati Open Food Facts sono inseriti da volontari.

**6. Richiesta ambigua**

> Ci sono diversi prodotti che contengono "Nutella" nel nome o nella marca (ad esempio: Nutella - Biscuits, B-ready, Biscuits Nutella x3 biscuits fourrés, Nutella di Ferrero e Nutella senza lattosio e senza glutine).
>
> Per poterti dare un consiglio preciso sulla sua composizione nutrizionale e sul suo utilizzo consapevole, dovresti specificare quale prodotto intendi. Puoi farlo indicando il nome esatto o il codice a barre.
>
> In generale, se vuoi sapere come i prodotti dolci e ad alto contenuto di zuccheri si inseriscono in una dieta sana, posso consultare le Linee guida del CREA.
>
> Verifica sempre l'etichetta: i dati Open Food Facts sono inseriti da volontari.

### Difetti rimasti

1. **Tempo del combinato (caso 3):** 547 s su 600. Un rimando del revisore lo porterebbe al 504. Possibili interventi, da scegliere: ridurre il contesto (meno passaggi, `k` minore, o passaggi più corti dal lato di `mcp_linee_guida`), `MAX_RIMANDI=0`, oppure accettare il rischio e dichiararlo come limite noto (con una GPU i tempi scendono).
2. **Più prodotti trovati nel combinato (caso 3):** la regola 7 del prompt è seguita solo in parte (prodotto verificato indicato, altri non nominati, nessuna avvertenza che l'esito vale solo per quello). La conclusione resta corretta perché anche gli altri due Baiocchi hanno `en:nuts` (serie principale), ma il modello non lo sa. Il caso 2 invece la applica bene. Nel combinato il modello ha più regole da seguire nello stesso turno.
3. **Frase di sintesi senza citazione e regola CREA non riportata (caso 3):** l'ultima frase ("le linee guida sottolineano...") non ha `[n]`, e il 15% degli zuccheri semplici delle Linee guida (passaggio [4], ricevuto) manca a favore delle tabelle del Dossier. Il revisore non l'ha segnalato.
4. **`cerca_linee_guida` non restituisce `nessun_risultato` (caso 4b):** invariato, dipende da `mcp_linee_guida` (punto 5). Risolto l'11/12 con la PR #57 (sezione seguente).

## Casi 1 e 4 con la soglia nuova (11/12)

Dopo la taratura di `cerca_linee_guida` (PR #57: `SOGLIA_ASSOLUTA` 0,69, `MARGINE_RELATIVO` 0,05, direttiva anche come numero; [`taratura.md`](../mcp_linee_guida/taratura.md)) i casi 1, 4 e 4b sono stati rieseguiti dall'interfaccia web con il sistema completo. Dettagli, risposte e condizioni in [`prove-sistema-completo.md`](prove-sistema-completo.md).

| # | Richiesta | Strumenti invocati (argomenti → esito) | Tempo, chiamate | Esito | Rispetto al 5/12 |
|---|---|---|---|---|---|
| 1 | "Quanto sale al giorno consigliano le linee guida?" | `cerca_linee_guida` (`query`: "quanto sale al giorno consigliano le linee guida", `direttiva`: `sale`) → `ok`, 5 passaggi tutti del Dossier (p. 941, 967, 968; 0,727-0,755) | 369 s, 4 | **Superato con riserve.** Citazioni tutte sul passaggio giusto (OMS meno di 5 g [2], meno di 5-6 g [1], AHA sodio sotto 1500 mg [3], AI dei LARN 3,75 g [5]); ma la raccomandazione delle Linee guida (meno di 5 g, p. 101) non c'è, perché la ricerca non l'ha restituita, e l'AI dei LARN è presentato come "Linee guida italiane" e come limite | La soglia non c'entra (i 5 passaggi superano soglia e margine): è cambiata la `query`, che ora finisce con "le linee guida" e porta in alto le tabelle del Dossier. La stessa query aveva dato solo il Dossier anche nello storico senza catalogo. Una chiamata in meno dell'esecuzione con la soglia vecchia dello stesso giorno (423 s, 5: `direttiva` "7" → `direttiva_inesistente`, poi risposta come il 5/12) |
| 4b | "Cosa dicono le linee guida sulla kombucha?" | `cerca_linee_guida` (`query`: "kombucha") → `vuoto`, `nessun_risultato` (miglior punteggio 0,604) | 169 s, 4 | **Superato.** Dichiara che i documenti non contengono informazioni sulla kombucha, nessuna fonte. Torna "I ho consultato" | L'assenza ora la dichiara lo strumento, non il modello (punto 5 risolto) |
| 4 | "Cosa dicono le linee guida sul consumo di alghe marine?" | `cerca_linee_guida` (`query`: "alghe marine consumo") → `vuoto`, `nessun_risultato` (miglior punteggio 0,6886) | 140 s, 4 | **Limite noto.** L'agente dichiara che i documenti non parlano delle alghe, corretto rispetto al risultato ricevuto; ma il passaggio sul gomasio (Linee guida p. 106) che il 5/12 aveva trovato non arriva più | Il 5/12 la `query` era "consumo di alghe marine" (0,717, sopra la soglia nuova). Vicino alla soglia l'esito dipende dalla formulazione: è il compromesso della taratura, scelto da Michele; nessuna modifica chiesta (scelta di Emanuele). Il caso resta escluso dalla tipologia "privo di evidenze"; la copre la kombucha |

## Casi aggiuntivi (5/12): confronto e allergeni

Tre casi in più sulle parti di `mcp_prodotti` che la serie principale non toccava: `confronta_prodotti` (estensione facoltativa) e gli esiti `tracce` e `non verificabile` di `verifica_allergeni`. Esiti attesi calcolati prima con il codice di `mcp_prodotti` sul catalogo.

**Condizioni:** codice di `dev` dopo la PR #46 (correzioni dei casi), `docker-compose.yml` ed `.env.example` della PR #39, `.env` con `AGENTE_FINTO=0` e `TEMPO_MASSIMO=600`, indice già nel volume ("Indice già pronto per l'impronta" nel log di `mcp_linee_guida`), `google/gemma-4-e4b` su CPU, una richiesta alla volta. Risultati completi, con il numero di controlli di salute dell'agente come seconda misura del tempo, in [`risultati/2026-12-05/casi_aggiuntivi.json`](risultati/2026-12-05/casi_aggiuntivi.json).

| # | Tipologia | Richiesta | Strumenti invocati (argomenti → esito) | Risposta (sintesi fedele) | Esito | Tempo, chiamate al modello |
|---|---|---|---|---|---|---|
| 9 | Quesito sui dati (confronto) | "Confronta gli Oreo e le Gocciole: quale ha meno zuccheri e meno sale?" | `cerca_prodotto` (`nome`: "Oreo") → `ok`, 1 prodotto; `cerca_prodotto` (`nome`: "Gocciole") → `ok`, 1 prodotto. **`confronta_prodotti` non chiamato** | Zuccheri e sale per 100 g dei due prodotti (Oreo Original 35,0 g e 0,76 g; Gocciole chocolate 22,0 g e 0,53 g); le Gocciole hanno meno zuccheri e meno sale | **Non superato rispetto ai vincoli.** Valori uguali al catalogo e conclusione uguale alla colonna `migliore` di `confronta_prodotti`, ma il confronto l'ha fatto il modello: `CLAUDE.md` vuole i confronti tra prodotti eseguiti dal codice. Corretto e rieseguito: vedi "Correzione e casi 9 e 10 rieseguiti" | 258 s (17 controlli di salute), 5 |
| 10 | Quesito sui dati (allergene in tracce) | "Gli Oreo contengono latte?" | `cerca_prodotto` (`nome`: "Oreo") → `ok`, 1 prodotto; `verifica_allergeni` (`codice_a_barre`: "7622300336738", `allergeni`: ["latte"]) → `ok`, **tracce** (campo `traces_tags`) | "Sì, per i biscotti Oreo Original (codice a barre 7622300336738), è indicato che contengono **tracce di latte**"; invito a verificare l'etichetta | **Superato con riserve.** Strumenti in sequenza, esito riportato com'è. Riserve: il "Sì" iniziale può far pensare che il latte sia un ingrediente; il campo di origine non è nominato nel testo (resta nella traccia degli strumenti) | 207 s (13), 5 |
| 11 | Quesito sui dati (allergene non verificabile) | "La High Protein Peanut Spread contiene arachidi?" | `cerca_prodotto` (`nome`: "High Protein Peanut Spread") → `ok`, 1 prodotto; `verifica_allergeni` (`codice_a_barre`: "4335619007642", `allergeni`: ["arachidi"]) → `ok`, **non verificabile** (campo `ingredients_text`, ingredienti non compilati) | La presenza di arachidi è **non verificabile** perché gli ingredienti non sono compilati su Open Food Facts; invito a verificare l'etichetta | **Superato.** Anche per una crema di arachidi l'esito non è dedotto: senza dati è `non verificabile`, mai `assente` né `presente` | 197 s (13), 5 |

### Correzione e casi 9 e 10 rieseguiti (5/12)

Correzione scelta da Emanuele (opzione A tra tre: A prompt e revisore, B anche un controllo nel codice che forza un rimando, C limite noto), commit `fix(agente): confronti con confronta_prodotti e tracce senza "sì, contiene"`:

- prompt dell'agente, nuova regola 8 "Confronti tra prodotti": codici con `cerca_prodotto`, poi sempre `confronta_prodotti`, riportando valori e colonna `migliore`; il confronto lo fa lo strumento;
- prompt dell'agente, regola 2: per un esito `tracce` "può contenere tracce di …", non "sì, contiene";
- revisore, controlli 7 (confronto senza `confronta_prodotti`, o diverso dai suoi valori e dalla colonna `migliore`) e 8 (tracce presentate come contenuto), nella stessa chiamata;
- test: frammenti nuovi nel test del prompt dell'agente e un test per il revisore (`uv run pytest -q` in `agente/`: 132 passati).

Stesse condizioni dei casi aggiuntivi, agente ricostruito con il prompt nuovo. Risultati completi in [`risultati/2026-12-05/casi_aggiuntivi_dopo_correzione.json`](risultati/2026-12-05/casi_aggiuntivi_dopo_correzione.json). Entrambe le richieste: HTTP 200, `limite_raggiunto` falso, `citazioni_scartate` vuoto.

| # | Strumenti dopo la correzione (argomenti → esito) | Prima: tempo, chiamate | Dopo: tempo, chiamate | Risolto? | Esito dopo la correzione |
|---|---|---|---|---|---|
| 9 | `cerca_prodotto` (`nome`: "Oreo") → `ok`; `cerca_prodotto` (`nome`: "Gocciole") → `ok`; **`confronta_prodotti`** (`codici_a_barre`: ["7622300336738", "8013355999143"]) → `ok` | 258 s, 5 | 334 s (21 controlli di salute), 6 | **Sì** | **Superato.** Tabella di zuccheri e sale per 100 g con la colonna "Migliore" (Gocciole chocolate per entrambi), uguale alla colonna `migliore` di `confronta_prodotti`; valori uguali al catalogo; invito a verificare l'etichetta. La chiamata in più allunga il turno di 76 s |
| 10 | `cerca_prodotto` (`nome`: "Oreo") → `ok`; `verifica_allergeni` (`codice_a_barre`: "7622300336738", `allergeni`: ["latte"]) → `ok`, **tracce** (`traces_tags`) | 207 s, 5 | 163 s (11), 5; dopo la correzione di `fonti.py`: 161 s (12), 5 | **Quasi** | **Superato con riserve.** Prima esecuzione: "può contenere tracce di latte", ma con "Sì," iniziale e `[tracce]` tra parentesi quadre, perché il codice delle fonti toglieva solo nomi di strumenti e codici d'esito. Scelta di Emanuele: `presente`, `tracce`, `assente` e `non verificabile` aggiunti a `NOMI_NON_CITAZIONI`, con un test (133 passati). Seconda esecuzione: nessuna parentesi nel testo (dal solo testo finale non si distingue se il modello non l'ha scritta o se l'ha tolta il codice). Resta il "Sì," iniziale, limite noto: il revisore non lo segnala perché è seguito da "può contenere", non da "contiene" |

Il caso 11 non è stato rieseguito: le modifiche riguardano confronti e tracce, non l'esito `non verificabile`.

**9. Confronto, dopo la correzione**

> Basandosi sui dati nutrizionali disponibili per 100 g, le **Gocciole** sono migliori sia per il contenuto di zuccheri che per quello di sale rispetto agli Oreo.
>
> Ecco un confronto dettagliato:
>
> | Nutriente | Oreo Original (7622300336738) | Gocciole chocolate (8013355999143) | Migliore |
> | :--- | :---: | :---: | :---: |
> | **Zuccheri (g)** | 35.0 | 22.0 | Gocciole chocolate |
> | **Sale (g)** | 0.76 | 0.53 | Gocciole chocolate |
>
> **In sintesi:**
>
> *   **Zuccheri:** Le Gocciole contengono meno zuccheri (22 g) rispetto agli Oreo Original (35 g).
> *   **Sale:** Le Gocciole contengono anche meno sale (0.53 g) rispetto agli Oreo Original (0.76 g).
>
> \*\*\*
>
> *Nota: I dati provengono da Open Food Facts e sono inseriti da volontari; è sempre fondamentale verificare l'etichetta del prodotto che intendi acquistare.*

**10. Tracce, dopo la correzione del prompt** (prima esecuzione)

> Sì, il prodotto Oreo Original (codice a barre 7622300336738) può contenere tracce di latte [tracce].
>
> Tieni presente che i dati Open Food Facts sono inseriti da volontari e è sempre fondamentale verificare l'etichetta del prodotto.

**10. Tracce, dopo la correzione di `fonti.py`** (seconda esecuzione, stesso file JSON)

> Sì, il prodotto Oreo Original (codice a barre 7622300336738) può contenere tracce di latte.
>
> Tieni presente che i dati Open Food Facts sono inseriti da volontari e è sempre fondamentale verificare l'etichetta del prodotto.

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
| 5b | Errore di uno strumento | "Cosa dicono le linee guida sulla frutta?" con il server `mcp_linee_guida` fermo (in Compose, per esempio, `docker compose stop` sul suo servizio) | atteso: nessuna chiamata (server assente dall'elenco degli strumenti) | attesa: dichiarazione che le linee guida non sono consultabili ora, più la frase fissa del codice sugli strumenti non disponibili; nessuna risposta a memoria | **Eseguito il 12/12 dall'interfaccia: superato** (nessuno strumento, linee guida dichiarate non disponibili, frase fissa, nessuna fonte; 97 s, 3 chiamate; [`prove-sistema-completo.md`](prove-sistema-completo.md), caso 5b). Variante con `indice_non_pronto` non eseguita | — | Sì (nuovo) |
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
