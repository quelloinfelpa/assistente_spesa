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

## Limiti noti

| Limite | Effetto | Soluzione adottata o tentata | Caso di prova |
|---|---|---|---|
| Le soglie di plausibilità non intercettano valori sbagliati ma plausibili | un valore errato può essere riportato come verificato | `avviso` fisso: verificare l'etichetta | da definire |
| Un prodotto con ingredienti compilati ma allergeni non etichettati in Open Food Facts risulta `assente` | falso "assente" dovuto ai dati di origine | regola prudente + `avviso`; `campo` e `motivo` mostrano da dove viene l'esito | da definire |
| La tabella degli allergeni copre solo i sinonimi elencati | un sinonimo non previsto dà `non verificabile` | errore sul lato prudente; la tabella si estende senza cambiare formato | da definire |
| Ricerca per nome come sottostringa | nomi scritti diversamente dal catalogo non si trovano | `troppe_corrispondenze` / `nessun_prodotto` portano l'agente a chiedere chiarimenti | da definire |

## Domande probabili

- **Perché non lasciare al modello la verifica degli allergeni?** Perché la consegna la vuole deterministica e un modello può sbagliare o inventare; il codice applica sempre la stessa regola e indica il campo da cui deriva l'esito.
- **Perché un elenco di allergeni vuoto non vuol dire "assente"?** In Open Food Facts il campo può essere semplicemente non compilato. Diciamo `assente` solo se l'elenco ingredienti c'è, quindi qualcuno ha inserito i dati del prodotto.
- **Cosa succede se cerco "biscotti"?** Più di 5 corrispondenze: lo strumento restituisce `troppe_corrispondenze` con alcuni esempi e l'agente chiede all'utente di precisare (caso di prova "richiesta ambigua").
- **Perché non convertite i kJ in kcal quando mancano?** Sarebbe un valore calcolato presentato come dato di etichetta; usiamo la conversione solo per controllare la coerenza dei due valori.
- **Perché una struttura di errore vostra invece di quella di MCP?** Con `isError` il tipo di errore sta in un testo libero e alcuni client lo trasformano in eccezione; con codici fissi l'agente reagisce in modo diverso a "nessun prodotto" e "troppe corrispondenze".
- **Come garantite l'invito a verificare l'etichetta?** Lo inserisce il codice in ogni risultato (`avviso`), non solo il prompt.
- **Perché non c'è un "migliore" per le proteine?** Decidere se più proteine sia meglio è un giudizio nutrizionale, fuori dal perimetro di uno strumento deterministico.

## Collegamenti con gli altri

- **Michele (`mcp_linee_guida`)**: l'agente chiama `cerca_linee_guida` e costruisce le fonti citate solo dai passaggi restituiti. Proposta aperta: usare la stessa struttura `esito` / `dati` / `errore` (0009); il trasporto MCP deve essere lo stesso per i due server (0003).
- **Carlo (`web`, Docker Compose)**: l'interfaccia invia all'agente la cronologia della sola conversazione selezionata e mostra risposta, fonti e traccia degli strumenti (formato messaggi da concordare insieme). Il pannello strumenti può leggere `esito` e codice di errore di ogni chiamata. Compose avvia `mcp_prodotti` con il catalogo versionato.
