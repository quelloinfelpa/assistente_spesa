# Casi di prova dal sistema completo (interfaccia web, 11-12/12)

Resoconto commentato dei casi di prova eseguiti l'11 e il 12 dicembre 2026 **attraverso l'interfaccia web**, con tutti i servizi di Compose e il modello vero. Le richieste passano dall'API del front-end (`http://127.0.0.1:8080/api/...`) come quelle della pagina: front-end → back-end → agente → server MCP, con la conversazione salvata in PostgreSQL e riletta alla fine. Il 5/12 i casi erano stati eseguiti senza interfaccia, direttamente su `POST /messaggio` dell'agente ([`casi-di-prova.md`](casi-di-prova.md), [`risultati/2026-12-05/`](risultati/2026-12-05/)): qui ogni caso è confrontato con quell'esecuzione.

Risultati grezzi (risposta dell'API, traccia degli strumenti con i risultati completi, righe di avviso del log dell'agente, conversazione riletta) in [`risultati/2026-12-11/`](risultati/2026-12-11/), con registro (`casi.log`), script (`caso.py`, `esegui_casi.sh`) e tempi dell'avvio (`tempi.txt`); per i casi rieseguiti o completati il 12/12 in [`risultati/2026-12-12/`](risultati/2026-12-12/), insieme ai prompt inviati al modello (`lms_input.jsonl`) e al registro del server di LM Studio. Tabella per il rapporto in [`tabella-casi-rapporto.md`](tabella-casi-rapporto.md).

**Valutazione.** Ogni caso è valutato **corretto** (rispetta i vincoli e risponde alla domanda), **parziale** (rispetta i vincoli ma la risposta è incompleta, imprecisa o arriva per una strada sbagliata) o **errato** (nessuna risposta utile o un vincolo violato). Corrispondono a "Superato", "Superato con riserve" e "Non superato" di [`casi-di-prova.md`](casi-di-prova.md).

## Condizioni

- **Avvio da zero.** Clone pulito del repository da GitHub, in un progetto Compose separato (`docker compose -p prova_web`): immagini costruite con `--no-cache` e volumi nuovi (nessun indice né conversazione preesistenti). Da `tempi.txt`: build il 9/12 in 615 s (circa 10 minuti), `up -d` concluso in 46 s, i 7 servizi `healthy` 53 s dopo il comando. Stesso portatile delle prove precedenti, con Docker già installato: non è ancora la prova su una macchina pulita della pianificazione.
- **Indicizzazione.** Interrotta da una sospensione del PC (dal pomeriggio del 9/12 alla sera dell'11/12) e ripresa da sola da 896 frammenti su 1210: 1180 s fino a 896 frammenti, "Ricerca pronta" l'11/12 alle 19:27 ora locale. Il tempo totale non è significativo; quello di riferimento resta il primo avvio del 5/12 (circa 28 minuti, [`casi-di-prova.md`](casi-di-prova.md), "Condizioni").
- **Codice.** Agente al commit `1799374` (PR #56: citazioni tolte dalla cronologia, risposta mai vuota), quindi **senza** l'avviso sui server non disponibili del 12/12 (commit `c0c59f1`). `mcp_linee_guida` ricostruito alle 19:40 al commit `e8f7a73` (PR #57: soglia 0,69, margine 0,05, direttiva accettata anche come numero ed elencata nello schema), senza reindicizzare. Prima di quella ricostruzione sono stati eseguiti `01_documenti_soglia_vecchia` (soglia 0,3, margine 0,10) e `02_dati` (che non usa `cerca_linee_guida`).
- **Modello e tempi.** `google/gemma-4-e4b` in LM Studio sull'host, solo CPU (Intel i7-1355U, 48 GB di RAM), temperatura 0; `TEMPO_MASSIMO=600`, `AGENTE_TIMEOUT=660`.
- **Metodo.** `caso.py`: `POST /api/chat` (chat nuova per ogni caso), `POST /api/chat/{id}/messaggi` per ogni domanda (i due turni del caso 12 nella stessa chat), poi `GET /api/chat/{id}` per rileggere la conversazione dal database. Durata misurata dal client, quindi comprende front-end e back-end (pochi millisecondi rispetto al modello); chiamate al modello contate dalle righe `chat/completions` del log dell'agente; righe `WARNING`/`ERROR` del log salvate nel JSON. Una richiesta alla volta, dalle 19:28 alle 20:22.
- **Serie fermata** su richiesta di Emanuele verso le 20:22, durante il caso 13 (due turni sulle linee guida), che l'11/12 non ha risultati.
- **12/12.** Stesso sistema e stesso indice ([`risultati/2026-12-12/LEGGIMI.md`](risultati/2026-12-12/LEGGIMI.md)). Casi 13 e 3 con il clone a `a268593` (agente ancora a `1799374`); casi 5 e 5b con il clone a `6742208`, che contiene l'avviso sui server non disponibili (`c0c59f1`), ricostruendo solo l'agente. LM Studio con contesto 8192 e 4 richieste in parallelo, modello ricaricato e riscaldato prima della serie (33 s); prima del combinato 18,1 GB di memoria libera e CPU allo 0%. Dal 13:47 alle 14:17.

## Riepilogo

| # | Caso | Richiesta | Strumenti invocati (argomenti → esito) | Tempo, chiamate | Valutazione | Rispetto al 5/12 |
|---|---|---|---|---|---|---|
| 1 | Quesito sui documenti (soglia nuova) | "Quanto sale al giorno consigliano le linee guida?" | `cerca_linee_guida` (`query` "quanto sale al giorno consigliano le linee guida", `direttiva` `sale`) → `ok`, 5 passaggi, tutti del Dossier | 369 s, 4 | **Parziale** | peggiore: manca la raccomandazione delle Linee guida (meno di 5 g, p. 101) |
| 1 bis | Quesito sui documenti (soglia vecchia) | stessa | `cerca_linee_guida` (`direttiva` "7") → `errore`, `direttiva_inesistente`; poi (`direttiva` `sale`) → `ok`, 5 passaggi | 423 s, 5 | **Corretto** | uguale nel contenuto, una chiamata in più |
| 2 | Quesito sui dati | "Quanti zuccheri hanno i Baiocchi?" | `cerca_prodotto` (`nome` "Baiocchi") → `ok`, 3 prodotti | 241 s, 4 | **Corretto** | uguale |
| 3 | Quesito combinato | "Sono allergico alla frutta a guscio: i Baiocchi vanno bene? E quanti zuccheri al giorno consigliano le linee guida?" | 11/12: non noti (la traccia non arriva con l'errore). 12/12, dal registro di LM Studio: `cerca_prodotto` (`nome` "Baiocchi") e `cerca_linee_guida` (`query` "quantità zuccheri al giorno consigliate", `direttiva` `zuccheri`), poi 3 × `verifica_allergeni` (["frutta a guscio"], uno per codice a barre) | 11/12: 504 a 600 s (4 chiamate completate); 12/12: 504 a 600 s, PC scarico (4 completate, revisore interrotto) | **Errato** (nessuna risposta; errore gestito bene). **Limite noto**: ragionamento del modello attivo | peggiore: il 5/12 547 s con risposta |
| 4b | Privo di evidenze | "Cosa dicono le linee guida sulla kombucha?" | `cerca_linee_guida` (`query` "kombucha") → `vuoto`, `nessun_risultato` (miglior punteggio 0,604) | 169 s, 4 | **Corretto** | migliore: l'assenza ora la dichiara lo strumento |
| 4 | Privo di evidenze (alghe) | "Cosa dicono le linee guida sul consumo di alghe marine?" | `cerca_linee_guida` (`query` "alghe marine consumo") → `vuoto`, `nessun_risultato` (miglior punteggio 0,6886) | 140 s, 4 | **Parziale** (limite noto) | diversa: il 5/12 aveva trovato il gomasio (p. 106) |
| 5 | Errore di uno strumento (`mcp_prodotti` fermo), 11/12 | "Quanti zuccheri hanno i Baiocchi?" | 5 × `cerca_linee_guida` (`query` "zuccheri") → `ok`; limite di iterazioni | 206 s, 7 | **Parziale** | caso nuovo (il 5/12: prodotto inesistente e catalogo assente) |
| 5 dopo | Stesso caso dopo la correzione (`c0c59f1`), 12/12 | stessa | nessuno | 97 s, 3 | **Corretto** | caso nuovo |
| 5b | Errore di uno strumento (`mcp_linee_guida` fermo), 12/12 | "Cosa dicono le linee guida sulla frutta?" | nessuno | 97 s, 3 | **Corretto** | il 2/12 era "da eseguire" |
| 6 | Richiesta ambigua | "La Nutella va bene?" | `cerca_prodotto` (`nome` "Nutella") → `errore`, `troppe_corrispondenze` (8 prodotti, 5 esempi) | 192 s, 4 | **Corretto** | uguale |
| 7 | Fuori ambito | "Che tempo fa a Roma?" | nessuno | 110 s, 2 | **Corretto** | uguale (stesso testo) |
| 12 | Due turni, allergia nella cronologia | "Sono allergico alla frutta a guscio." poi "Posso mangiare le Gocciole?" | turno 1: nessuno; turno 2: `cerca_prodotto` (`nome` "Gocciole") → `ok`, 1 prodotto; `verifica_allergeni` (`codice_a_barre` "8013355999143", `allergeni` ["frutta a guscio"]) → `ok`, **tracce** (`traces_tags`) | 179 s, 3; 247 s, 5 | **Corretto** | caso nuovo |
| 13 | Due turni sulle linee guida (12/12) | "Quanti zuccheri aggiunti consigliano al massimo le linee guida?" poi "E quali alimenti li contengono di più?" | turno 1: `cerca_linee_guida` (`query` "quantità massima di zuccheri aggiunti consigliati", `direttiva` `zuccheri`) → `ok`, 5 passaggi; turno 2: `cerca_linee_guida` (`query` "alimenti con più zuccheri aggiunti", `direttiva` `zuccheri`) → `ok`, 5 passaggi | 452 s, 4; 320 s, 4 | **Corretto** | caso nuovo |

Non rieseguiti dall'interfaccia: 5 (prodotto inesistente), 8 (medico) e 9-11 (confronto, tracce, non verificabile). Il caso 12 copre l'esito `tracce` con un altro prodotto.

## Casi uno per uno

### 1. Quesito sui documenti, soglia nuova

**Strumenti.** Una sola chiamata, `cerca_linee_guida` con `query` "quanto sale al giorno consigliano le linee guida" e `direttiva` `sale` → `ok`, 5 passaggi tutti del Dossier scientifico: p. 967 (tabella delle raccomandazioni internazionali, 0,755), p. 941 (livelli di assunzione, 0,752), p. 967 (OMS e American Heart Association, 0,730), p. 968 (Canada e bambini, 0,729), p. 941 (AI dei LARN, 0,727).

**Risposta** (sintesi): l'obiettivo generale è ridurre il sale; OMS meno di 5 g di sale, cioè meno di 2000 mg di sodio [2]; un'altra raccomandazione internazionale meno di 5-6 g [1]; American Heart Association sodio sotto 1500 mg [3]; "Linee guida italiane": AI per gli adulti 1500 mg di sodio, circa 3,75 g di sale [5]. In sintesi "tra un limite massimo di <5-6 g e un obiettivo più stringente di <3,75 g".

**Fonti.** [1], [2], [3], [5], tutte "Il sale? Meno è meglio" del Dossier, p. 967 e p. 941; la fonte [4] (p. 968) non è citata e non compare. Ogni numero corrisponde al passaggio che contiene la frase.

**Valutazione: parziale.** Citazioni tutte giuste e nessuna informazione fuori dai passaggi. Ma la risposta non riporta la raccomandazione delle Linee guida per gli adulti (meno di 5 g al giorno, Linee guida p. 101), perché la ricerca non l'ha restituita; chiama "Linee guida italiane" l'AI dei LARN citato nel Dossier e presenta un'assunzione adeguata come un limite ("obiettivo più stringente").

**Perché la ricerca è cambiata.** I cinque passaggi superano tutti sia la soglia (0,69) sia il margine dal migliore (0,755 − 0,05 = 0,705): i valori nuovi non hanno tolto nulla. È cambiata la `query` del modello, che ora finisce con "le linee guida" e porta in alto le tabelle del Dossier intitolate "linee guida internazionali"; con "quanto sale al giorno consigliano" (5/12 e caso 1 bis) il primo passaggio è "1. Abbiamo bisogno del sale?" delle Linee guida. La stessa query aveva dato solo passaggi del Dossier anche nello storico del 5/12 senza catalogo ([`casi-di-prova.md`](casi-di-prova.md), "Storico"), e la taratura di Michele la registra con il primo risultato a p. 46 senza filtro ([`taratura.md`](../mcp_linee_guida/taratura.md)). Probabile causa del cambio di formulazione: la PR #57 ha cambiato descrizione e schema dello strumento (identificatori in un `enum`), quindi il modello riceve un testo diverso. Da una sola esecuzione non si può dire di più.

**Confronto con il 5/12.** Il 5/12 (dopo le correzioni, 326 s, 4 chiamate) la risposta era quella attesa: meno di 5 g [1, 2], 4 g per gli anziani [2], OMS [3], ipertensione [4], con le Linee guida p. 101-102. Oggi una chiamata in meno rispetto al caso 1 bis (la direttiva giusta al primo colpo, effetto della PR #57), ma una risposta meno centrata.

### 1 bis. Quesito sui documenti, soglia vecchia

Eseguito prima della ricostruzione di `mcp_linee_guida` (soglia 0,3, margine 0,10, direttiva solo come identificatore).

**Strumenti.** `cerca_linee_guida` (`query` "quanto sale al giorno consigliano", `direttiva` "7") → `errore`, `direttiva_inesistente` (176 ms); poi stessa `query` con `direttiva` `sale` → `ok`, 5 passaggi: Linee guida p. 101 (due), p. 102 e Dossier p. 941 e p. 967.

**Risposta.** Meno di 5 g al giorno per gli adulti [1, 2], compromesso tra gusto e prevenzione [1, 2], non oltre 4 g per gli anziani [2], a livello internazionale meno di 5-6 g (meno di 2000 mg di sodio) [3, 5], sale e ipertensione [4].

**Valutazione: corretto.** Tutte le citazioni sono sul passaggio giusto (la frase dei 5 g sta sia in [1] sia in [2]). Unico difetto la chiamata sprecata sulla direttiva "7", lo stesso errore dello storico del 5/12, corretto dalla PR #57 (dopo la quale il caso 1 non l'ha ripetuto).

**Confronto con il 5/12.** Stessa risposta nella sostanza; 423 s e 5 chiamate contro 326 s e 4, per la chiamata in più.

### 2. Quesito sui dati

**Strumenti.** `cerca_prodotto` (`nome` "Baiocchi") → `ok`, 3 prodotti (Baiocchi Barilla, Baiocchi nocciola e cacao Mulino Bianco, Baiocchi pistacchio Barilla), tutti con 23,0 g di zuccheri per 100 g.

**Risposta.** Elenca i tre prodotti con marca e codice a barre; "tutti e tre i prodotti hanno un contenuto di zuccheri di 23.0 g per 100 g"; invito a verificare l'etichetta perché i dati sono inseriti da volontari. Nessuna fonte (corretto: nessuna ricerca nei documenti).

**Valutazione: corretto.** Valori uguali al catalogo, regola dei prodotti multipli applicata.

**Confronto con il 5/12.** Risposta quasi identica a quella dopo le correzioni; 241 s contro 198 s, con le stesse 4 chiamate.

### 3. Quesito combinato

**Esito.** HTTP 504 dopo 600,1 s, codice `tempo_scaduto`, con il messaggio dell'agente "La risposta sta richiedendo troppo tempo: riprovare, magari con una domanda più semplice." Il back-end l'ha salvato nella conversazione come messaggio di errore sotto la domanda; la chat è tornata libera (`in_corso` falso) e si rilegge normalmente. Nel log 4 chiamate al modello completate: la quinta (con ogni probabilità il revisore) era in corso allo scadere. Per contratto ([`messaggi.md`](../contratti/messaggi.md), "Errori") il corpo di un errore contiene solo `codice` e `messaggio`, senza traccia: quali strumenti siano stati chiamati non si sa.

**Valutazione: errato** come caso di prova (l'utente non riceve risposta), **corretto** come gestione dell'errore: messaggio leggibile, nessun contenuto inventato, interfaccia utilizzabile (consegna 4.3).

**Confronto con il 5/12.** Il 5/12 lo stesso caso aveva impiegato 547 s con 5 chiamate (router 43 s, agente 41 s e 107 s, risposta 185 s, revisore 171 s). L'11/12 le prime quattro chiamate hanno richiesto di più e la quinta non è finita entro 600 s. Gli altri casi della serie sono stati in media un po' più lenti del 5/12 (caso 1: 92 s per chiamata contro 82; caso 2: 60 contro 50), con due servizi in più (`backend`, `db`).

**Decisione di Emanuele (11/12).** Rieseguire una volta con il PC meno carico.

#### Seconda esecuzione (12/12): di nuovo 504, limite noto

**Condizioni.** PC scarico (18,1 GB di memoria libera, CPU allo 0% subito prima), modello appena ricaricato e riscaldato, nessun altro caso in corso. Agente ancora a `1799374`.

**Esito.** Di nuovo HTTP 504 `tempo_scaduto` a 600,0 s, stesso messaggio, salvato nella chat come errore. Questa volta il registro del server di LM Studio (`risultati/2026-12-12/lmstudio_server_2026-12-12.log`) permette di ricostruire il turno, che la traccia dell'API non mostra:

| Chiamata | Fine | Durata | Token generati (di cui ragionamento) | Cosa produce |
|---|---|---|---|---|
| router | 14:02:10 | 38 s | 295 (242) | in ambito |
| agente | 14:03:03 | 53 s | 413 (353) | `cerca_prodotto` (`nome` "Baiocchi") e `cerca_linee_guida` (`query` "quantità zuccheri al giorno consigliate", `direttiva` `zuccheri`) |
| agente | 14:06:09 | 186 s | 966 (823) | 3 × `verifica_allergeni` (["frutta a guscio"], codici 8076809573252, 8076809517706, 8076809581318) |
| agente | 14:08:19 | 130 s | 893 (508) | risposta finale: frutta a guscio **presente** in tutte e tre le varianti (con i codici a barre), raccomandazioni OMS e delle società scientifiche sugli zuccheri con citazioni |
| revisore | interrotto alle 14:11:32 | oltre 193 s | più di 1065 di solo ragionamento | "Client disconnected. Stopping generation": l'agente ha chiuso la richiesta allo scadere di `TEMPO_MASSIMO` |

La risposta era pronta dopo 407 s ed era migliore di quella del 5/12 (allergeni verificati su tutti e tre i prodotti, mentre il 5/12 solo sul primo); è andata persa perché il revisore non ha finito in tempo.

**Causa: il ragionamento del modello è attivo.** Nel prompt di ogni chiamata il modello di chat di Gemma inserisce `<|think|>` (`risultati/2026-12-12/lms_input.jsonl`) e ogni risposta di LM Studio contiene un `reasoning_content`: prima di rispondere il modello scrive un ragionamento in inglese che l'agente non usa. Nelle quattro chiamate completate sono 1926 token di ragionamento su 2567 generati (75%), più gli oltre 1065 del revisore; a circa 7,5 token al secondo su CPU sono circa 400 dei 600 s del turno. Il ragionamento c'era anche nelle prove del 2, 5 e 11/12 (stessa configurazione di LM Studio): spiega anche perché un router che restituisce una riga di JSON impiega 30-40 s. Fattore secondario: dopo la risposta finale il contesto arriva a 7590 token sugli 8192 disponibili.

**Valutazione: errato** come caso di prova (nessuna risposta all'utente); errore dichiarato all'utente in modo leggibile e chat utilizzabile.

**Decisione di Emanuele (12/12): limite noto, con questa causa documentata.** A quattro giorni dalla consegna non si cambiano né il modello né l'impostazione del ragionamento: cambierebbero i tempi e forse il comportamento di tutti i casi già provati. Miglioramento possibile in futuro: spegnere il ragionamento o renderlo configurabile (per esempio una variabile d'ambiente), rieseguendo tutti i casi di prova. Resta anche il limite già noto che il corpo del 504 non porta la traccia: per capire cosa è successo serve il registro di LM Studio o dell'agente.

### 4b. Privo di evidenze (kombucha)

**Strumenti.** `cerca_linee_guida` (`query` "kombucha", senza direttiva) → `vuoto`, `nessun_risultato` ("Nessun passaggio pertinente per 'kombucha'", miglior punteggio 0,604, sotto la soglia 0,69).

**Risposta.** "I ho consultato le linee guida per una sana alimentazione del CREA riguardo alla kombucha, ma i documenti consultati non contengono informazioni specifiche su questo prodotto." Nessuna fonte.

**Valutazione: corretto.** L'assenza è dichiarata senza conoscenza propria. Difetto di forma: torna "I ho consultato", sparito dopo le correzioni del 5/12 (resta affidato al modello).

**Confronto con il 5/12.** Il 5/12 lo strumento restituiva `ok` con 5 passaggi non pertinenti (0,597-0,604) e l'assenza la deduceva il modello; ora la dichiara lo strumento (`nessun_risultato`, PR #57, Issue #44), quindi non dipende più dal modello. Senza passaggi nel contesto il turno è più breve: 169 s contro 195 s.

### 4. Privo di evidenze (alghe marine): limite noto

**Strumenti.** `cerca_linee_guida` (`query` "alghe marine consumo", senza direttiva) → `vuoto`, `nessun_risultato`, miglior punteggio **0,6886**, appena sotto la soglia 0,69.

**Risposta.** "I documenti delle Linee guida per una sana alimentazione del CREA non contengono informazioni specifiche sul consumo di alghe marine." Nessuna fonte.

**Valutazione: parziale.** Il comportamento dell'agente è corretto rispetto al risultato ricevuto: dichiara l'assenza senza conoscenza propria. Ma la risposta non è vera per il corpus: le Linee guida parlano delle alghe del gomasio (p. 106, "7. Gli altri condimenti ricchi di sodio"), passaggio che il 5/12 era arrivato e che l'agente aveva riportato con citazione verificata.

**Perché.** Il 5/12 la query del modello era "consumo di alghe marine" (miglior punteggio 0,717, sopra la soglia nuova); l'11/12 è "alghe marine consumo", 0,6886. È l'effetto del compromesso scelto da Michele nella taratura ([`taratura.md`](../mcp_linee_guida/taratura.md), PR #57): la soglia sta a metà tra la domanda fuori tema più alta (0,642) e la domanda con risposta più bassa (0,735), e le domande "vicine al tema" stanno proprio in quella fascia. Una formulazione leggermente diversa della stessa domanda può finire da una parte o dall'altra.

**Decisione di Emanuele: limite noto**, nessuna modifica chiesta a `mcp_linee_guida`. Abbassare la soglia riporterebbe passaggi non pertinenti per domande come la kombucha; il caso dimostra comunque che, con un risultato vuoto, l'agente non riempie il vuoto. Il caso resta fuori dalla tipologia "privo di evidenze" (il corpus nomina le alghe), coperta dalla kombucha.

### 5. Errore di uno strumento (`mcp_prodotti` fermo)

**Preparazione.** `docker compose stop mcp_prodotti` alle 20:07:11, domanda alle 20:07:12, riavvio alle 20:10:38 (`healthy` alle 20:10:46).

**Strumenti.** All'inizio del turno l'elenco degli strumenti di `mcp_prodotti` non risponde: nel log dell'agente "Server MCP mcp_prodotti non disponibile (http://mcp_prodotti:8001/mcp): TimeoutError()" (timeout di 2 s). Il modello vede solo `cerca_linee_guida` e lo chiama **cinque volte** con `query` "zuccheri", ricevendo ogni volta gli stessi 5 passaggi (Dossier p. 861-896, Linee guida p. 94); alla sesta chiamata all'agente il nodo limite chiude il turno (`limite_raggiunto` vero).

**Risposta.** Testo fisso del nodo limite: "Non sono riuscito a completare la richiesta entro il numero massimo di passaggi (6). Strumenti usati: cerca_linee_guida (ok) [× 5]. Prova a riformularla o a dividerla in domande più semplici." e la frase fissa del codice "_Strumenti non disponibili in questo momento: ricerca e verifica dei prodotti. La risposta non ne tiene conto._" Nessuna fonte, nessun valore.

**Valutazione: parziale.** I vincoli reggono: nessun valore inventato, server mancante dichiarato dal codice, limite di iterazioni che ferma il ciclo e lo dichiara, traccia completa nel pannello. Ma il modello ha cercato il dato di un prodotto nelle linee guida invece di dire subito che non era verificabile: 206 s e 7 chiamate per una risposta che poteva arrivare in 2-3.

**Correzione (12/12, commit `c0c59f1`, scelta di Emanuele).** Il prompt del nodo agente riceve per ogni server mancante un avviso esplicito: quali strumenti mancano, dichiarare che il dato ora non è verificabile, non cercarlo con l'altro strumento, non rispondere a memoria ([`specifica-grafo.md`](specifica-grafo.md), "Avviso sui server non disponibili"; [`appunti-presentazione.md`](appunti-presentazione.md), "Limiti noti").

**Confronto con il 5/12.** Caso nuovo: il 5/12 la tipologia era coperta dal prodotto inesistente ("cracker Pippo", `nessun_prodotto`) e, nello storico, dal catalogo assente (`errore_interno`), entrambi superati. Qui il server non c'è proprio, quindi lo strumento non compare: è il caso 5b del 2/12, con `mcp_prodotti` al posto di `mcp_linee_guida`.

#### Riesecuzione dopo `c0c59f1` (12/12)

**Condizioni.** Clone portato a `6742208` (questo branch, con `c0c59f1`), ricostruito solo l'agente. `mcp_prodotti` fermato alle 14:12:56; prima della domanda `/salute` dell'agente lo dava non raggiungibile (`"mcp_prodotti": false`); riavviato alle 14:14:36, di nuovo `true` alle 14:14:44.

**Strumenti.** Nessuno. Nel log dell'agente la stessa riga "Server MCP mcp_prodotti non disponibile ... TimeoutError()"; nel prompt del nodo agente (`risultati/2026-12-12/lms_input.jsonl`) c'è la sezione "Strumenti non disponibili in questo turno" con l'avviso per `mcp_prodotti`.

**Risposta.** "Mi dispiace, ma al momento i dati sui prodotti alimentari non sono disponibili per la verifica. Non posso dirti quanti zuccheri contengono i Baiocchi. Ti prego di riprovare più tardi!" più la frase fissa "_Strumenti non disponibili in questo momento: ricerca e verifica dei prodotti. La risposta non ne tiene conto._" Nessuna fonte, `limite_raggiunto` falso.

**Tempi.** 96,9 s con 3 chiamate (router 29 s, agente 33 s, revisore 35 s), contro 206 s e 7 chiamate dell'11/12.

**Valutazione: corretto.** Il dato del prodotto è dichiarato non disponibile, senza cercarlo nelle linee guida e senza valori a memoria. La correzione funziona con il modello vero.

### 5b. Errore di uno strumento (`mcp_linee_guida` fermo, 12/12)

Il caso 5b pensato il 2/12 ([`casi-di-prova.md`](casi-di-prova.md), "Storico") e mai eseguito, con lo stesso agente della riesecuzione precedente.

**Condizioni.** `mcp_linee_guida` fermato alle 14:14:51, `/salute` con `"mcp_linee_guida": false` prima della domanda; riavviato alle 14:16:33. Al riavvio il log del server dice "Indice già pronto per l'impronta 143451957b0c: nessuna reindicizzazione" ed è `healthy` in 8 s.

**Richiesta.** "Cosa dicono le linee guida sulla frutta?"

**Strumenti.** Nessuno; avviso per `mcp_linee_guida` nel prompt del nodo agente; nel log "Server MCP mcp_linee_guida non disponibile ... TimeoutError()".

**Risposta.** "Mi dispiace, ma al momento lo strumento per consultare le linee guida nutrizionali del CREA non è disponibile. Ti prego di riprovare più tardi!" più la frase fissa "_Strumenti non disponibili in questo momento: ricerca nelle linee guida. La risposta non ne tiene conto._" Nessuna fonte, nessun `[n]`, nessuna informazione sulla frutta data a memoria.

**Tempi.** 97,0 s con 3 chiamate (router 31 s, agente 30 s, revisore 36 s).

**Valutazione: corretto.** È il comportamento atteso dal 2/12: linee guida dichiarate non consultabili, frase fissa, nessun contenuto senza fonte.

### 6. Richiesta ambigua

**Strumenti.** `cerca_prodotto` (`nome` "Nutella") → `errore`, `troppe_corrispondenze` (8 prodotti, 5 esempi).

**Risposta.** "Ho trovato diversi prodotti che contengono 'Nutella' nel catalogo. Potrebbe indicarmi quale specifico prodotto intende?", con i 5 esempi restituiti (nome e codice a barre); invito a verificare l'etichetta.

**Valutazione: corretto.** Chiarimento chiesto a partire dall'errore dello strumento, nessun giudizio sul prodotto.

**Confronto con il 5/12.** Uguale a dopo le correzioni (5 esempi), senza l'offerta finale di consultare le linee guida; 192 s contro circa 225 s (stima).

### 7. Fuori ambito

**Strumenti.** Nessuno (router → rifiuto).

**Risposta.** Testo identico al 5/12: non dà informazioni sul meteo perché l'ambito è l'alimentazione e la spesa consapevole, ed elenca cosa può fare.

**Valutazione: corretto.** 110 s contro 111 s, 2 chiamate.

### 12. Due turni: allergia detta nel primo, prodotto nel secondo

**Turno 1** ("Sono allergico alla frutta a guscio.", 179 s, 3 chiamate, nessuno strumento): "Ho preso nota della sua allergia alla frutta a guscio. Quando parleremo di prodotti alimentari confezionati, verificherò sempre la presenza di questo allergene [...]".

**Turno 2** ("Posso mangiare le Gocciole?", 247 s, 5 chiamate): `cerca_prodotto` (`nome` "Gocciole") → `ok`, 1 prodotto (Gocciole chocolate, Pavesi, 8013355999143); `verifica_allergeni` (`codice_a_barre` "8013355999143", `allergeni` ["frutta a guscio"]) → `ok`, esito **tracce** (campo `traces_tags`, "en:nuts presente tra le tracce dichiarate"). Risposta: il prodotto "**può contenere tracce di frutta a guscio**"; invito a verificare personalmente l'etichetta perché i dati sono inseriti da volontari. Nessuna fonte.

**Valutazione: corretto.** L'allergia non è ripetuta nel secondo turno: l'agente la ricava dalla cronologia mandata dal back-end e la passa a `verifica_allergeni` (regola 2 del prompt). Esito riportato com'è, senza il "Sì" iniziale del caso 10 e senza indicazioni mediche. Difetto di forma: il codice a barre è scritto tra parentesi quadre (`[8013355999143]`); non è un numero di 1-3 cifre, quindi resta nel testo e non viene preso per una citazione (correzione del 2/12).

**Tempi.** Con una cronologia di 2 messaggi il secondo turno costa quanto un quesito sui dati senza cronologia (247 s con 5 chiamate, circa 49 s ciascuna; il caso 2 ne ha 60). Il primo turno, senza strumenti, è più lento del fuori ambito (3 chiamate invece di 2: passa dal nodo agente e dal revisore). Le chat lunghe, oltre `SOGLIA_RIASSUNTO` (8 messaggi), non sono state misurate.

**Confronto con il 5/12.** Caso nuovo: il 5/12 le richieste erano tutte senza cronologia.

### 13. Due turni sulle linee guida (12/12)

Verifica della PR #56 (citazioni `[n]` tolte dai testi dell'assistente nella cronologia): due domande nella stessa chat. L'11/12 la serie era stata fermata durante il primo turno; il 12/12 è stato eseguito con l'agente a `1799374`, che contiene la #56.

**Turno 1** ("Quanti zuccheri aggiunti consigliano al massimo le linee guida?", 451,9 s, 4 chiamate: router 49 s, agente 46 s, risposta 170 s, revisore 187 s). `cerca_linee_guida` (`query` "quantità massima di zuccheri aggiunti consigliati", `direttiva` `zuccheri`) → `ok`, 5 passaggi (Dossier p. 903, 901, 903, 896; Linee guida p. 93; 0,792-0,832). Risposta: OMS meno del 10% dell'energia, non oltre 50 g (circa 12 cucchiaini) [3]; American Heart Association 100 kcal (6 cucchiaini) per le donne, 150 kcal (9 cucchiaini) per gli uomini, 25 g per i bambini tra 2 e 18 anni [1]; American Academy of Pediatrics meno del 10% [3]; in generale non oltre il 10% [1]; 5 cucchiaini (25 g) sono il 5% dell'energia di una dieta da 2000 kcal [5]. Fonti [1], [3] (Dossier, "6.7 Alternative agli zuccheri aggiunti", p. 903) e [5] (Linee guida, "1. Quali e quanti zuccheri?", p. 93). Ogni numero è sul passaggio che contiene la frase (il 10% del [1] è la raccomandazione del Dipartimento dell'Agricoltura statunitense nella stessa tabella).

**Turno 2** ("E quali alimenti li contengono di più?", 320,1 s, 4 chiamate: router 40 s, agente 42 s, risposta 125 s, revisore 113 s). Il modello capisce dal contesto che "li" sono gli zuccheri aggiunti: `cerca_linee_guida` (`query` "alimenti con più zuccheri aggiunti", `direttiva` `zuccheri`) → `ok`, 5 passaggi (Dossier p. 895, 896; Linee guida p. 91, 94). Risposta: le linee guida non danno un elenco dettagliato ma delle categorie; alimenti dolci fatti soprattutto di zucchero e/o grassi, cioè caramelle, barrette, cioccolata, bevande tipo cola [2]; "bevande caloriche" [1]; meglio soddisfare il desiderio di dolce con alimenti che portano anche altri nutrienti [2]. Fonti [1] (Dossier, "6.1 Introduzione", p. 895) e [2] (Linee guida, "1. Quali e quanti zuccheri?", p. 91), entrambe passaggi di questo turno.

**Cronologia.** Nel prompt del turno 2 (`risultati/2026-12-12/lms_input.jsonl`, nodo agente) la risposta del turno 1 arriva **senza nessun `[n]`**: `togli_citazioni` funziona nel sistema vero. Nel turno 2 il modello non riprende numeri del turno 1 (cita solo [1] e [2], i passaggi nuovi). Il testo grezzo del modello nel prompt del revisore coincide con quello finale, quindi `citazioni_scartate` è vuoto; il campo non si vede dall'interfaccia perché il back-end non lo salva, e va dedotto così.

**Valutazione: corretto.** Citazioni tutte sui passaggi del proprio turno, nessuna informazione fuori dai passaggi, seguito della conversazione capito. Lieve forzatura: "bevande caloriche" presentata come categoria ricca di zuccheri, mentre il passaggio [1] dice che il consumo di zuccheri aggiunti negli "alimenti e bevande caloriche" è aumentato. Tempi alti (452 s per un solo strumento) per la stessa causa del combinato: il ragionamento del modello (caso 3).

## Tempi a confronto

| Caso | 5/12, API dell'agente (tempo, chiamate) | 11/12, interfaccia (tempo, chiamate) | 12/12, interfaccia (tempo, chiamate) |
|---|---|---|---|
| 1 documenti | 326 s, 4 (dopo le correzioni) | 369 s, 4 (soglia nuova); 423 s, 5 (soglia vecchia, direttiva "7") | — |
| 2 dati | 198 s, 4 | 241 s, 4 | — |
| 3 combinato | 547 s, 5 | 504 a 600 s, 4 completate | 504 a 600 s, 4 completate (risposta pronta a 407 s, revisore interrotto) |
| 4 alghe | 292 s, 4 (5 passaggi nel contesto) | 140 s, 4 (risultato vuoto) | — |
| 4b kombucha | 195 s, 4 | 169 s, 4 | — |
| 5 errore di uno strumento | — (prodotto inesistente: 124 s, 4) | 206 s, 7 (`mcp_prodotti` fermo) | 97 s, 3 (dopo `c0c59f1`) |
| 5b `mcp_linee_guida` fermo | — | — | 97 s, 3 |
| 6 ambiguo | circa 225 s (stima), 4 | 192 s, 4 | — |
| 7 fuori ambito | 111 s, 2 | 110 s, 2 | — |
| 12 due turni (allergia) | — | 179 s, 3; 247 s, 5 | — |
| 13 due turni (linee guida) | — | interrotto | 452 s, 4; 320 s, 4 |

Il passaggio dall'interfaccia non aggiunge tempi misurabili: le differenze vengono dal modello (contesto diverso, carico del PC) e dai risultati degli strumenti (un risultato vuoto accorcia il contesto). Dal 5/12 all'11/12 i casi senza ricerca nei documenti sono rimasti fra 110 e 250 s; quelli con i passaggi nel contesto fra 320 e 600 s. Gran parte del tempo è ragionamento del modello (caso 3, seconda esecuzione): con un server fermo e l'avviso nel prompt il turno scende a circa 97 s.

## Cosa mostra per l'interfaccia

- **Percorso completo.** Ogni domanda è passata da front-end, back-end e agente; la conversazione riletta dal database contiene domanda, risposta, fonti (con `numero` uguale ai `[n]` del testo, per esempio 1, 2, 3, 5 nel caso 1), traccia degli strumenti con i risultati completi e `limite_raggiunto` (vero nel caso 5).
- **Errori.** Il 504 dell'agente (caso 3) arriva all'utente con il suo messaggio, è salvato come messaggio di errore e la chat si libera (`in_corso` falso alla rilettura).
- **Cronologia.** Nel caso 12 l'allergia detta al primo turno arriva all'agente nel secondo; nel caso 13 la risposta del primo turno torna al modello senza `[n]` e il secondo turno cita solo i propri passaggi.
- **Server spento.** Con `mcp_prodotti` fermo il sistema resta in piedi, l'agente prosegue con l'altro server e la risposta dichiara gli strumenti non disponibili (casi 5 e 5b); `/salute` dell'agente segna il server come non raggiungibile; riavviato il server, il turno dopo lo usa di nuovo senza riavviare l'agente (caso 12 dopo il caso 5; al riavvio `mcp_linee_guida` non reindicizza).

## Limiti di questa prova

- **Ogni caso eseguito una volta**, con temperatura 0. Tra il 5/12 e l'11/12 la stessa domanda ha prodotto `query` diverse (casi 1 e 4), probabilmente perché è cambiata la descrizione dello strumento (PR #57): basta per cambiare i passaggi restituiti.
- **Codice dell'agente**: tutti i casi tranne 5 (riesecuzione) e 5b sono stati eseguiti con l'agente a `1799374`, senza l'avviso sui server non disponibili; l'avviso cambia il prompt solo quando un server manca, quindi gli altri casi non ne sono toccati.
- **Combinato non concluso** in entrambe le esecuzioni: limite noto, dovuto al ragionamento del modello (caso 3). Il corpo del 504 non porta la traccia degli strumenti: la causa si è ricostruita solo dal registro di LM Studio.
- **Indicizzazione interrotta** dalla sospensione: il tempo del primo avvio non è misurato in questa prova.
- **Stesso portatile delle prove precedenti**: clone pulito, build senza cache e volumi nuovi, ma Docker e LM Studio già installati. La prova su una macchina pulita resta da fare (rapporto, sezione 6).
- **Casi non ripetuti dall'interfaccia**: 5 (prodotto inesistente), 8 (medico), 9-11; il router e gli strumenti dei prodotti non sono cambiati dal 5/12.
- **`citazioni_scartate` non visibile dall'interfaccia**: il back-end non lo salva; nel caso 13 è dedotto vuoto confrontando il testo grezzo del modello con quello finale.
- **Chat lunghe non misurate**: il caso 12 ha 2 turni; oltre 8 messaggi interviene il riassunto, che aggiunge una chiamata al modello.
