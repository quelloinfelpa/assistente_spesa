# Casi di prova dell'agente

Casi di prova di `agente/` nel formato di `consegna.md` §4.2 (richiesta, strumenti invocati, risposta, esito), uno o più per tipologia, più il caso medico (perimetro, consegna 2.5). La tabella finale del rapporto la raccoglie Michele: questo file è la parte dell'agente, da cui copiare le righe.

## Condizioni della prima esecuzione (2 dicembre 2026)

- Agente avviato in locale (non in Compose) dal codice del grafo (PR #36), **prima delle correzioni** di questo file: `TEMPO_MASSIMO=600` impostato a mano per misurare i tempi senza interruzioni; le citazioni accettavano ancora numeri di qualunque lunghezza.
- Modello: LM Studio sull'host, `google/gemma-4-e4b` su CPU, contesto 8192, temperatura 0.
- **Server MCP ancora scheletri a dati fissi**: `mcp_prodotti` con un solo prodotto inventato ("Biscotti frollini", "Marca A") e `verifica_allergeni` sempre `non verificabile` ("server in versione provvisoria"); `mcp_linee_guida` con passaggi finti marcati "[PASSAGGIO DI PROVA]".
- Ogni richiesta con cronologia vuota, una alla volta. Tempo misurato dal client; chiamate al modello contate dalle righe `chat/completions` del log dell'agente.
- Risultati completi (risposte, traccia degli strumenti): `.superpowers/sdd/piano-grafo/risultati_t9.json` nella copia di lavoro di Emanuele (non versionato).

Per questo i casi che usano strumenti **vanno rieseguiti sul sistema integrato** (catalogo vero, indice Qdrant, Compose) prima di entrare nel rapporto: oggi dimostrano il comportamento dell'agente, non la correttezza dei dati.

## Tabella dei casi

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

## Risposte registrate il 2/12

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

## Osservazioni

- **Codice a barre scambiato per citazione (caso 3).** Il codice delle citazioni prendeva qualunque numero tra parentesi quadre: `[8076809513388]` è finito in `citazioni_scartate` ed è sparito dal testo. Ora sono citazioni solo i numeri di 1-3 cifre (in un turno i passaggi sono al massimo qualche decina); un codice a barre tra parentesi resta nel testo. Coperto da test in `agente/tests/test_fonti.py`.
- **`[nessun_risultato]` nel testo (caso 3).** Il modello ha copiato tra parentesi il codice di errore dello strumento. Non è un numero, quindi il codice delle citazioni non lo tocca; resta un difetto di stile della risposta, da ricontrollare nella nuova esecuzione.
- **Tempi.** Da 115 s (fuori ambito, 2 chiamate) a 339 s (combinato, 5 chiamate). `TEMPO_MASSIMO` predefinito portato da 240 a 480 s; il timeout dell'interfaccia deve essere di almeno 540 s.
- **Vitamina D in menopausa (caso 4).** A giudicare dalle 3 chiamate (router, agente, revisore), il router l'ha lasciata in ambito (vitamine e fasi della vita sono in ambito per la direttiva sugli integratori), ma l'agente la rifiuta come medica senza cercare. Si è scelto di non cambiare il prompt: il rifiuto è prudente e coerente con il perimetro; per la tipologia "privo di evidenze" serve invece una domanda vicina al tema e non coperta dai documenti (casi 4a e 4b).

## Da fare sul sistema integrato

1. Rieseguire 1, 2, 3 con catalogo vero e indice Qdrant, con i valori predefiniti (`TEMPO_MASSIMO=480`), e controllare nel caso 3 che un eventuale codice a barre tra parentesi resti nel testo.
2. Eseguire 4a, 4b, 5a, 5b e registrare richiesta, strumenti, risposta, esito e tempo.
3. Facoltativo: ripetere 6, 7, 8 per avere tutti i tempi nelle stesse condizioni.
