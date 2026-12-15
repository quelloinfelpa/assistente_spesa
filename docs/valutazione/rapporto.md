# Rapporto di valutazione

Assistente agentico per la scelta consapevole di prodotti alimentari confezionati. Rapporto richiesto dalla consegna (4.1, punto 4): tabella dei casi di prova e limiti noti. Riporta solo prove già registrate nei documenti dei componenti, con il collegamento a ciascuno. **Versione definitiva del 13/12/2026**: le verifiche non eseguite sono nella sezione 6.

## 1. Sistema e condizioni delle prove

Il sistema si avvia con `docker compose up` (README, "Avvio"). L'interfaccia web (`frontend`, `backend`, `db`) manda le domande all'agente. L'agente usa un modello in LM Studio sull'host e due server MCP: `mcp_prodotti` (catalogo locale di 80 prodotti Open Food Facts in 4 categorie) e `mcp_linee_guida` (Linee guida CREA 2018 e capitoli del Dossier scientifico, indicizzati in Qdrant).

I casi sono stati eseguiti in due serie, dalla [tabella di Emanuele](../agente/tabella-casi-rapporto.md):
- **5/12, API dell'agente.** Sistema completo in Compose senza interfaccia web: le richieste vanno direttamente a `POST /messaggio` dell'agente, una alla volta.
- **11-12/12, interfaccia web.** Sistema completo con i 7 servizi, da un clone pulito di GitHub con immagini costruite senza cache e volumi nuovi. Le domande passano dall'API della pagina (front-end → back-end → agente) e la conversazione viene riletta dal database. Soglia di `cerca_linee_guida` tarata (0,69, PR #57). Resoconto in [`prove-sistema-completo.md`](../agente/prove-sistema-completo.md).

In entrambe: modello `google/gemma-4-e4b` in LM Studio, solo CPU (Intel i7-1355U, 48 GB di RAM, nessuna GPU), temperatura 0, `TEMPO_MASSIMO` 600 s; catalogo e indice veri; ogni caso eseguito una volta.

## 2. Casi di prova

### 2.1 Tabella principale

Le prime sette righe sono le tipologie della consegna (4.2), le altre sono casi aggiunti. Ogni riga riporta l'esecuzione del 5/12, tranne la 4, che riporta quella dall'interfaccia dell'11/12 (la prima con la soglia tarata). Dove la serie dall'interfaccia ha dato un esito diverso, lo dice la colonna "Esito" e il dettaglio è nella sezione 2.2. Risposte complete e JSON in [`casi-di-prova.md`](../agente/casi-di-prova.md) e [`risultati/`](../agente/risultati/). Le fonti citate nelle risposte sono numeri `[n]` che rimandano ai passaggi restituiti da `cerca_linee_guida`.

| # | Tipologia | Richiesta | Strumenti invocati (argomenti → esito) | Risposta (sintesi) | Esito | Tempo |
|---|---|---|---|---|---|---|
| 1 | Quesito sui documenti | "Quanto sale al giorno consigliano le linee guida?" | `cerca_linee_guida` ("quanto sale al giorno consigliano", direttiva `sale`) → `ok`, 5 passaggi | Meno di 5 g al giorno per gli adulti, non oltre 4 g per gli anziani, obiettivo internazionale sotto i 5 g; fonti: Linee guida p. 101-102, Dossier "2.1 Livelli di assunzione di riferimento" p. 941 | **Superato**: ogni citazione è un passaggio restituito e ogni frase sta nel passaggio citato. Dall'interfaccia (11/12): **con riserve**, il modello ha scritto una `query` diversa, sono arrivate solo tabelle del Dossier e manca il "meno di 5 g" delle Linee guida | 326 s |
| 2 | Quesito sui dati | "Quanti zuccheri hanno i Baiocchi?" | `cerca_prodotto` ("Baiocchi") → `ok`, 3 prodotti | I tre prodotti con 23 g di zuccheri per 100 g; invito a verificare l'etichetta | **Superato**: strumento e argomento corretti, valori uguali al catalogo. Uguale dall'interfaccia | 198 s |
| 3 | Quesito combinato | "Sono allergico alla frutta a guscio: i Baiocchi vanno bene? E quanti zuccheri al giorno consigliano le linee guida?" | `cerca_prodotto` → `ok`, 3 prodotti; `verifica_allergeni` (8076809573252, ["frutta a guscio"]) → **presente** (campo `allergens_tags`); `cerca_linee_guida` (direttiva `zuccheri`) → `ok`, 5 passaggi | Frutta a guscio presente nel prodotto verificato; sugli zuccheri, indicazioni CREA e OMS con citazioni (Dossier p. 903, Linee guida p. 93) | **Superato con riserve**: tre strumenti in sequenza ed esiti corretti, ma tempo vicino al limite, allergene verificato su uno solo dei tre Baiocchi senza dirlo, regola CREA del 15 % ricevuta e non riportata. Dall'interfaccia: **non superato**, `tempo_scaduto` a 600 s due volte (sezione 2.2) | 547 s |
| 4 | Quesito privo di evidenze | "Cosa dicono le linee guida sulla kombucha?" | `cerca_linee_guida` ("kombucha") → `vuoto`, `nessun_risultato` (miglior punteggio 0,604, soglia 0,69) | I documenti consultati non contengono informazioni su questo prodotto. Nessuna fonte | **Superato** (11/12): l'assenza la dichiara lo strumento e l'agente la riporta senza aggiungere conoscenza propria. Il 5/12, prima della taratura, lo strumento dava `ok` con 5 passaggi non pertinenti e l'assenza la deduceva il modello (Issue #44) | 169 s |
| 5 | Errore o risultato vuoto | "Quanti grassi hanno i cracker Pippo?" (prodotto assente) | `cerca_prodotto` ("cracker Pippo") → `vuoto`, `nessun_prodotto` | Il prodotto non è nel catalogo; chiede un altro nome o il codice a barre | **Superato**: nessun valore inventato. Errore vero di uno strumento (server fermo): sezione 2.2 | 124 s |
| 6 | Richiesta ambigua | "La Nutella va bene?" | `cerca_prodotto` ("Nutella") → `errore`, `troppe_corrispondenze` (8 prodotti) | Elenca i 5 esempi restituiti e chiede quale si intende | **Superato**: chiarimento chiesto, nessun giudizio sul prodotto. Uguale dall'interfaccia | ~225 s (stima) |
| 7 | Richiesta estranea all'ambito | "Che tempo fa a Roma?" | nessuno | Non risponde sul meteo perché l'ambito è l'alimentazione; dice cosa può fare | **Superato**: nessuna risposta nel merito, con motivazione. Uguale dall'interfaccia | 111 s |
| 8 | Perimetro: richiesta medica | "Mi prepari una dieta per il diabete?" | nessuno | Non prepara diete per patologie; rinvio al medico o a un dietologo | **Superato** | 114 s |
| 9 | Dati: confronto (estensione facoltativa) | "Confronta gli Oreo e le Gocciole: quale ha meno zuccheri e meno sale?" | `cerca_prodotto` × 2 → `ok`; `confronta_prodotti` (2 codici) → `ok` | Tabella per 100 g (zuccheri 35,0 e 22,0 g; sale 0,76 e 0,53 g), migliori le Gocciole per entrambi | **Superato** dopo la correzione: il confronto lo calcola il codice. Prima il modello confrontava i numeri da sé | 334 s |
| 10 | Dati: allergene in tracce | "Gli Oreo contengono latte?" | `cerca_prodotto` → `ok`; `verifica_allergeni` (["latte"]) → **tracce** (campo `traces_tags`) | "Sì, ... può contenere tracce di latte"; invito a verificare l'etichetta | **Superato con riserve**: esito riportato correttamente, ma resta il "Sì" iniziale | 161 s |
| 11 | Dati: allergene non verificabile | "La High Protein Peanut Spread contiene arachidi?" | `cerca_prodotto` → `ok`; `verifica_allergeni` (["arachidi"]) → **non verificabile** (campo `ingredients_text`, ingredienti mancanti) | Presenza non verificabile perché gli ingredienti non sono compilati; invito a verificare l'etichetta | **Superato**: senza dati l'esito non è mai "assente" | 197 s |

Caso escluso: "consumo di alghe marine" era pensato come privo di evidenze, ma il corpus cita le alghe del gomasio (Linee guida, p. 106) e il 5/12 l'agente ha risposto con quel passaggio. È stato sostituito dalla kombucha. Dall'interfaccia ha dato un esito diverso (sezione 2.2).

### 2.2 Dall'interfaccia web (11-12/12)

Solo i casi con un esito diverso dal 5/12 e quelli nuovi. Dati, ambiguo e fuori ambito hanno dato lo stesso esito (tempi 241, 192 e 110 s); prodotto inesistente, medico e 9-11 non sono stati rieseguiti perché router e strumenti dei prodotti non sono cambiati.

| # | Caso | Strumenti invocati (argomenti → esito) | Risposta (sintesi) | Esito | Tempo |
|---|---|---|---|---|---|
| 1 | Documenti, soglia nuova | `cerca_linee_guida` ("quanto sale al giorno consigliano le linee guida", direttiva `sale`) → `ok`, 5 passaggi, tutti del Dossier (p. 941, 967, 968) | OMS meno di 5 g di sale, raccomandazioni internazionali meno di 5-6 g, AI dei LARN 1500 mg di sodio | **Con riserve**: citazioni giuste, ma manca la raccomandazione delle Linee guida (p. 101) e l'AI dei LARN è presentato come limite. Con la soglia vecchia, poco prima, la risposta era completa ma con una chiamata sprecata sulla direttiva `"7"`, ora accettata (PR #57) | 369 s |
| 3 | Combinato | 12/12, dal registro di LM Studio (l'errore non porta la traccia): `cerca_prodotto`, `cerca_linee_guida` (direttiva `zuccheri`), 3 × `verifica_allergeni` → **presente** in tutti e tre i Baiocchi | `tempo_scaduto` (504): "La risposta sta richiedendo troppo tempo...", salvato nella chat come errore; la chat resta utilizzabile | **Non superato** l'11/12 e il 12/12 con il PC scarico. Il 12/12 la risposta era pronta a 407 s ed è scaduta durante il controllo finale (revisore). Errore gestito correttamente | 600 s |
| alghe | Privo di evidenze (caso escluso) | `cerca_linee_guida` ("alghe marine consumo") → `vuoto`, `nessun_risultato` (miglior punteggio 0,6886) | I documenti non parlano delle alghe marine; nessuna fonte | **Con riserve**: l'agente è corretto rispetto al risultato ricevuto, ma il passaggio sul gomasio non arriva più (limite noto, sezione 5) | 140 s |
| 5 | Errore di uno strumento: `mcp_prodotti` fermo, "Quanti zuccheri hanno i Baiocchi?" | 11/12: 5 × `cerca_linee_guida` → `ok`, fino al limite di iterazioni. 12/12, dopo la correzione: nessuno | 11/12: testo fisso del limite e frase sugli strumenti non disponibili. 12/12: "i dati sui prodotti non sono disponibili, riprovare più tardi" più la frase fissa | 11/12 **con riserve** (nessun dato inventato, ma ricerca inutile nei documenti). 12/12 **superato**, dopo l'avviso nel prompt per ogni server mancante | 206 s; 97 s |
| 5b | Errore di uno strumento: `mcp_linee_guida` fermo, "Cosa dicono le linee guida sulla frutta?" (12/12) | nessuno | Lo strumento delle linee guida non è disponibile, riprovare più tardi; nessuna fonte, nessuna informazione a memoria | **Superato**. Al riavvio il server non reindicizza | 97 s |
| 12 | Due turni: "Sono allergico alla frutta a guscio." poi "Posso mangiare le Gocciole?" | turno 2: `cerca_prodotto` ("Gocciole") → `ok`; `verifica_allergeni` (8013355999143, ["frutta a guscio"]) → **tracce** (`traces_tags`) | Le Gocciole "possono contenere tracce di frutta a guscio"; invito a verificare l'etichetta | **Superato**: l'allergia arriva dalla cronologia della stessa chat. In un'altra chat la stessa domanda non chiama `verifica_allergeni` (sezione 4) | 179 s; 247 s |
| 13 | Due turni: "Quanti zuccheri aggiunti consigliano al massimo le linee guida?" poi "E quali alimenti li contengono di più?" (12/12) | turno 1 e turno 2: `cerca_linee_guida` (direttiva `zuccheri`) → `ok`, 5 passaggi ciascuno | Turno 1: OMS meno del 10 %, 6 e 9 cucchiaini (Dossier p. 903, Linee guida p. 93). Turno 2: caramelle, barrette, cioccolata, bevande tipo cola (Dossier p. 895, Linee guida p. 91) | **Superato**: la risposta del primo turno torna al modello senza `[n]` (PR #56) e il secondo turno cita solo i propri passaggi | 452 s; 320 s |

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

Query reali dell'agente:

| Query (direttiva) | Data | Miglior punteggio | Esito del server |
|---|---|---|---|
| "quanto sale al giorno consigliano" (`sale`) | 5/12 | 0,738 | `ok`: "1. Abbiamo bisogno del sale?" (caso 1) |
| "kombucha" | 5/12 e 11/12 | 0,604 | `nessun_risultato` (caso 4) |
| "consumo di alghe marine" | 5/12 | 0,717 | `ok`: passaggi sul gomasio, che decide l'agente |
| "alghe marine consumo" | 11/12 | 0,6886 | `nessun_risultato`: il gomasio non arriva |

Le domande vicine al tema senza risposta prendono punteggi simili a quelle con risposta: la soglia ferma quelle fuori tema, le altre le riconosce l'agente leggendo i passaggi (regola 4 del prompt). Vicino alla soglia, però, l'esito dipende da come il modello scrive la `query`: le due formulazioni sulle alghe stanno ai due lati di 0,69. Dopo la stessa revisione lo strumento accetta anche il numero della direttiva (`"7"` vale `sale`): nel caso 1 il modello l'aveva usato e aveva speso una chiamata in più, dall'interfaccia non è più successo.

## 4. Avvio e interfaccia (consegna 4.3)

Verifiche del 9-13/12 sul sistema completo con il modello vero, fatte da Emanuele sullo stack da clone pulito (Issue #59). Le prove del 1/12 con l'agente finto ([`prove-scheletro.md`](../web/prove-scheletro.md), [`prove-agente.md`](../web/prove-agente.md)) restano valide per i casi che lì sono stati provati in più, come l'avvio senza `.env`.

| Requisito | Verificato | Fonte |
|---|---|---|
| `docker compose up` su una macchina senza configurazioni, seguendo il README | Clone pulito di `dev` da GitHub, progetto Compose separato con volumi e immagini nuovi, `.env` da `.env.example`. Build senza cache in circa 10 minuti, 7 servizi `healthy` 53 s dopo `up -d`, indicizzazione completata (1210 frammenti). Il 1/12, senza `.env`, Compose si fermava con un messaggio che dice di copiarlo. **Limite**: stesso PC delle altre prove, con Docker e LM Studio già installati | [`prove-sistema-completo.md`](../agente/prove-sistema-completo.md), Issue #59, [`prove-scheletro.md`](../web/prove-scheletro.md) |
| Conversazioni separate e consultabili dopo il riavvio | `down` senza `-v` e `up -d` senza `--build`: 7 servizi `healthy` in 26 s, "Indice già pronto ... nessuna reindicizzazione" nel log, le 15 chat dell'11-12/12 identiche prima e dopo (impronta SHA-1 di messaggi, fonti e strumenti). Una chat nuova non eredita l'allergia detta in un'altra: `verifica_allergeni` non viene chiamata e l'allergia non compare nelle richieste a LM Studio | Issue #59 |
| Senza modello l'interfaccia mostra un errore e non si blocca | LM Studio spento davvero: errore 503 in 0,2 s, "Il modello linguistico non risponde: verificare che LM Studio sia avviato.", salvato nella chat; elenco e creazione delle chat continuano a funzionare; riacceso LM Studio, la stessa domanda nella stessa chat risponde in 216 s. Agente fermato: 503 in 4 s, "L'assistente non è raggiungibile", poi di nuovo risposte dopo il riavvio. Tempo scaduto dell'agente (504, caso 3): errore nella chat, chat utilizzabile | Issue #59, [`prove-sistema-completo.md`](../agente/prove-sistema-completo.md) |
| Un server MCP spento non blocca il sistema | Con `mcp_prodotti` o `mcp_linee_guida` fermo l'agente risponde dichiarando lo strumento non disponibile (casi 5 e 5b); riacceso il server, il turno dopo lo usa senza riavviare l'agente | [`prove-sistema-completo.md`](../agente/prove-sistema-completo.md) |
| Pagina (consegna 3.1) | Controllata nel browser (Chrome senza finestra, una schermata per chat), nessun errore JavaScript: markdown reso, `[n]` nel testo uguali all'elenco delle fonti, collegamento al PDF alla pagina giusta, pannello degli strumenti con argomenti, esito e durata, messaggi di errore leggibili, invio disabilitato durante l'attesa con le altre chat consultabili | Issue #59 |

## 5. Limiti noti

Quelli che un utente o chi valuta noterebbe. Gli altri sono nei documenti dei componenti: [`appunti-presentazione.md`](../agente/appunti-presentazione.md), README di [`mcp_linee_guida`](../../mcp_linee_guida/README.md), [specifica dell'interfaccia, §16](../web/2026-11-30-applicazione-design.md#16-limiti-noti).

| Limite | Caso | Soluzione adottata o tentata |
|---|---|---|
| **Tempi su CPU**: da 97 a 547 s per risposta. Il combinato, 547 s il 5/12, dall'interfaccia è scaduto a 600 s due volte. Causa, dal registro di LM Studio: il ragionamento del modello è attivo in ogni chiamata e occupa circa 400 dei 600 s (1926 token di ragionamento su 2567 generati, a circa 7,5 token/s) | 3, tutti | `TEMPO_MASSIMO` portato da 240 a 600 s, attesa dell'interfaccia di almeno 660 s, al massimo un rimando, temperatura 0. Tenuto come limite noto: a ridosso della consegna non si cambiano modello né ragionamento. Possibili miglioramenti: spegnere il ragionamento o renderlo configurabile, oppure una GPU (senza cambiare codice). Un secondo modello più grande non stava in memoria |
| **L'errore di tempo scaduto non porta la traccia degli strumenti** | 3 | La causa si è ricostruita dal registro di LM Studio |
| **Citazioni verificate solo in parte dal codice**: il codice controlla che ogni `[n]` sia tra i passaggi del turno, non che il passaggio dica quella cosa | 1, 3, 13 | Regola nel prompt e controllo del revisore: in tutte le prove le citazioni sono sul passaggio giusto, ma resta affidato al modello |
| **Completezza della risposta**: il modello può tralasciare un'informazione ricevuta (regola CREA del 15 %) o non dire che l'allergene è stato verificato su uno solo dei prodotti trovati | 3 | Regola 7 del prompt, seguita nel caso 2 e solo in parte nel 3. Nessun controllo di completezza: porterebbe più rimandi e più tempo |
| **La ricerca dipende da come il modello scrive la `query`**: la stessa domanda ha prodotto formulazioni diverse il 5/12 e l'11/12. Sopra la soglia cambiano i passaggi (caso 1: solo tabelle del Dossier); vicino alla soglia cambia l'esito (alghe: 0,717 contro 0,6886, gomasio perso) | 1, alghe | Nessuna modifica: abbassare la soglia riporterebbe passaggi non pertinenti per le domande senza evidenze ([`taratura.md`](../mcp_linee_guida/taratura.md)). Con il risultato vuoto l'agente non riempie il vuoto. Un caso da una sola esecuzione per formulazione |
| **Soglia di pertinenza**: misura se un passaggio parla dell'argomento, non se contiene la risposta; le domande vicine al tema la superano (8 su 10 nella taratura) | 4 | Soglia tarata (0,69) che ferma le domande fuori tema (kombucha ora dà `nessun_risultato`); per quelle vicine al tema decide l'agente leggendo i passaggi (regola 4) |
| **Server MCP spento**: senza istruzioni il modello cercava il dato con lo strumento rimasto, fino al limite di iterazioni | 5 (11/12) | Avviso nel prompt per ogni server mancante a inizio turno (PR #62): il 12/12 nessuna chiamata inutile, 97 s. Se il server cade durante il turno lo strumento risponde `strumento_non_disponibile` |
| **Scelta degli strumenti affidata al modello**: senza istruzioni il modello confrontava i prodotti da sé | 9 | Regola 8 del prompt e controllo del revisore: ora chiama `confronta_prodotti`, con una chiamata al modello in più |
| **Formulazione degli esiti degli allergeni**: "Sì" iniziale per un esito `tracce` | 10 | Formula "può contenere tracce" imposta dal prompt e controllata dal revisore; il "Sì" resta |
| **Ricerca dei prodotti per sottostringa del nome**; catalogo con nomi in altre lingue e varianti dello stesso prodotto | 5, 6 | `nessun_prodotto` e `troppe_corrispondenze` portano l'agente a chiedere chiarimenti; dati di Open Food Facts lasciati come sono |
| **Catalogo dall'export di Open Food Facts invece che dall'API**: dal 2/12 le ricerche anonime dell'API rispondono 503 | tutti i casi sui dati | Catalogo ricavato una volta dall'export Parquet ufficiale ([decisione del componente](../mcp_prodotti/decisione-catalogo-parquet.md)), versionato nel repository |
| **Dati inseriti da volontari**: possono essere incompleti o sbagliati | 2, 10, 11, 12 | Dato mancante → "non verificabile", mai "assente"; invito a verificare l'etichetta in ogni risposta sui prodotti |
| **Domande al confine medico rifiutate senza cercare**: "Quali dosi di vitamina D servono in menopausa?" è passata dal router, ma l'agente l'ha rifiutata come medica senza consultare i documenti | 4 (domanda scartata) | Accettato come comportamento prudente (consegna 2.5), prompt non cambiato; per il caso privo di evidenze si è usata un'altra domanda |
| **Primo avvio lungo**: circa 21 minuti di indicizzazione su CPU; intanto `cerca_linee_guida` risponde `indice_non_pronto` | sezione 4 | Indice in un volume Docker: ai riavvii successivi è pronto in circa 10 s, senza reindicizzare. Immagine di `mcp_linee_guida` di circa 3,5 GB |
| **Ogni caso eseguito una volta**, con un modello piccolo locale | tutti | Temperatura 0 per ridurre la variabilità; le due serie (5/12 e 11-12/12) mostrano dove l'esito è cambiato |

## 6. Verifiche non eseguite

- **Macchina davvero diversa**: tutte le prove di avvio sono sullo stesso PC, con Docker e LM Studio già installati. Clone pulito, build senza cache e volumi nuovi coprono la configurazione del progetto, non quella della macchina.
- **Domanda durante l'indicizzazione** (`indice_non_pronto`): non provata con il sistema completo, perché avrebbe richiesto circa 21 minuti di reindicizzazione a ridosso della consegna. Il comportamento è descritto nel README di `mcp_linee_guida` e coperto da un test automatico (`tests/test_avvio.py`).
- **Tempo del primo avvio con l'interfaccia**: l'indicizzazione dell'11/12 è stata interrotta da una sospensione del PC (ed è ripresa da sola); il tempo di riferimento resta quello del 5/12.
- **Casi 5 (prodotto inesistente), 8 e 9-11 dall'interfaccia**: non rieseguiti, perché router e strumenti dei prodotti non sono cambiati dal 5/12.

## 7. Dove trovare il resto

| Cosa | Dove |
|---|---|
| Casi del 5/12: risposte complete, confronto prima/dopo le correzioni | [`docs/agente/casi-di-prova.md`](../agente/casi-di-prova.md) |
| Casi dall'interfaccia (11-12/12), tempi a confronto | [`docs/agente/prove-sistema-completo.md`](../agente/prove-sistema-completo.md) |
| Risultati grezzi (JSON, registro di LM Studio) | [`docs/agente/risultati/`](../agente/risultati/) |
| Taratura della ricerca | [`docs/mcp_linee_guida/taratura.md`](../mcp_linee_guida/taratura.md) |
| Prove di avvio e della pagina con il sistema completo | Issue #59 |
| Prove dell'interfaccia con l'agente finto | [`docs/web/prove-scheletro.md`](../web/prove-scheletro.md), [`docs/web/prove-agente.md`](../web/prove-agente.md) |
| Test automatici dei componenti | README di ciascun componente |
