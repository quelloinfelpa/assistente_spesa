# Appunti per la presentazione: documenti e ricerca

Parte di Michele: `mcp_linee_guida/`, cioè corpus, estrazione, frammenti, embedding, indice in Qdrant e lo strumento `cerca_linee_guida`. Circa 6 minuti più la dimostrazione. I dettagli stanno nella [specifica](specifica.md), i numeri della soglia in [`taratura.md`](taratura.md).

## 1. Il discorso

Alla lavagna disegno subito il percorso e poi lo seguo da sinistra a destra:

```
PDF CREA ──► estrazione ──► frammenti ──► vettori ──► Qdrant ◄── domanda dell'agente
(build)      (PyMuPDF)     (~400 token)  (EmbeddingGemma)        │
                                                                  ▼
                                               soglia ──► passaggi con sezione e pagina
```

**1. A cosa serve.** L'agente non deve rispondere con quello che sa il modello, ma con quello che dicono le linee guida, citando documento e sezione. Il mio componente gli dà i passaggi su cui appoggiarsi, ciascuno con sezione e pagina esatte, e gli dice quando nei documenti non c'è niente. Un passaggio con la pagina sbagliata è peggio di nessun passaggio, perché porta a una citazione falsa.

**2. Il corpus.** Le Linee guida CREA 2018 intere (pagine 11-229) e sette parti del Dossier scientifico scelte per il tema della spesa: cereali integrali e legumi, grassi, zuccheri, sale, porzioni standard, allergie e intolleranze, etichettatura. I PDF non stanno nel repository: li scarica il build e ne controlla l'impronta SHA-256, così sono sicuro che il file sia quello giusto (decisione 0013).

**3. Estrazione.** Il punto più difficile. Nelle Linee guida i titoli si riconoscono solo dalla dimensione e dal grassetto dei caratteri, quindi uso PyMuPDF, che li legge, e scrivo regole su stile e posizione: un titolo di direttiva è grassetto a circa 13,9 punti, intestazioni e numeri di pagina si tolgono per posizione, bibliografie e sommari si saltano. Le tabelle le trova un piccolo modello di layout incluso in PyMuPDF e diventano tabelle Markdown. Ogni pezzo di testo esce con documento, direttiva, sezione e pagina stampata.

**4. Frammenti.** Raggruppo i paragrafi fino a circa 400 token, ma un frammento non supera mai un titolo di sezione. Così ogni frammento appartiene a una sola sezione e la citazione è sempre esatta. Tra un frammento e il successivo ripeto un pezzo del precedente, al massimo il 15 %, per non spezzare un ragionamento a metà. Le tabelle sono frammenti a sé. Risultato: 1210 frammenti.

**5. Embedding e indice.** Ogni frammento diventa un vettore di 768 numeri con EmbeddingGemma 2, un modello che conosce l'italiano e gira su CPU. Al testo aggiungo il titolo della direttiva e il percorso della sezione, così il vettore sa di che argomento parla il frammento anche quando il testo non lo nomina. I vettori vanno in Qdrant, con direttiva e documento come campi filtrabili: il filtro per direttiva chiesto dalla consegna è un filtro esatto su quel campo.

**6. Avvio automatico.** Al primo `docker compose up` il server indicizza da solo, in circa 21 minuti su CPU, e intanto risponde `indice_non_pronto` invece di bloccarsi. L'indice resta in un volume Docker. A ogni avvio calcolo un'impronta della configurazione (PDF, regole di estrazione e di divisione, modello): se l'indice in Qdrant ha la stessa impronta lo riuso e sono pronto in 10 secondi, altrimenti ricostruisco. Un indice con impostazioni vecchie non può restare in uso senza che nessuno se ne accorga.

**7. La soglia.** Qdrant restituisce sempre i frammenti più simili, anche se la domanda non c'entra niente. Serve una soglia sotto la quale dico "nessun risultato". L'ho scelta misurando 67 domande. Le domande fuori tema arrivano al massimo a 0,642, quelle con una risposta nei documenti partono da 0,735. Ho messo la soglia a metà, 0,69, per non adattarla alle mie domande di prova. Le domande vicine al tema ma senza risposta (alghe, vitamina D in menopausa) hanno punteggi uguali a quelle con risposta: il punteggio dice se un testo parla dello stesso argomento, non se contiene la risposta. Quelle le riconosce l'agente, che legge i passaggi (regola 4 del suo prompt).

Frase di chiusura: *"Il risultato si controlla: nella taratura la sezione giusta è tra i primi 5 risultati in tutte le 49 domande con risposta, e prima in 40."*

## 2. Le scelte, in una riga

| Scelta | Alternative scartate | Motivo | Numero da citare |
|---|---|---|---|
| PyMuPDF con regole su stile e posizione | testo semplice (pypdf); modelli di layout (Docling); OCR | serve il grassetto per riconoscere i titoli; i modelli pesano GB e sono lenti su CPU; l'OCR rilegge da immagine un testo che c'è già | estrazione completa in circa 2,5 minuti |
| Modello di layout di PyMuPDF acceso per le tabelle | regole sulle sole righe disegnate | le tabelle senza bordi del Dossier (porzioni, frequenze) altrimenti finiscono in righe sparse | |
| Paragrafi raggruppati dentro la sezione | blocchi a lunghezza fissa; un frammento per paragrafo; divisione "semantica" | il blocco fisso attraversa le sezioni e rende ambigua la citazione; le voci di elenco da sole sono frasi senza contesto | 1210 frammenti |
| Circa 400 token | 250 token, non misurato | con 400 la sezione giusta è già tra i primi 5 in tutte le domande; 5 passaggi da 400 token stanno nel contesto del modello piccolo; ogni indice costa 20 minuti | hit@5 49/49 |
| EmbeddingGemma 2, solo testo, float32 | nessun confronto con altri modelli: limite dichiarato | italiano tra oltre 100 lingue, licenza Apache senza richiesta di accesso, gira su CPU, 8192 token senza troncare. La scheda non dava risultati per l'italiano, quindi l'ho misurato con la taratura. float16 dà vettori sbagliati senza errori | hit@5 49/49 in italiano; 768 dimensioni, ~0,8 s a frammento |
| Revisione del modello fissata | ultima versione | un aggiornamento su Hugging Face cambierebbe i vettori senza avviso | |
| Qdrant | nessun confronto a tavolino; pgvector nel PostgreSQL di Carlo è l'alternativa più vicina | già usato a lezione, quindi meno rischio con la scadenza stretta; immagine Docker ufficiale; filtro esatto per direttiva sui metadati; alias per cambiare indice solo quando quello nuovo è completo. Archivio separato dalle chat: si ricostruisce l'indice senza toccare le conversazioni | |
| Collezione nuova e alias spostato a fine indicizzazione | riscrivere la collezione in uso | un'indicizzazione interrotta non viene mai scambiata per buona; con `--forza` la vecchia risponde finché la nuova non è pronta | riavvio in ~10 s |
| Soglia a metà tra fuori tema e risposte, più margine dal migliore | soglia a occhio; "90 % delle domande con risposta"; reranker | il 90 % dava 0,75 e perdeva la domanda vera del caso sul sale (0,738); il reranker è un altro modello lento su CPU | soglia 0,69, margine 0,05 |
| Direttiva anche come numero | solo identificatore | il modello passava "7" invece di `sale` e sprecava una chiamata (~60 s) | |

## 3. Dimostrazione

Prima della presentazione: sistema avviato da almeno mezz'ora, oppure riavviato su un indice già pronto. Nel log di `mcp_linee_guida` deve esserci "Ricerca pronta".

| Domanda nell'interfaccia | Cosa deve succedere | Cosa faccio vedere |
|---|---|---|
| "Quanto sale al giorno consigliano le linee guida?" | `cerca_linee_guida` con direttiva `sale`; risposta "meno di 5 g" con citazioni | fonti sotto la risposta con sezione e pagina; il collegamento apre il PDF alla pagina giusta; nel pannello strumenti gli argomenti passati |
| "Cosa dicono le linee guida sulla kombucha?" | `nessun_risultato` dal mio server; l'agente dice che i documenti non ne parlano | nel pannello strumenti l'esito `nessun_risultato` con il miglior punteggio (0,604) |

Una risposta richiede da 2 a 6 minuti su CPU. Mentre aspetto spiego il disegno alla lavagna.

**Piano B**, se il modello è lento o non risponde: interrogo il server direttamente, senza agente. Risponde in un secondo.

```bash
curl -s -X POST http://localhost:8002/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  --data-binary @domanda.json
```

Con `domanda.json` che contiene `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cerca_linee_guida","arguments":{"query":"quanto sale al giorno consigliano","direttiva":"sale"}}}`. Prepararlo in anticipo, perché da Git Bash le lettere accentate scritte nel comando arrivano corrotte. Un secondo file con `"query":"kombucha"` mostra `nessun_risultato`.

## 4. Limiti noti

| Limite | Dove si vede | Cosa ho fatto |
|---|---|---|
| La soglia non distingue le domande vicine al tema senza risposta: 8 su 10 la superano | caso 4 del rapporto; "consumo di alghe marine" | soglia per il fuori tema, il resto lo decide l'agente leggendo i passaggi |
| Primo avvio lungo, circa 21 minuti, e immagine da 3,5 GB | prova di avvio | indice in un volume: dal secondo avvio pronto in 10 secondi |
| Dimensione dei frammenti non confrontata con 250 token | specifica §3.3 | scelta motivata dalla misura su 400; il confronto resta un miglioramento possibile |
| Domande di taratura scritte da me | `taratura.md` | soglia a metà tra i gruppi; aggiunte le query vere dell'agente |
| Regole di estrazione scritte per questi due PDF | specifica §3.1 | verificate pagina per pagina con test sui PDF veri; un altro documento richiederebbe regole nuove |
| Alcune tabelle senza bordi escono con celle accorpate; qualche simbolo chimico sbagliato | passaggi di tipo `tabella` | accettato: il testo intorno resta giusto |
| Nei consigli per anziani e sportivi il percorso della sezione è impreciso ("Come comportarsi") | direttiva 10 | la `sezione` citata è giusta; resta sbagliato solo il percorso completo |

## 5. Domande probabili

**Perché non dai al modello direttamente il PDF?** Il PDF fa circa 400.000 token, il contesto del modello locale ne tiene una piccola parte, e le citazioni non sarebbero controllabili. Con la ricerca il modello riceve 5 passaggi e può citare solo quelli.

**Come fai a sapere che la pagina citata è giusta?** Ogni frammento porta la pagina stampata da cui viene. I test su pagine vere dei PDF controllano titoli, sezioni e pagine (test marcati `pdf`). La pagina del file PDF e quella stampata sono diverse: nelle Linee guida la stampata è quella del file meno 1, e il collegamento usa quella del file.

**Cosa succede se cambio un'impostazione?** Se cambio PDF, regole o modello cambia l'impronta, e al riavvio l'indice si ricostruisce da solo. Soglia e margine invece si cambiano dalle variabili d'ambiente senza ricostruire niente.

**Perché EmbeddingGemma 2? Avete già Gemma in LM Studio.** Sono due modelli diversi della stessa famiglia. `google/gemma-4-e4b`, in LM Studio, scrive le risposte ed è la scelta di Emanuele. EmbeddingGemma 2 non scrive niente: trasforma frammenti e domande in vettori da 768 numeri, ha circa 270 milioni di parametri per il testo e gira dentro il mio container, scaricato dal build. L'ho scelto perché supporta l'italiano, ha una licenza aperta, gira su CPU e legge frammenti lunghi senza tagliarli. Quanto andasse bene in italiano non lo sapevo, quindi l'ho misurato: su 49 domande trova la sezione giusta tra i primi 5 risultati in tutti i casi, e al primo posto in 40.

**L'avete confrontato con altri modelli?** No, ed è un limite. Il confronto si può fare con lo script di taratura: si cambia modello, si reindicizza (circa 20 minuti) e si confrontano hit@1 e hit@5 sulle stesse domande.

**Perché Qdrant e non pgvector, visto che PostgreSQL c'era già?** Non ho fatto un confronto a tavolino. Qdrant lo conoscevo dalle lezioni, e con la scadenza stretta uno strumento noto riduce il rischio. Tenere l'indice separato dal database delle conversazioni, che è di Carlo, permette di ricostruirlo senza toccare le chat, e ognuno lavora sul proprio servizio. Poi ho sfruttato due cose di Qdrant: il filtro esatto sui metadati per la direttiva e gli alias, con cui l'indice nuovo prende il posto del vecchio solo quando è completo.

**Perché coseno?** Confronta la direzione dei vettori e non la loro lunghezza. I vettori sono normalizzati, quindi coseno e prodotto scalare coincidono. In pratica i punteggi stanno tra 0,6 e 0,9.

**Perché il punteggio di una domanda fuori tema è 0,6 e non vicino a 0?** Con questo modello tutti i testi in italiano su argomenti generici hanno una certa somiglianza. Conta la distanza tra i gruppi, non il valore assoluto: per questo la soglia l'ho misurata, non indovinata.

**Che differenza c'è tra soglia e margine?** La soglia scarta i passaggi troppo lontani dalla domanda. Il margine scarta quelli molto peggiori del primo (più di 0,05 sotto), così all'agente non arriva un passaggio buono insieme a quattro mediocri.

**Chi garantisce che l'agente citi solo i miei passaggi?** Il codice dell'agente di Emanuele: ogni `[n]` nella risposta deve corrispondere a un passaggio restituito nel turno, altrimenti la citazione viene tolta. Il codice però non controlla che il passaggio dica davvero quella cosa: è un limite noto dell'agente.

**Come arriva la domanda al tuo server?** L'interfaccia di Carlo manda il messaggio all'agente. Il modello decide di chiamare `cerca_linee_guida` e scrive la query, di solito poche parole chiave ("quanto sale al giorno consigliano"). L'agente la passa al mio server con il protocollo MCP, via HTTP sulla porta 8002. Il formato della risposta è fissato nel contratto `docs/contratti/ricerca.md`.

**E se Qdrant non risponde?** Per due minuti rispondo `indice_non_pronto`, poi `errore_interno`; intanto riprovo ogni 5 secondi e quando Qdrant torna riparto da solo. L'agente dichiara l'errore senza inventare.

**Perché il catalogo dei prodotti non viene dall'API di Open Food Facts come chiede la consegna?** (parte di Emanuele) Dal 1/12 le ricerche anonime rispondono 503. Il catalogo è stato ricavato una volta dall'export ufficiale ed è versionato nel repository.

**Come sono salvate le conversazioni?** (parte di Carlo) In PostgreSQL, in un volume Docker. Il back-end manda all'agente la cronologia della sola chat aperta, e un turno finito in errore non entra nella cronologia.
