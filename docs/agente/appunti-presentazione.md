# Appunti per la presentazione: agente e strumenti

Appunti di Emanuele Oi su `agente/` e `mcp_prodotti/`, aggiornati a ogni passo significativo. Servono a spiegare scelte, limiti e collegamenti con le altre parti; in caso di dubbio fanno fede le decisioni in [`docs/decisioni/`](../decisioni/README.md) e i contratti in [`docs/contratti/`](../contratti/prodotti.md).

## Scelte fatte

| Scelta | Perché | Decisione |
|---|---|---|
| Due server MCP: `mcp_prodotti` (mio) e `mcp_linee_guida` (Michele) | ognuno possiede e prova il proprio strumento da cima a fondo; l'agente si collega a entrambi | [0003](../decisioni/0003-server-mcp-separati.md) |
| Catalogo prodotti locale, acquisito una volta e versionato | nessuna dipendenza dalla rete né dai limiti di Open Food Facts durante la prova (l'aula condivide l'IP) | [0004](../decisioni/0004-dati-versionati-e-indicizzazione-automatica.md) |
| Risultati con struttura comune `esito` / `dati` / `errore` e codici di errore fissi | l'agente distingue errori e risultati senza interpretare testo libero; il pannello strumenti li mostra tutti allo stesso modo | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| Dato mancante o dubbio: `null` più elenco `non_verificabili` | i valori si riportano solo se presenti; il modello riceve l'informazione in modo esplicito senza dover dedurre il significato del `null` | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| Regole di plausibilità semplici (negativo, oltre 100 g, oltre 900 kcal, kcal/kJ incoerenti oltre il 10%) | scartano gli errori evidenti dei volontari in modo deterministico e testabile | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| kcal e kJ in due campi, senza conversione | una conversione sarebbe un dato derivato presentato come letto | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| `assente` solo con ingredienti compilati | in Open Food Facts un elenco di allergeni vuoto può voler dire "non compilato": senza ingredienti non si può escludere nulla | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| 14 allergeni UE con tabella di sinonimi; nome sconosciuto → `non verificabile` | la corrispondenza è codice, non giudizio del modello; "lattosio" non è un allergene e collegarlo al latte sarebbe una deduzione | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| `avviso` fisso inserito dal codice in ogni risultato | l'invito a verificare l'etichetta (consegna 2.5) non dipende dal prompt | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| `confronta_prodotti` indica il `migliore` per riga, ma non per le proteine né con valori mancanti | il confronto è del codice (deterministico); "più proteine è meglio" sarebbe un giudizio nutrizionale; un confronto incompleto non si dichiara | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| Python 3.14 con uv (`pyproject.toml` + `uv.lock` per componente) e pytest | versione stabile e supportata a lungo; versioni bloccate per un build riproducibile su macchina pulita | [0010](../decisioni/0010-stack-agente-e-mcp-prodotti.md) |
| LangGraph per l'agente, modello via `langchain-openai` verso LM Studio | grafo esplicito (modello → strumenti → arresto) e limite di iterazioni come parametro, invece di un ciclo da costruire a mano | [0010](../decisioni/0010-stack-agente-e-mcp-prodotti.md) |
| `langchain-mcp-adapters` come client MCP | si collega ai due server e converte gli strumenti MCP in strumenti LangGraph con poche righe | [0010](../decisioni/0010-stack-agente-e-mcp-prodotti.md) |
| FastMCP dell'SDK ufficiale `mcp` per il server (in `mcp` 2.x si chiama `MCPServer`) | parametri tipizzati dai type hint, trasporto HTTP incluso, libreria ufficiale | [0010](../decisioni/0010-stack-agente-e-mcp-prodotti.md) |
| Trasporto streamable HTTP su `/mcp` | i server stanno in container diversi dall'agente (niente `stdio`); SSE è deprecato | [0010](../decisioni/0010-stack-agente-e-mcp-prodotti.md) |
| `mcp_prodotti` senza sessione (`stateless_http`) e con risposte JSON, porta 8001 | ogni richiesta è indipendente, un riavvio del container non lascia sessioni scadute; nessuno stream da gestire; si prova anche con `curl` | interna al componente (README di `mcp_prodotti`) |
| Errori del contratto nel JSON con `isError` falso; eccezioni impreviste → `errore_interno` | il modello riceve codice e messaggio intatti; il server non cade per un errore in uno strumento | [0009](../decisioni/0009-formato-strumenti-prodotti.md) |
| Scheletro prima della logica vera: formato e validazione definitivi, dati fissi | il sistema completo si monta presto (pianificazione, "prima finto, poi vero"); nello scheletro gli allergeni sono sempre `non verificabile`, mai `assente` | pianificazione |
| Cronologia mandata dall'interfaccia, solo testi; l'agente non ha stato e accorcia lui la cronologia | un solo database delle conversazioni (quello di `web`); contesto corto per un modello locale; l'agente sa quanto contesto regge il modello | [0011](../decisioni/0011-formato-messaggi-interfaccia-agente.md) |
| Fonti solo citate con `[n]` e verificate dal codice; citazioni non valide scartate e riportate in `citazioni_scartate` | il modello non può citare fonti mai recuperate (consegna 1.1.5): il controllo è nel codice, non solo nel prompt | [0011](../decisioni/0011-formato-messaggi-interfaccia-agente.md) |
| Errori HTTP con `{"errore": {"codice", "messaggio"}}`; server MCP giù e limite di iterazioni come risposta normale che lo dichiara | l'interfaccia distingue i casi senza leggere testo libero; l'utente riceve comunque ciò che l'agente sa | [0011](../decisioni/0011-formato-messaggi-interfaccia-agente.md) |
| `GET /salute` risponde 200 anche senza LM Studio | `docker compose up` parte anche con il modello spento; l'interfaccia mostra l'errore solo quando serve (consegna 4.3.3) | [0011](../decisioni/0011-formato-messaggi-interfaccia-agente.md) |
| FastAPI per l'API dell'agente | formato deciso da noi nel contratto con Carlo, streaming possibile; LangGraph Server imporrebbe formato e stato propri | [0010](../decisioni/0010-stack-agente-e-mcp-prodotti.md) |
| Scheletro dell'agente con risposte fisse e parole chiave (`#errore-modello`, `#limite`, `#mcp-giu`, ...) che provocano ogni caso del contratto | l'interfaccia si sviluppa e si prova in tutti i suoi stati senza LM Studio e prima del ciclo vero; validazione ed errori sono già definitivi | [0011](../decisioni/0011-formato-messaggi-interfaccia-agente.md) |
| `/salute` con controlli veri in parallelo (2 s di timeout ciascuno); il modello è "raggiungibile" solo se `GET /models` di LM Studio elenca quello configurato | diagnosi utile già ora; LM Studio acceso ma senza il modello farebbe comunque fallire `/messaggio` | [0011](../decisioni/0011-formato-messaggi-interfaccia-agente.md) |

## Limiti noti

| Limite | Effetto | Soluzione adottata o tentata | Caso di prova |
|---|---|---|---|
| Le soglie di plausibilità non intercettano valori sbagliati ma plausibili | un valore errato può essere riportato come verificato | `avviso` fisso: verificare l'etichetta | da definire |
| Un prodotto con ingredienti compilati ma allergeni non etichettati in Open Food Facts risulta `assente` | falso "assente" dovuto ai dati di origine | regola prudente + `avviso`; `campo` e `motivo` mostrano da dove viene l'esito | da definire |
| La tabella degli allergeni copre solo i sinonimi elencati | un sinonimo non previsto dà `non verificabile` | errore sul lato prudente; la tabella si estende senza cambiare formato | da definire |
| Ricerca per nome come sottostringa | nomi scritti diversamente dal catalogo non si trovano | `troppe_corrispondenze` / `nessun_prodotto` portano l'agente a chiedere chiarimenti | da definire |
| Il controllo delle citazioni verifica che il passaggio sia stato recuperato, non che dica ciò che la risposta gli attribuisce | una citazione può essere formalmente valida ma usata male | prompt che chiede di citare solo ciò che il passaggio afferma; `estratto` visibile all'utente | quesito sui documenti |
| Python 3.14 scelto senza verificare in anticipo i pacchetti precompilati delle dipendenze | il build dell'immagine potrebbe fallire o dover compilare | verificato per `mcp_prodotti` (30/11) e per lo scheletro di `agente` con FastAPI e `mcp` (1/12): l'immagine `python:3.14-slim`, senza compilatori, si costruisce; da ricontrollare quando si aggiungono LangGraph e `langchain-openai` | — |

## Domande probabili

- **Perché non lasciare al modello la verifica degli allergeni?** Perché la consegna la vuole deterministica e un modello può sbagliare o inventare; il codice applica sempre la stessa regola e indica il campo da cui deriva l'esito.
- **Perché un elenco di allergeni vuoto non vuol dire "assente"?** In Open Food Facts il campo può essere semplicemente non compilato. Diciamo `assente` solo se l'elenco ingredienti c'è, quindi qualcuno ha inserito i dati del prodotto.
- **Cosa succede se cerco "biscotti"?** Più di 5 corrispondenze: lo strumento restituisce `troppe_corrispondenze` con alcuni esempi e l'agente chiede all'utente di precisare (caso di prova "richiesta ambigua").
- **Perché non convertite i kJ in kcal quando mancano?** Sarebbe un valore calcolato presentato come dato di etichetta; usiamo la conversione solo per controllare la coerenza dei due valori.
- **Perché una struttura di errore vostra invece di quella di MCP?** Con `isError` il tipo di errore sta in un testo libero e alcuni client lo trasformano in eccezione; con codici fissi l'agente reagisce in modo diverso a "nessun prodotto" e "troppe corrispondenze".
- **Come garantite l'invito a verificare l'etichetta?** Lo inserisce il codice in ogni risultato (`avviso`), non solo il prompt.
- **Perché non c'è un "migliore" per le proteine?** Decidere se più proteine sia meglio è un giudizio nutrizionale, fuori dal perimetro di uno strumento deterministico.
- **Perché LangGraph e non un ciclo scritto a mano?** Il ciclo modello/strumenti diventa un grafo esplicito: un nodo chiama il modello, un nodo esegue gli strumenti, un arco condizionale decide se fermarsi (nessuna chiamata a strumenti) o continuare; il numero massimo di iterazioni è un parametro dell'esecuzione. Un ciclo a mano avrebbe richiesto di scrivere e spiegare tutto questo da zero.
- **Perché streamable HTTP?** Agente e server MCP sono in container diversi: `stdio` funziona solo se il client avvia il server come processo figlio. SSE era il trasporto HTTP precedente ed è deprecato nella specifica MCP. Streamable HTTP è quello attuale ed è supportato sia dal server (FastMCP) sia dal client (`langchain-mcp-adapters`).

- **Come garantite che le fonti siano tra i risultati della ricerca?** Il codice dell'agente numera i passaggi restituiti da `cerca_linee_guida` nel turno; il modello cita `[n]`; dopo il grafo il codice tiene solo i numeri che corrispondono a un passaggio e scarta gli altri, elencandoli in `citazioni_scartate`. Le fonti mostrate sono costruite dai passaggi, non dal testo del modello.
- **Perché l'agente non salva le conversazioni?** La consegna vuole che l'agente riceva la cronologia della conversazione selezionata (3.2.2) e il database è di `web`: due copie della stessa conversazione potrebbero divergere.
- **Cosa succede se LM Studio è spento?** `POST /messaggio` risponde 503 `modello_non_raggiungibile` con un messaggio leggibile, che l'interfaccia mostra nella conversazione; `GET /salute` continua a rispondere 200, quindi il sistema resta in piedi.
- **Come provate il server senza l'agente?** I test usano il client dell'SDK `mcp` collegato al server in memoria (nessuna rete): controllano nomi e parametri degli strumenti e il formato di ogni risposta. Il container si prova con lo stesso client via HTTP o con `curl`.
- **Cosa fa lo strumento se il codice ha un bug?** L'eccezione viene registrata nel log e lo strumento risponde `errore_interno`: l'agente lo dichiara all'utente invece di ricevere un crash.
- **Come rifiuta l'agente una richiesta malformata?** FastAPI valida il JSON con i modelli Pydantic prima di chiamare il nostro codice; l'eccezione di validazione viene intercettata e riscritta come 422 `richiesta_non_valida` nel formato del contratto, al posto del `{"detail": [...]}` standard di FastAPI.

## Collegamenti con gli altri

- **Michele (`mcp_linee_guida`)**: l'agente chiama `cerca_linee_guida` e costruisce le fonti citate solo dai passaggi restituiti. Proposta aperta: usare la stessa struttura `esito` / `dati` / `errore` (0009); il trasporto MCP deve essere lo stesso per i due server (0003).
- **Carlo (`web`, Docker Compose)**: l'interfaccia chiama `POST http://agente:8000/messaggio` con il messaggio e la cronologia (soli testi) della conversazione selezionata, e mostra `risposta` in Markdown, `fonti` sotto la risposta e `strumenti` nel pannello (contratto `messaggi.md`, decisione 0011). Gli errori arrivano come codice HTTP con `codice` e `messaggio`. Il pannello strumenti può leggere `esito` e codice di errore di ogni chiamata. Compose avvia `mcp_prodotti` con il catalogo versionato. Finché il ciclo non c'è, Carlo prova l'interfaccia con le parole chiave dello scheletro (tabella nel README di `agente/`); in Compose servono le variabili `LMSTUDIO_URL`, `MODELLO`, `MCP_PRODOTTI_URL`, `MCP_LINEE_GUIDA_URL` e l'healthcheck su `GET /salute`.
