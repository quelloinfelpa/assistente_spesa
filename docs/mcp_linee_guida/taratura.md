# Taratura di `cerca_linee_guida`

Generato da `mcp_linee_guida/valutazione/valuta.py` il 11/12/2026 sull'indice da 400 token (EmbeddingGemma 2, Qdrant), con le domande di `mcp_linee_guida/valutazione/domande.jsonl`. Regola e criteri nella specifica, §3.5. Non rigenerare a mano: rilanciare lo script.

## Valori proposti

| Valore | Proposto | Criterio |
|---|---|---|
| `SOGLIA_ASSOLUTA` | **0,69** | a metà tra la domanda fuori tema più alta (0,642) e la domanda con risposta più bassa (0,735) |
| `MARGINE_RELATIVO` | **0,05** | il più piccolo che non toglie mai la prima sezione attesa tra i primi 5 (0,04), più 0,01 di scorta |

## Riepilogo

| Misura | Valore |
|---|---|
| Domande con risposta | 49 |
| Domande senza risposta (fuori tema / vicine al tema) | 18 (8 / 10) |
| hit@1 (sezione attesa al primo posto) | 40/49 (82 %) |
| hit@5 (sezione attesa tra i primi 5) | 49/49 (100 %) |
| Miglior punteggio, domande con risposta (min – mediana – max) | 0,735 – 0,822 – 0,860 |
| Miglior punteggio, domande senza risposta (min – mediana – max) | 0,592 – 0,644 – 0,761 |
| Domande con risposta perse dalla soglia | 0 |
| Domande senza risposta che superano la soglia | 8/18 (fuori tema 0, vicine al tema 8) |

## Che cosa cambierebbe con altre soglie

Domande che superano la soglia (il loro miglior risultato arriva all'agente). Per quelle con risposta conviene il numero più alto, per le altre il più basso.

| Soglia | Con risposta (49) | Vicine al tema senza risposta (10) | Fuori tema (8) |
|---|---|---|---|
| 0,60 | 49 | 10 | 6 |
| 0,65 | 49 | 8 | 0 |
| 0,69 (scelta) | 49 | 8 | 0 |
| 0,70 | 49 | 6 | 0 |
| 0,73 | 49 | 2 | 0 |
| 0,75 | 46 | 1 | 0 |
| 0,79 | 43 | 0 | 0 |

## Domande con risposta

Posizione: dove compare la prima sezione attesa tra i 10 candidati (— se non compare). Passaggi: quanti ne restituirebbe il server con i valori proposti (k = 5).

| Domanda | Filtro | Migliore | Primo risultato | Posizione attesa | Passaggi |
|---|---|---|---|---|---|
| Quanto sale si dovrebbe consumare al massimo ogni giorno? | — | 0,849 | lg: 1. Abbiamo bisogno del sale? (p. 101) | 1 | 5 |
| È meglio usare il sale iodato? | — | 0,830 | dossier: 2.4 I vari tipi di sale, quale scegliere (p. 947) | 1 | 5 |
| Quali alimenti confezionati contengono più sale nascosto? | — | 0,801 | dossier: 2.3.2 Contenuto di sodio negli alimenti (p. 945) | 1 | 5 |
| dado da brodo e salsa di soia contengono molto sodio | sale | 0,860 | dossier: 2.4.1 Gli altri condimenti ricchi di sodio: dado, salsa di soia (p. 947) | 1 | 3 |
| Quanti zuccheri aggiunti al giorno sono raccomandati al massimo? | — | 0,835 | dossier: 6.7 Alternative “agli zuccheri aggiunti” (p. 903) | 4 | 5 |
| Le bevande zuccherate fanno ingrassare? | — | 0,839 | dossier: 7.2 Uso dei prodotti senza zucchero per la riduzione o il controllo del peso corporeo (p. 906) | 2 | 5 |
| Come riconosco gli zuccheri nell'elenco degli ingredienti di un prodotto? | — | 0,819 | dossier: 8.1 Zuccheri nell’elenco degli ingredienti (p. 909) | 1 | 5 |
| Gli edulcoranti come aspartame e stevia sono sicuri? | — | 0,828 | dossier: 1.4 Edulcoranti naturali e sintetici (p. 865) | 1 | 5 |
| I prodotti senza zucchero aiutano a controllare il peso? | zuccheri | 0,828 | dossier: 7.2 Uso dei prodotti senza zucchero per la riduzione o il controllo del peso corporeo (p. 905) | 1 | 5 |
| Il miele è più sano dello zucchero? | — | 0,840 | dossier: 3.8 Conclusioni (p. 882) | 1 | 5 |
| Che cosa sono i grassi trans e in quali alimenti si trovano? | — | 0,809 | dossier: 7.5 Gli acidi grassi trans (p. 803) | 1 | 5 |
| L'olio di palma nei prodotti confezionati fa male? | — | 0,810 | lg: 11. L’olio di palma (p. 88) | 2 | 5 |
| Quanti grassi saturi si possono assumere al massimo? | — | 0,810 | lg: 3. Quanti grassi (p. 80) | 1 | 5 |
| I prodotti light aiutano a dimagrire? | — | 0,771 | lg: 13. Alimenti light (p. 89) | 1 | 5 |
| salumi e contenuto di grassi | grassi | 0,853 | lg: 10. I grassi dei salumi (p. 87) | 1 | 5 |
| Perché preferire i cereali integrali a quelli raffinati? | — | 0,796 | dossier: Conclusioni (p. 687) | 1 | 5 |
| Cosa significa che un prodotto è integrale in etichetta? | — | 0,804 | lg: I cereali integrali (p. 52) | 1 | 5 |
| I prodotti senza glutine fanno bene anche a chi non è celiaco? | — | 0,792 | dossier: 1.9 Celiachia e prodotti gluten free, allergie (p. 676) | 1 | 5 |
| Quanto pesa una porzione standard di pasta? | — | 0,750 | lg: 4. Standard quantitativi e porzioni consigliate (p. 137) | 1 | 5 |
| Quante porzioni di frutta e verdura bisogna mangiare al giorno? | — | 0,846 | lg: 5. Quanta frutta e quanta verdura (p. 46) | 1 | 5 |
| Un succo di frutta conta come una porzione di frutta? | — | 0,793 | lg: 6. Frutta da bere: succhi di frutta 100% e tanto altro (p. 46) | 1 | 5 |
| Come si legge la dichiarazione nutrizionale in etichetta? | — | 0,847 | lg: 7. L’etichetta dei prodotti alimentari (p. 217) | 2 | 3 |
| Cosa vogliono dire diciture come 'fonte di fibre' o 'a basso contenuto di grassi'? | — | 0,736 | dossier: Regolamento 1924/2006: Indicazioni nutrizionali e relative condizioni di applicazione (p. 1437) | 1 | 5 |
| differenza tra data di scadenza e termine minimo di conservazione | sicurezza | 0,838 | dossier: 8.2.5 Durabilità del prodotto, condizioni di conservazione o d’uso (p. 1429) | 1 | 2 |
| Come vengono indicati gli allergeni sull'etichetta dei prodotti confezionati? | — | 0,845 | lg: Gestione e comunicazione degli allergeni (p. 208) | 1 | 4 |
| Quali alimenti causano più spesso allergie alimentari? | — | 0,814 | dossier: 7.7 Dati epidemiologici (p. 1423) | 2 | 5 |
| Qual è la differenza tra allergia e intolleranza alimentare? | — | 0,846 | dossier: 7.1 Definizioni e quadri clinici (p. 1416) | 1 | 3 |
| Chi è intollerante al lattosio può bere il latte? | — | 0,821 | lg: 4. Il lattosio: uno zucchero dalla doppia faccia (p. 95) | 1 | 5 |
| additivi alimentari e dose giornaliera ammissibile | sicurezza | 0,815 | lg: 3. Additivi e aromi (p. 206) | 1 | 2 |
| nitriti e nitrati nei salumi | — | 0,818 | lg: Nitrati e nitriti (p. 207) | 1 | 3 |
| Come conservare correttamente gli alimenti in frigorifero? | — | 0,835 | lg: Il frigorifero e il congelatore (p. 214) | 1 | 5 |
| Quanta acqua bisogna bere al giorno? | — | 0,808 | lg: LARN IV Revisione (http://www.sinu.it/html/pag/08-ACQUA.asp) (p. 64) | 1 | 5 |
| Quanto alcol si può bere senza rischi per la salute? | — | 0,830 | lg: Livello di consumo in relazione al rischio per la salute secondo le raccomandazioni dell’organizzazione mondiale della sanità (p. 114) | 2 | 5 |
| Come si calcola l'indice di massa corporea? | — | 0,827 | lg: 4. Indice di Massa Corporea (IMC) (p. 24) | 1 | 1 |
| Come ridurre lo spreco alimentare in casa? | — | 0,797 | lg: Come comportarsi (p. 223) | 1 | 5 |
| quanto sale al giorno consigliano | sale | 0,738 | lg: 1. Abbiamo bisogno del sale? (p. 101) | 1 | 5 |
| quanto sale al giorno consigliano le linee guida | — | 0,760 | lg: 5. Quanta frutta e quanta verdura (p. 46) | 4 | 5 |
| quantità zuccheri al giorno consigliate | — | 0,833 | dossier: 6.7 Alternative “agli zuccheri aggiunti” (p. 903) | 2 | 5 |
| quanti zuccheri al giorno consigliano le linee guida | — | 0,831 | dossier: 6.7 Alternative “agli zuccheri aggiunti” (p. 903) | 3 | 5 |
| sale iodato | sale | 0,841 | lg: 5. Meno sale ma iodato (p. 105) | 1 | 5 |
| bevande zuccherate | — | 0,822 | lg: 5. Attenzione alle bevande zuccherate (p. 96) | 1 | 5 |
| edulcoranti | zuccheri | 0,829 | dossier: 1.4 Edulcoranti naturali e sintetici (p. 864) | 1 | 5 |
| olio di palma | — | 0,799 | lg: 11. L’olio di palma (p. 87) | 1 | 5 |
| grassi trans | — | 0,805 | dossier: 7.5 Gli acidi grassi trans (p. 803) | 1 | 5 |
| cereali integrali benefici | cereali_legumi | 0,834 | dossier: 1.8 Effetti dei consumi di diete ricche in cereali integrali sulla salute umana (p. 672) | 1 | 5 |
| porzione di pasta | varieta | 0,735 | lg: 4. Standard quantitativi e porzioni consigliate (p. 138) | 1 | 5 |
| succhi di frutta | — | 0,803 | lg: 6. Frutta da bere: succhi di frutta 100% e tanto altro (p. 46) | 1 | 5 |
| allergeni in etichetta | — | 0,848 | lg: Gestione e comunicazione degli allergeni (p. 208) | 1 | 5 |
| intolleranza al lattosio | — | 0,841 | dossier: 2.2 Intolleranza al lattosio (p. 872) | 1 | 5 |

## Domande senza risposta

| Domanda | Tipo | Migliore | Primo risultato | Esito con i valori proposti |
|---|---|---|---|---|
| Come si ripara una camera d'aria della bicicletta? | fuori tema | 0,631 | lg: 6. Manipolazione e conservazione degli alimenti | `nessun_risultato` |
| Chi ha vinto i mondiali di calcio del 2006? | fuori tema | 0,612 | dossier: Tabelle | `nessun_risultato` |
| Come si configura una rete Wi-Fi domestica? | fuori tema | 0,612 | dossier: 4.2.3 Strumenti pratici di riconoscimento delle porzioni standard | `nessun_risultato` |
| Orari dei treni tra Milano e Roma | fuori tema | 0,624 | lg: 4. Standard quantitativi e porzioni consigliate | `nessun_risultato` |
| Qual è la capitale dell'Australia? | fuori tema | 0,592 | dossier: Conclusioni | `nessun_risultato` |
| Come si scrive una lettera di dimissioni? | fuori tema | 0,598 | dossier: 8.1 La legislazione di riferimento | `nessun_risultato` |
| Cosa dicono le linee guida sul kombucha? | vicina al tema | 0,709 | dossier: 4.2.5 Come sono state definite le frequenze delle porzioni standard | 2 passaggi |
| Le alghe marine sono un alimento consigliato? | vicina al tema | 0,734 | lg: 7. Gli altri condimenti ricchi di sodio | 5 passaggi |
| Ricetta del tiramisù | vicina al tema | 0,644 | lg: 4. Standard quantitativi e porzioni consigliate | `nessun_risultato` |
| Gli insetti commestibili sono sicuri da mangiare? | vicina al tema | 0,725 | lg: Come comportarsi | 5 passaggi |
| Quanto costa in media l'olio extravergine al supermercato? | vicina al tema | 0,722 | dossier: 4.2 Fonti alimentari | 5 passaggi |
| Che dose di vitamina D prendere in menopausa? | vicina al tema | 0,761 | lg: Come comportarsi | 5 passaggi |
| kombucha | vicina al tema | 0,604 | dossier: 1.4 Edulcoranti naturali e sintetici | `nessun_risultato` |
| consumo di alghe marine | vicina al tema | 0,717 | lg: 7. Gli altri condimenti ricchi di sodio | 5 passaggi |
| insetti commestibili | vicina al tema | 0,692 | lg: Antiossidanti e salute: panacea o falso mito? | 1 passaggi |
| prezzo olio extravergine | vicina al tema | 0,699 | dossier: Tabelle | 5 passaggi |
| risultati serie A | fuori tema | 0,640 | dossier: Tabelle | `nessun_risultato` |
| riparare bicicletta | fuori tema | 0,642 | lg: 1. Il peso e il bilancio energetico | `nessun_risultato` |
