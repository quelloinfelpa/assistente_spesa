# Grafo dell'agente: specifica e decisione

- **Stato:** accettata
- **Data:** 2026-12-01
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** agente (decisione interna: i contratti non cambiano)
- **Riferimenti:** `consegna.md` 1.1.2, 1.1.4, 1.1.5, 1.1.6 e 2.5; decisione 0010 (LangGraph, `langchain-openai`); decisione 0014, accettata il 2026-12-01 con la PR #33 (client MCP con l'SDK `mcp` 2.x al posto di `langchain-mcp-adapters`); decisione 0011 e `docs/contratti/messaggi.md` (formato della risposta, errori, tempi); decisione 0012 e `docs/contratti/ricerca.md` (passaggi e loro `id`); decisione 0009 e `docs/contratti/prodotti.md` (risultati degli strumenti dei prodotti)

## Contesto

Lo scheletro di `agente/` risponde a `POST /messaggio` con risposte fisse. Va sostituito con il ciclo vero entro il 4/12 (`docs/pianificazione.md`).

Cosa chiedono consegna e contratti:

- un ciclo che alterna chiamate al modello ed esecuzione degli strumenti, con condizione di arresto e numero massimo di iterazioni esplicito (1.1.2); al limite l'agente lo dichiara senza inventare una conclusione e imposta `limite_raggiunto` (`messaggi.md`);
- la ricerca nei documenti come **strumento a disposizione dell'agente** (1.1.4): `cerca_linee_guida` è uno strumento come gli altri, non un passo fisso;
- fonti presenti tra i risultati restituiti dalla ricerca (1.1.5), verificate dal codice: numerazione dei passaggi, filtro delle citazioni `[n]`, `citazioni_scartate` (`messaggi.md`);
- dichiarazione esplicita di assenza di evidenze, errori e risultati vuoti (1.1.6); traccia degli strumenti con argomenti, esito e durata;
- se un server MCP non risponde, l'agente prosegue con l'altro e lo dichiara;
- nessuno stato tra le richieste: la cronologia arriva dall'interfaccia; se è troppo lunga la accorcia l'agente **tenendo gli ultimi messaggi** (0011);
- prove del ciclo con un modello finto e strumenti finti, senza LM Studio.

La forma del grafo segue lo schema della lezione (slide 3 di `LLM_Lez_6.pdf`): Riassunto → Router (fuori ambito → Rifiuto) → Agente ⇄ Strumenti → Revisore (non coerente → Agente). Lo stesso modello svolge tutti i nodi con prompt di sistema diversi.

Vincolo principale: il modello (`google/gemma-4-e4b` in LM Studio) gira su CPU e una chiamata costa da 10 a 65 secondi.

## Alternative considerate

**Quali nodi usano il modello**
- *Il modello solo dove serve giudizio* (Riassunto come semplice taglio, Revisore come controlli in codice): 3 chiamate in un caso tipico, ma il Revisore non giudica la coerenza nel senso libero della lezione.
- *Solo Agente ⇄ Strumenti con un controllo finale in codice*: il più veloce (2 chiamate), ma si perde la forma della lezione e fuori ambito e rifiuto restano affidati al solo prompt.
- *Tutti i nodi dello schema con il modello*: fedele allo schema; da 2 a 7 chiamate per turno, quindi tempi lunghi (vedi "Tempi"). **Scelto.**

**Riassunto**
- *Sempre, a ogni turno*: una chiamata in più anche con cronologia corta e perdita del testo esatto degli ultimi scambi, contro la regola della 0011.
- *Soglia sulla lunghezza in caratteri*: misura meglio il contesto, ma è più difficile da spiegare e da provare; con messaggi brevi la differenza è minima.
- *Solo oltre una soglia di messaggi, riassumendo i più vecchi e tenendo intatti gli ultimi*: nessuna chiamata nelle conversazioni brevi, compatibile con la 0011. **Scelto.**

**Router**
- *Tre categorie (in ambito, fuori ambito, medico)*: il rinvio al medico garantito dalla categoria, ma una scelta in più per un modello piccolo su un confine sfumato.
- *Il Router sceglie anche il percorso (documenti, prodotti, combinato)*: duplica la scelta degli strumenti che spetta all'agente (1.1.4); un errore toglierebbe lo strumento giusto.
- *Due categorie (`in_ambito`, `fuori_ambito`) più un motivo*: una sola decisione per il modello, come nello schema. **Scelto.**

**Revisore**
- *Al massimo un rimando, poi risposta prudente fissa*: non passa mai una risposta bocciata due volte, ma un falso allarme del Revisore cancella una risposta buona.
- *Due o più rimandi*: ogni giro costa da 20 a 130 secondi in più (stima iniziale con i server a dati fissi; con i passaggi veri circa 350 s, prove del 5/12).
- *Al massimo un rimando (configurabile), poi passa l'ultima risposta*: costo massimo prevedibile; la seconda versione è già stata corretta una volta. **Scelto.**

**Limite di iterazioni**
- *Solo il `recursion_limit` di LangGraph*: conta ogni passo del grafo (numero difficile da spiegare) e con l'eccezione si perde lo stato, quindi la traccia degli strumenti.
- *Al limite, una risposta finale del modello senza strumenti*: una chiamata in più quando il tempo è già agli sgoccioli, con il rischio che il modello riempia i vuoti.
- *Contatore delle chiamate al nodo Agente, nodo Limite scritto in codice*: numero spiegabile in una frase, traccia conservata. **Scelto.**

**Server MCP non disponibile**
- *Elenco degli strumenti caricato una volta e tenuto in memoria*: il modello vede sempre tutti gli strumenti, ma serve comunque un nuovo tentativo se l'agente parte prima dei server, e il modello spreca iterazioni su strumenti che si sa essere giù.
- *Dichiarazione affidata al solo modello*: un modello piccolo può dimenticarla.
- *Elenco chiesto a ogni turno; dichiarazione aggiunta dal codice*: sempre aggiornato, dichiarazione garantita. **Scelto.**

## Decisione

### 1. Grafo

```
START → riassunto → router ──fuori_ambito──→ rifiuto → END
                       │
                   in_ambito
                       ↓
          ┌──────→  agente  ⇄  strumenti
          │            │  └── iterazioni = MAX_ITERAZIONI ──→ limite → END
          │   nessuna chiamata a strumenti
          │            ↓
          └─ non_coerente (rimandi < MAX_RIMANDI) ── revisore ── coerente / rimandi esauriti → END
```

| Nodo | Modello | Comportamento |
|---|---|---|
| `riassunto` | solo oltre la soglia | Se la cronologia ha più di `SOGLIA_RIASSUNTO` messaggi, i più vecchi diventano un riassunto e gli ultimi `MESSAGGI_RECENTI` restano intatti. Il riassunto entra nei messaggi come messaggio di sistema ("Riassunto della conversazione precedente: ..."). Il prompt chiede di conservare allergeni e intolleranze dichiarati, preferenze e prodotti citati (con codice a barre se presente). Sotto la soglia il nodo lascia passare la cronologia senza chiamare il modello. |
| `router` | sì | Uscita strutturata `{"ambito": "in_ambito" \| "fuori_ambito", "motivo": "<breve>"}`. Le richieste mediche (diete per patologie, diagnosi, terapie) sono `fuori_ambito`; quelle ambigue sono `in_ambito` (chiede chiarimenti l'agente). Uscita non valida → `in_ambito`, con avviso nel log. |
| `rifiuto` | sì | Rifiuto motivato a partire da `motivo`, con il perimetro dell'assistente; per le richieste mediche rinvia al medico. Nessuno strumento. |
| `agente` | sì | Il modello con gli strumenti collegati (tool calling). Ogni chiamata incrementa `iterazioni`. Se `server_non_disponibili` non è vuoto, il prompt riceve in fondo l'avviso sui server mancanti (punto 4). Se lo stato contiene `motivo_revisione`, il prompt lo riporta e chiede di correggere la risposta precedente. |
| `strumenti` | no | `ToolNode` di LangGraph: esegue tutte le chiamate chieste dal modello in quel passo. |
| `revisore` | sì | Uscita strutturata `{"esito": "coerente" \| "non_coerente", "motivo": "<breve>"}` a partire dall'ultima risposta dell'agente e dai risultati degli strumenti del turno. Controlla: valori nutrizionali o allergeni assenti dai risultati; errori o risultati vuoti non dichiarati; informazioni dai documenti senza citazione `[n]`; indicazioni mediche; richiesta ambigua a cui si è risposto senza chiedere chiarimenti. Uscita non valida → `coerente`, con avviso nel log. |
| `limite` | no | Testo fisso: la richiesta non è stata completata entro il numero massimo di passaggi, con l'elenco degli strumenti usati (nome ed esito) e l'invito a riformulare o dividere la domanda. Imposta `limite_raggiunto`. |

**Archi condizionali**
- dopo `router`: `fuori_ambito` → `rifiuto`; altrimenti → `agente`;
- dopo `agente`: se l'ultima risposta chiede strumenti e `iterazioni < MAX_ITERAZIONI` → `strumenti`; se chiede strumenti e `iterazioni = MAX_ITERAZIONI` → `limite`; se non chiede strumenti → `revisore`;
- dopo `strumenti` → `agente`;
- dopo `revisore`: `non_coerente` con `rimandi < MAX_RIMANDI` e `iterazioni < MAX_ITERAZIONI` → `agente` (incrementa `rimandi`, imposta `motivo_revisione`); altrimenti → END.

**Condizione di arresto:** il ciclo agente ⇄ strumenti termina quando il modello risponde senza chiedere strumenti oppure al raggiungimento di `MAX_ITERAZIONI`. Le chiamate all'agente dopo un rimando contano nello stesso limite. Il `recursion_limit` di LangGraph è impostato più alto del massimo teorico (rete di sicurezza): se scatta è un difetto del grafo e diventa `errore_interno`.

### 2. Stato e registro del turno

**Stato del grafo** (`TypedDict`, vive solo durante il turno):

| Campo | Contenuto |
|---|---|
| `cronologia`, `domanda` | ingresso: la cronologia ricevuta (come messaggi LangChain) e il messaggio nuovo |
| `messaggi` | costruiti dal riassunto: eventuale riassunto, ultimi messaggi della cronologia e domanda; poi risposte del modello e risultati degli strumenti (riduttore `add_messages`) |
| `risposta` | testo finale scritto dai nodi `rifiuto` e `limite`; negli altri casi vale l'ultima risposta dell'agente |
| `ambito`, `motivo_ambito` | uscita del router |
| `iterazioni` | chiamate al nodo agente |
| `rimandi` | rimandi del revisore |
| `motivo_revisione` | motivo dell'ultimo rimando, o assente |
| `limite_raggiunto` | impostato dal nodo limite |

**Registro del turno** (oggetto creato a ogni richiesta, condiviso con gli involucri degli strumenti, fuori dallo stato del grafo):
- `traccia`: le chiamate agli strumenti in ordine, nel formato `strumenti` di `messaggi.md`;
- `passaggi`: i passaggi di `cerca_linee_guida` per numero, con l'indice `id → numero`;
- `server_non_disponibili`: i server MCP che non hanno risposto al caricamento.

Tenerlo fuori dallo stato fa sì che traccia e passaggi siano disponibili anche quando il grafo si ferma al limite o per un errore.

### 3. Strumenti

**Caricamento a ogni turno.** All'inizio di ogni richiesta l'agente chiede l'elenco degli strumenti (`tools/list`) ai due server in parallelo, con il `Client` dell'SDK `mcp` 2.x (decisione 0014) e un timeout di 2 secondi. Ogni strumento MCP diventa uno `StructuredTool` di LangChain con nome, descrizione e schema JSON dei parametri dichiarati dal server; l'esecuzione chiama `tools/call` sullo stesso server. Gli strumenti di un server che non risponde mancano per quel turno; il server entra in `server_non_disponibili`, il prompt dell'agente riceve un avviso (punto 4) e la risposta riceve la frase fissa del punto 5.

**Involucro.** Ogni strumento caricato è avvolto da un involucro che:
1. misura `durata_ms`;
2. interpreta il JSON `esito` / `dati` / `errore` dello strumento e ricava `esito` e `codice` come nella tabella di `messaggi.md`: dati → `ok`, `null`; `nessun_prodotto` o `nessun_risultato` → `vuoto`, codice; altro errore dichiarato → `errore`, codice; connessione fallita o server che non risponde → `errore`, `strumento_non_disponibile`, `risultato` `null`;
3. aggiunge la chiamata alla traccia del registro (nome, argomenti, esito, codice, durata, risultato);
4. restituisce al modello il JSON dello strumento; se il server non risponde, un JSON di errore con codice `strumento_non_disponibile` e un messaggio in italiano. Non solleva eccezioni.

**Numerazione dei passaggi** (solo `cerca_linee_guida`). L'involucro assegna a ogni passaggio un numero intero unico nel turno, a partire da 1; un passaggio con un `id` già visto nel turno riceve lo stesso numero. Il modello riceve i passaggi con il campo `numero` aggiunto e il prompt chiede di citarli come `[n]`. Nella traccia `risultato` resta il JSON originale dello strumento.

### 4. Prompt

Un file Markdown in italiano per ogni nodo con il modello, in `agente/src/agente/prompt/`: `riassunto.md`, `router.md`, `rifiuto.md`, `agente.md`, `revisore.md`. Il prompt dell'agente impone:
- uso degli strumenti per ogni dato su prodotti, valori nutrizionali e allergeni, mai valori a memoria;
- citazione `[n]` per ogni informazione dalle linee guida, solo con i numeri dei passaggi ricevuti, accanto alle sole frasi tratte da quel passaggio (tutti i numeri se la frase viene da più passaggi); parentesi quadre solo per questi numeri (aggiunto dopo le prove del 5/12);
- dichiarazione esplicita di risultati vuoti ed errori (compreso `indice_non_pronto`), senza riempire i vuoti con conoscenza propria;
- richiesta di chiarimento se la domanda è ambigua o se `cerca_prodotto` risponde `troppe_corrispondenze`;
- se `cerca_prodotto` restituisce più prodotti e la domanda non dice quale: dichiarare su quale si risponde (nome, marca, codice a barre), elencare gli altri per nome e invitare a precisare; per gli allergeni, dire che l'esito vale solo per il prodotto verificato (aggiunto dopo le prove del 5/12);
- italiano corretto e naturale, senza parole in inglese (aggiunto dopo le prove del 5/12);
- nessuna indicazione medica, dieta per patologie o diagnosi, con rinvio al medico;
- invito a verificare l'etichetta (dati Open Food Facts inseriti da volontari);
- gli allergeni dichiarati dall'utente nella cronologia vanno verificati con `verifica_allergeni` quando si parla di un prodotto.

**Avviso sui server non disponibili** (aggiunto il 12/12). Se all'inizio del turno uno o entrambi i server non hanno risposto all'elenco degli strumenti, il codice (`avviso_server` in `nodi.py`) aggiunge in fondo al prompt dell'agente, in ogni chiamata del turno, una sezione `## Strumenti non disponibili in questo turno` con un avviso per ogni server mancante, nell'ordine di `server_non_disponibili`. I testi sono file versionati come gli altri prompt:
- `non_disponibile_mcp_prodotti.md`: mancano `cerca_prodotto`, `verifica_allergeni` e `confronta_prodotti`; per i dati di un prodotto (valori nutrizionali, Nutri-Score, allergeni, confronti) scrivere all'utente che ora non sono verificabili; non cercarli nelle linee guida con `cerca_linee_guida`; niente risposte a memoria né stime;
- `non_disponibile_mcp_linee_guida.md`: manca `cerca_linee_guida`; per consigli o informazioni delle linee guida scrivere all'utente che ora non sono consultabili; niente contenuti a memoria e niente citazioni `[n]`.

L'avviso va solo al nodo agente (router, rifiuto e revisore non usano strumenti) e resta un solo messaggio di sistema. Perché: nella prova dell'11/12 (caso "errore di uno strumento", `mcp_prodotti` fermo, "Quanti zuccheri hanno i Baiocchi?") la sola nota con l'elenco degli strumenti mancanti non è bastata: il modello ha chiamato cinque volte `cerca_linee_guida` cercando il dato del prodotto nei documenti, fino al limite di iterazioni (206 s). La frase fissa del punto 5 resta, perché la dichiarazione all'utente non deve dipendere dal modello. Verificato il 12/12 dall'interfaccia con il modello vero ([`prove-sistema-completo.md`](prove-sistema-completo.md), casi 5 e 5b): con `mcp_prodotti` o `mcp_linee_guida` fermo il modello non chiama strumenti, dichiara il dato non disponibile e il turno dura circa 97 s con 3 chiamate.

### 5. Costruzione della risposta

Dopo il grafo, nel codice (`messaggi.md`):

1. **Testo:** l'ultima risposta dell'agente, oppure il testo del rifiuto o del nodo limite.
2. **Citazioni:** il codice cerca nel testo le citazioni `[n]` e `[n, m, ...]`. Un numero presente in `passaggi` diventa una fonte; uno assente viene tolto dal testo e aggiunto a `citazioni_scartate`. Una parentesi rimasta senza numeri validi viene tolta. Sono citazioni solo i numeri di 1-3 cifre: nelle prove del 2/12 il modello ha scritto un codice a barre tra parentesi quadre (`[8076809513388]`), che deve restare nel testo invece di finire in `citazioni_scartate`. Prima di questo controllo il codice toglie dal testo, con lo spazio che li precede, i riferimenti tra parentesi quadre fatti solo di nomi di strumenti o codici di esito dei contratti (`[verifica_allergeni]`, `[nessun_risultato]`, scritti dal modello nelle prove del 5/12 e del 2/12; elenco chiuso `NOMI_NON_CITAZIONI` in `fonti.py`). Non finiscono in `citazioni_scartate`, che il contratto definisce come elenco di numeri.
3. **Fonti:** solo i passaggi citati, in ordine di numero. Corrispondenza: `numero`; `documento`; `direttiva` ← `titolo_direttiva`; `sezione`; `pagina`; `url`; `estratto` ← i primi 200 caratteri di `testo` (tagliati all'ultima parola intera, con "…").
4. **Frasi fisse aggiunte in fondo dal codice:**
   - se `server_non_disponibili` non è vuoto e il turno è passato dal nodo agente (non per un rifiuto): quali strumenti non erano disponibili in questo turno;
   - se nel turno è stato chiamato uno strumento dei prodotti e il testo non contiene già la parola "etichetta": l'invito a verificare l'etichetta perché i dati Open Food Facts sono inseriti da volontari.
5. **`strumenti`:** la traccia del registro. **`limite_raggiunto`:** dallo stato.

### 6. Errori

| Situazione | Risposta |
|---|---|
| LM Studio spento, irraggiungibile o senza il modello, in qualunque nodo | HTTP 503 `modello_non_raggiungibile` |
| Il turno supera `TEMPO_MASSIMO` (timeout sull'intera esecuzione del grafo) | HTTP 504 `tempo_scaduto` |
| `recursion_limit` superato o altro errore imprevisto | HTTP 500 `errore_interno`, dettaglio nel log |
| Errore o risultato vuoto di uno strumento | nessuna eccezione: traccia, modello, dichiarazione nella risposta |
| Uscita non valida di router o revisore | valore predefinito (`in_ambito` / `coerente`), avviso nel log |

**Uscite strutturate.** Router e revisore usano `with_structured_output` di `langchain-openai` con uno schema JSON (`response_format` di LM Studio). Se una prova con il modello reale mostra che lo schema non viene rispettato, si legge il JSON dal testo della risposta; in entrambi i casi un'uscita non valida prende il valore predefinito.

### 7. Configurazione

Nuove variabili d'ambiente, oltre a quelle esistenti (`LMSTUDIO_URL`, `MODELLO`, `MCP_PRODOTTI_URL`, `MCP_LINEE_GUIDA_URL`):

| Variabile | Predefinito | Perché |
|---|---|---|
| `MAX_ITERAZIONI` | 6 | una domanda combinata tipica fa 4 chiamate all'agente (prodotto → allergeni → linee guida → risposta), un rimando ne aggiunge 1, più 1 di margine |
| `MAX_RIMANDI` | 1 | ogni rimando costa da 20 a 130 secondi su CPU nella stima iniziale, circa 350 s con i passaggi veri (prove del 5/12) |
| `SOGLIA_RIASSUNTO` | 8 | i casi di prova stanno sotto la soglia: nessuna chiamata in più |
| `MESSAGGI_RECENTI` | 4 | gli ultimi due scambi restano parola per parola |
| `TEMPO_MASSIMO` | 600 | secondi; i 90 indicativi di `messaggi.md` non bastano con fino a 7 chiamate. Era 240, portato a 480 dopo le misure del 2/12 (combinato 339 s) e a 600 dopo quelle del 5/12 (combinato 466 s), vedi "Tempi" |
| `AGENTE_FINTO` | 0 | con 1, `POST /messaggio` usa le risposte fisse dello scheletro (prove dell'interfaccia senza LM Studio) |

La temperatura del modello è fissata a 0 nel codice, per casi di prova più ripetibili.

### 8. Tempi

| Caso | Chiamate al modello | Stima su CPU |
|---|---|---|
| fuori ambito | router, rifiuto: 2 | 20-130 s |
| quesito sui documenti | router, agente ×2, revisore: 4 | 40-260 s |
| combinato con un rimando | fino a 7 | 70-450 s |

**Misure del 2/12** (LM Studio, `google/gemma-4-e4b` su CPU, contesto 8192, server MCP ancora scheletri): una chiamata al modello costa circa 50-70 s, più delle stime; fuori ambito 115 s (2 chiamate), quesito sui documenti 202 s (4), combinato 339 s (5). Dettaglio in [`casi-di-prova.md`](casi-di-prova.md).

`TEMPO_MASSIMO` resta configurabile; dopo le misure del 2/12 il predefinito è passato da 240 a 480 s.

**Misure del 5/12** (Compose, catalogo di 80 prodotti e indice vero in Qdrant, stesso modello): con i passaggi veri, lunghi, nel contesto una chiamata costa circa 30-95 s; fuori ambito 111 s (2 chiamate), quesito sui documenti 318 s (4), combinato 466 s (5), a 14 s dal limite di 480 s: un solo rimando del revisore (circa 95 s) lo farebbe scadere. Il predefinito passa quindi a **600 s**, che coprono il combinato misurato più una chiamata. Il timeout dell'interfaccia deve restare più lungo di quello dell'agente, **almeno 660 s** (`messaggi.md`, "Tempi"): va comunicato a Carlo.

### 9. Struttura del codice

In `agente/src/agente/`:

| File | Contenuto |
|---|---|
| `stato.py` | stato del grafo |
| `nodi.py` | i sette nodi, creati a partire dal modello e dalle impostazioni |
| `grafo.py` | `costruisci_grafo(modello, strumenti, impostazioni, registro)`: nodi e archi |
| `registro.py` | registro del turno |
| `strumenti.py` | involucro degli strumenti, caricamento dai server MCP |
| `fonti.py` | numerazione dei passaggi, filtro delle citazioni, costruzione delle fonti |
| `servizio.py` | `rispondi(richiesta)`: registro, strumenti, grafo, tempo massimo, costruzione della risposta |
| `prompt/*.md` | un prompt per nodo |

`app.py` chiama `servizio.rispondi` (o `risposte_fisse.rispondi` con `AGENTE_FINTO=1`). Modello e strumenti si passano a `costruisci_grafo`: è ciò che permette di provare il grafo con un modello finto e strumenti finti.

### 10. Test

Senza LM Studio e senza rete, con:
- un **modello finto** scritto per i test: restituisce in sequenza risposte preparate (testo, chiamate a strumenti, JSON per router e revisore) e registra i messaggi ricevuti;
- **server MCP finti in memoria** (`MCPServer` dell'SDK, come nei test di `/salute`) con strumenti dai nomi di quelli veri, che rispondono nel formato dei contratti; per i casi di guasto, un server che non risponde a `tools/list` e uno strumento che solleva un errore di connessione durante la chiamata.

| Gruppo | Casi |
|---|---|
| Instradamento | fuori ambito → rifiuto, senza strumenti; uscita non valida del router → agente; cronologia sotto la soglia → nessuna chiamata di riassunto; sopra la soglia → riassunto più ultimi `MESSAGGI_RECENTI` intatti |
| Ciclo | arresto quando il modello non chiede strumenti; al limite → nodo limite, `limite_raggiunto`, traccia conservata; più strumenti nello stesso passo = una iterazione |
| Revisore | `non_coerente` → un rimando con il motivo nel prompt, poi la risposta passa anche se ancora `non_coerente`; uscita non valida = `coerente`; le chiamate dopo il rimando contano nel limite |
| Strumenti | tabella `esito` / `codice`; durata registrata; server giù al caricamento → avviso nel prompt dell'agente (server giusto, entrambi giù, nessun avviso con i server accesi, solo nel nodo agente) e frase fissa; server che cade durante la chiamata → `strumento_non_disponibile`, `risultato` `null` |
| Fonti | numerazione; stesso `id` = stesso numero in due ricerche; citazione inesistente tolta e in `citazioni_scartate`; corrispondenza dei campi; `[1, 2]`; `estratto` tagliato |
| Risposta ed errori | invito sull'etichetta aggiunto una sola volta e solo dopo strumenti dei prodotti; LM Studio giù → 503; tempo scaduto → 504; `POST /messaggio` da capo a fondo con modello e strumenti finti; `AGENTE_FINTO=1` → risposte fisse |

Le prove con LM Studio reale sono i casi di prova del rapporto (combinato, ambiguo, fuori ambito, privo di evidenze, errore o risultato vuoto): si eseguono a mano e si registrano (richiesta, strumenti, risposta, esito) entro il 7/12.

## Conseguenze

- **agente:** nuove dipendenze `langgraph`, `langchain-openai` (0010); niente `langchain-mcp-adapters`, che richiede `mcp<2`: il client MCP è scritto con l'SDK `mcp` 2.x già presente (0014, accettata); le risposte fisse restano dietro `AGENTE_FINTO`; `/salute` non cambia in questa fase (`indice_non_pronto` resta un limite noto, gestito nel ciclo come errore dello strumento).
- **Contratti:** nessun cambiamento di formato. `TEMPO_MASSIMO` predefinito a 600 secondi (240 prima delle misure del 2/12, 480 prima di quelle del 5/12) rientra in "configurabile, da confermare dopo le prove" di `messaggi.md`, ma il timeout dell'interfaccia va riallineato (almeno 660 s): Issue a Carlo, insieme ad `AGENTE_FINTO` e alle nuove variabili per `.env.example` (Issue #18).
- **mcp_prodotti:** il grafo si prova con strumenti finti; il server vero non è un prerequisito.
- **Più facile:** spiegare il grafo con lo schema della lezione; provare ogni nodo e ogni arco senza LM Studio; garantire nel codice fonti, traccia, dichiarazione dei server mancanti e invito sull'etichetta.
- **Più difficile / limiti noti:**
  - tempi lunghi su CPU (da 2 a 7 chiamate per turno): `tempo_scaduto` possibile nei casi combinati;
  - router e revisore sono lo stesso modello piccolo: possono sbagliare (rifiuti indebiti, falsi allarmi); i valori predefiniti in caso di uscita non valida scelgono la strada meno dannosa;
  - il riassunto può perdere dettagli della cronologia vecchia; gli ultimi messaggi restano intatti;
  - un server giù da prima del turno non lascia chiamate nella traccia: lo segnala solo la frase fissa nella risposta.
