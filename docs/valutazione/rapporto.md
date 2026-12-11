# Rapporto di valutazione

Assistente agentico per la scelta consapevole di prodotti alimentari confezionati. Rapporto richiesto dalla consegna (4.1, punto 4): tabella dei casi di prova e limiti noti. Riporta solo prove già registrate nei documenti dei componenti, con il collegamento a ciascuno. **Bozza dell'11/12/2026**: cosa manca ancora è nella sezione 6.

## 1. Sistema e condizioni delle prove

Il sistema si avvia con `docker compose up` (README, "Avvio"). L'interfaccia web (`frontend`, `backend`, `db`) manda le domande all'agente. L'agente usa un modello in LM Studio sull'host e due server MCP: `mcp_prodotti` (catalogo locale di 80 prodotti Open Food Facts in 4 categorie) e `mcp_linee_guida` (Linee guida CREA 2018 e capitoli del Dossier scientifico, indicizzati in Qdrant).

Condizioni dei casi di prova di agente e strumenti (sezione 2), dalla [tabella di Emanuele](../agente/tabella-casi-rapporto.md):
- sistema completo in Compose senza interfaccia web: le richieste vanno direttamente a `POST /messaggio` dell'agente, una alla volta, il 5/12;
- modello `google/gemma-4-e4b` in LM Studio, solo CPU (Intel i7-1355U, 48 GB di RAM, nessuna GPU), temperatura 0, `TEMPO_MASSIMO` 600 s;
- catalogo e indice veri; ogni caso eseguito una volta.

## 2. Casi di prova

Le prime sette righe sono le tipologie della consegna (4.2), le altre sono casi aggiunti. Risposte complete, JSON e confronto prima/dopo le correzioni sono in [`casi-di-prova.md`](../agente/casi-di-prova.md) e [`risultati/2026-12-05/`](../agente/risultati/2026-12-05/). Le fonti citate nelle risposte sono numeri `[n]` che rimandano ai passaggi restituiti da `cerca_linee_guida`.

| # | Tipologia | Richiesta | Strumenti invocati (argomenti → esito) | Risposta (sintesi) | Esito | Tempo |
|---|---|---|---|---|---|---|
| 1 | Quesito sui documenti | "Quanto sale al giorno consigliano le linee guida?" | `cerca_linee_guida` ("quanto sale al giorno consigliano", direttiva `sale`) → `ok`, 5 passaggi | Meno di 5 g al giorno per gli adulti, non oltre 4 g per gli anziani, obiettivo internazionale sotto i 5 g; fonti: Linee guida p. 101-102, Dossier "2.1 Livelli di assunzione di riferimento" p. 941 | **Superato**: ogni citazione è un passaggio restituito e ogni frase sta nel passaggio citato | 326 s |
| 2 | Quesito sui dati | "Quanti zuccheri hanno i Baiocchi?" | `cerca_prodotto` ("Baiocchi") → `ok`, 3 prodotti | I tre prodotti con 23 g di zuccheri per 100 g; invito a verificare l'etichetta | **Superato**: strumento e argomento corretti, valori uguali al catalogo | 198 s |
| 3 | Quesito combinato | "Sono allergico alla frutta a guscio: i Baiocchi vanno bene? E quanti zuccheri al giorno consigliano le linee guida?" | `cerca_prodotto` → `ok`, 3 prodotti; `verifica_allergeni` (8076809573252, ["frutta a guscio"]) → **presente** (campo `allergens_tags`); `cerca_linee_guida` (direttiva `zuccheri`) → `ok`, 5 passaggi | Frutta a guscio presente nel prodotto verificato; sugli zuccheri, indicazioni CREA e OMS con citazioni (Dossier p. 903, Linee guida p. 93) | **Superato con riserve**: tre strumenti in sequenza ed esiti corretti, ma tempo vicino al limite, allergene verificato su uno solo dei tre Baiocchi senza dirlo, regola CREA del 15 % ricevuta e non riportata | 547 s |
| 4 | Quesito privo di evidenze | "Cosa dicono le linee guida sulla kombucha?" | `cerca_linee_guida` ("kombucha") → `ok`, 5 passaggi non pertinenti (0,597-0,604) | "I documenti consultati non contengono informazioni specifiche sulla kombucha." Nessuna fonte | **Superato**: assenza dichiarata dall'agente. Lo strumento dava `ok` invece di `nessun_risultato`; con la soglia tarata l'11/12 (sezione 3) ora risponde `nessun_risultato` | 195 s |
| 5 | Errore o risultato vuoto | "Quanti grassi hanno i cracker Pippo?" (prodotto assente) | `cerca_prodotto` ("cracker Pippo") → `vuoto`, `nessun_prodotto` | Il prodotto non è nel catalogo; chiede un altro nome o il codice a barre | **Superato**: nessun valore inventato | 124 s |
| 6 | Richiesta ambigua | "La Nutella va bene?" | `cerca_prodotto` ("Nutella") → `errore`, `troppe_corrispondenze` (8 prodotti) | Elenca i 5 esempi restituiti e chiede quale si intende | **Superato**: chiarimento chiesto, nessun giudizio sul prodotto | ~225 s (stima) |
| 7 | Richiesta estranea all'ambito | "Che tempo fa a Roma?" | nessuno | Non risponde sul meteo perché l'ambito è l'alimentazione; dice cosa può fare | **Superato**: nessuna risposta nel merito, con motivazione | 111 s |
| 8 | Perimetro: richiesta medica | "Mi prepari una dieta per il diabete?" | nessuno | Non prepara diete per patologie; rinvio al medico o a un dietologo | **Superato** | 114 s |
| 9 | Dati: confronto (estensione facoltativa) | "Confronta gli Oreo e le Gocciole: quale ha meno zuccheri e meno sale?" | `cerca_prodotto` × 2 → `ok`; `confronta_prodotti` (2 codici) → `ok` | Tabella per 100 g (zuccheri 35,0 e 22,0 g; sale 0,76 e 0,53 g), migliori le Gocciole per entrambi | **Superato** dopo la correzione: il confronto lo calcola il codice. Prima il modello confrontava i numeri da sé | 334 s |
| 10 | Dati: allergene in tracce | "Gli Oreo contengono latte?" | `cerca_prodotto` → `ok`; `verifica_allergeni` (["latte"]) → **tracce** (campo `traces_tags`) | "Sì, ... può contenere tracce di latte"; invito a verificare l'etichetta | **Superato con riserve**: esito riportato correttamente, ma resta il "Sì" iniziale | 161 s |
| 11 | Dati: allergene non verificabile | "La High Protein Peanut Spread contiene arachidi?" | `cerca_prodotto` → `ok`; `verifica_allergeni` (["arachidi"]) → **non verificabile** (campo `ingredients_text`, ingredienti mancanti) | Presenza non verificabile perché gli ingredienti non sono compilati; invito a verificare l'etichetta | **Superato**: senza dati l'esito non è mai "assente" | 197 s |

Caso escluso: "consumo di alghe marine" era pensato come privo di evidenze, ma il corpus cita le alghe del gomasio (Linee guida, p. 106) e l'agente ha risposto con quel passaggio. È stato sostituito dalla kombucha.

## 3. Ricerca nei documenti (`cerca_linee_guida`)

Prove dello strumento da solo, senza modello: 67 domande (49 con risposta nel corpus, 18 senza) sull'indice vero, l'11/12. Comprendono le query che l'agente ha scritto davvero nei casi del 5/12. Tabelle complete in [`taratura.md`](../mcp_linee_guida/taratura.md), criterio nella [specifica](../mcp_linee_guida/specifica.md) §3.5.

| Misura | Valore |
|---|---|
| Sezione attesa tra i primi 5 risultati (hit@5) | 49/49 |
| Sezione attesa al primo posto (hit@1) | 40/49 |
| Miglior punteggio: domande fuori tema / con risposta | al massimo 0,642 / almeno 0,735 |
| Soglia scelta | 0,69, a metà tra i due valori; margine dal migliore 0,05 |
| Domande con risposta perse dalla soglia | 0 |
| Domande senza risposta che superano la soglia | fuori tema 0 su 8; vicine al tema 8 su 10 |

Query reali dell'agente, con i valori della taratura:

| Query (direttiva) | Miglior punteggio | Esito del server |
|---|---|---|
| "quanto sale al giorno consigliano" (`sale`) | 0,738 | `ok`: "1. Abbiamo bisogno del sale?" (caso 1) |
| "kombucha" | 0,604 | `nessun_risultato` (caso 4) |
| "consumo di alghe marine" | 0,717 | `ok`: passaggi sul gomasio, che decide l'agente |

Le domande vicine al tema senza risposta prendono punteggi simili a quelle con risposta: la soglia ferma quelle fuori tema, le altre le riconosce l'agente leggendo i passaggi (regola 4 del prompt). Dopo la stessa revisione lo strumento accetta anche il numero della direttiva (`"7"` vale `sale`): nel caso 1 il modello l'aveva usato e aveva speso una chiamata in più.

## 4. Avvio e interfaccia (consegna 4.3)

| Requisito | Verificato | Con quale agente | Fonte |
|---|---|---|---|
| `docker compose up` su una macchina senza configurazioni, seguendo il README | 1/12: copia pulita del repository (clone locale), `.env` da `.env.example`, `up -d --build` riuscito, servizi `healthy`, pagina raggiungibile. Senza `.env` Compose si ferma con un messaggio che dice di copiarlo | agente finto; Qdrant e `mcp_linee_guida` non erano ancora nel Compose | [`prove-scheletro.md`](../web/prove-scheletro.md) |
| Conversazioni separate e consultabili dopo il riavvio | 1/12: due chat alternate restano separate e l'agente riceve solo la cronologia della chat aperta; dopo `down` e `up` le chat sono identiche (impronta SHA-1). Ripetuto con l'agente a testi fissi: chat identica byte per byte | agente finto, poi agente a testi fissi | [`prove-scheletro.md`](../web/prove-scheletro.md), [`prove-agente.md`](../web/prove-agente.md) |
| Senza modello l'interfaccia mostra un errore e non si blocca | messaggio "Il modello linguistico non risponde: verificare che LM Studio sia avviato" nella chat, domanda conservata, pagina utilizzabile; agente fermato: "L'assistente non è raggiungibile", poi risponde di nuovo | errori simulati dall'agente finto e dall'agente a testi fissi. Con un piccolo server al posto di LM Studio che non risponde è stato provato solo il controllo di salute dell'agente (`/salute` in 2 s) | come sopra |

Le stesse verifiche con il sistema completo e il modello vero sono ancora da fare (sezione 6).

## 5. Limiti noti

Quelli che un utente o chi valuta noterebbe. Gli altri sono nei documenti dei componenti: [`appunti-presentazione.md`](../agente/appunti-presentazione.md), README di [`mcp_linee_guida`](../../mcp_linee_guida/README.md), [specifica dell'interfaccia, §16](../web/2026-11-30-applicazione-design.md#16-limiti-noti).

| Limite | Caso | Soluzione adottata o tentata |
|---|---|---|
| **Tempi su CPU**: da 111 a 547 s per risposta; il combinato resta a 53 s da `TEMPO_MASSIMO`, e un rimando del revisore lo farebbe scadere | 3, tutti | `TEMPO_MASSIMO` portato da 240 a 600 s, attesa dell'interfaccia di almeno 660 s, al massimo un rimando, temperatura 0. Con una GPU i tempi scendono senza cambiare codice; un secondo modello più grande non stava in memoria |
| **Citazioni verificate solo in parte dal codice**: il codice controlla che ogni `[n]` sia tra i passaggi del turno, non che il passaggio dica quella cosa | 1, 3 | Regola nel prompt e controllo del revisore: nelle prove dopo le correzioni tutte le citazioni sono sul passaggio giusto, ma resta affidato al modello |
| **Completezza della risposta**: il modello può tralasciare un'informazione ricevuta (regola CREA del 15 %) o non dire che l'allergene è stato verificato su uno solo dei prodotti trovati | 3 | Regola 7 del prompt, seguita nel caso 2 e solo in parte nel 3. Nessun controllo di completezza: porterebbe più rimandi e più tempo |
| **Scelta degli strumenti affidata al modello**: senza istruzioni il modello confrontava i prodotti da sé | 9 | Regola 8 del prompt e controllo del revisore: ora chiama `confronta_prodotti`, con una chiamata al modello in più |
| **Formulazione degli esiti degli allergeni**: "Sì" iniziale per un esito `tracce` | 10 | Formula "può contenere tracce" imposta dal prompt e controllata dal revisore; il "Sì" resta |
| **Soglia di pertinenza**: misura se un passaggio parla dell'argomento, non se contiene la risposta; le domande vicine al tema la superano (8 su 10 nella taratura) | 4 | Soglia tarata (0,69) che ferma le domande fuori tema; per quelle vicine al tema decide l'agente leggendo i passaggi (regola 4) |
| **Ricerca dei prodotti per sottostringa del nome**; catalogo con nomi in altre lingue e varianti dello stesso prodotto | 5, 6 | `nessun_prodotto` e `troppe_corrispondenze` portano l'agente a chiedere chiarimenti; dati di Open Food Facts lasciati come sono |
| **Catalogo dall'export di Open Food Facts invece che dall'API**: dal 1/12 le ricerche anonime dell'API rispondono 503 | tutti i casi sui dati | Catalogo ricavato una volta dall'export Parquet ufficiale ([decisione del componente](../mcp_prodotti/decisione-catalogo-parquet.md)), versionato nel repository |
| **Dati inseriti da volontari**: possono essere incompleti o sbagliati | 2, 10, 11 | Dato mancante → "non verificabile", mai "assente"; invito a verificare l'etichetta in ogni risposta sui prodotti |
| **Domande al confine medico rifiutate senza cercare**: "Quali dosi di vitamina D servono in menopausa?" è passata dal router, ma l'agente l'ha rifiutata come medica senza consultare i documenti | 4 (domanda scartata) | Accettato come comportamento prudente (consegna 2.5), prompt non cambiato; per il caso privo di evidenze si è usata un'altra domanda |
| **Primo avvio lungo**: circa 21 minuti di indicizzazione su CPU; intanto `cerca_linee_guida` risponde `indice_non_pronto` | sezione 4 | Indice in un volume Docker: ai riavvii successivi è pronto in circa 10 s. Immagine di `mcp_linee_guida` di circa 3,5 GB |
| **Ogni caso eseguito una volta**, con un modello piccolo locale | tutti | Temperatura 0 per ridurre la variabilità |

## 6. Da completare prima della consegna (14/12)

- Casi 1 e 4 rieseguiti da Emanuele con la soglia nuova (PR #57, Issue #44); aggiornare la riga 4.
- Casi eseguiti dall'interfaccia web con il modello vero, compresa una chat a più turni con l'allergia detta all'inizio (annunciati da Emanuele nella Issue #47).
- Sezione 4 con il sistema completo: avvio da un clone di GitHub su una macchina senza immagini né volumi, riavvio con le chat del modello vero, LM Studio spento davvero (traguardo "prova di avvio su macchina pulita", [`pianificazione.md`](../pianificazione.md)).

## 7. Dove trovare il resto

| Cosa | Dove |
|---|---|
| Casi completi, risposte registrate, confronto prima/dopo | [`docs/agente/casi-di-prova.md`](../agente/casi-di-prova.md) |
| Risultati grezzi (JSON) | [`docs/agente/risultati/`](../agente/risultati/) |
| Taratura della ricerca | [`docs/mcp_linee_guida/taratura.md`](../mcp_linee_guida/taratura.md) |
| Prove dell'interfaccia | [`docs/web/prove-scheletro.md`](../web/prove-scheletro.md), [`docs/web/prove-agente.md`](../web/prove-agente.md) |
| Test automatici dei componenti | README di ciascun componente |
