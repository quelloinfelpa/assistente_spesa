# 0009. Formato degli strumenti di `mcp_prodotti`

- **Stato:** accettata (2026-11-30, PR #8)
- **Data:** 2026-11-30
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** mcp_prodotti, agente, mcp_linee_guida (struttura comune dei risultati), web (pannello degli strumenti)

## Contesto

`consegna.md` (sezione 2.4) fissa i campi minimi di `cerca_prodotto` e `verifica_allergeni` e chiede che le interfacce tra componenti siano concordate all'avvio e documentate nel README (sezione 1.3). Lascia aperti alcuni punti che decidono il comportamento dell'agente:

- come rappresentare un dato mancante o dubbio, visto che i dati di Open Food Facts sono inseriti da volontari e i valori si riportano solo se presenti (2.5);
- quando `verifica_allergeni` può dire `assente`, dato che in Open Food Facts un elenco di allergeni vuoto può voler dire "nessun allergene" o "campo non compilato", e in assenza di dati l'esito non deve mai essere `assente` (2.4);
- come l'agente distingue un errore da un risultato, e un errore dall'altro (nessun prodotto, troppe corrispondenze, prodotto inesistente);
- il formato di `confronta_prodotti`, facoltativo ma calcolato dal codice.

## Alternative considerate

**Dati mancanti o dubbi**
- *Oggetto per ogni valore* (`{"valore": …, "stato": …}`): uniforme, ma raddoppia la lunghezza del risultato, che pesa su un modello locale con contesto limitato.
- *Solo `null`*: il più semplice, ma lascia al modello l'interpretazione del `null`.
- *`null` più elenco `non_verificabili`* (scelta): compatto e con un'informazione esplicita che il modello legge senza dedurla.

**Quando un valore è dubbio**
- *Solo se manca*: riporta anche valori palesemente errati (per esempio zuccheri oltre 100 g per 100 g).
- *Anche le segnalazioni di qualità di Open Food Facts* (`data_quality_errors_tags`): più prudente, ma dipende da etichette poco note e difficili da spiegare.
- *Mancante o implausibile secondo regole semplici e scritte* (scelta): deterministico, testabile, spiegabile riga per riga.

**Energia**
- *Solo kcal*: più semplice, ma i prodotti con solo kJ risultano non verificabili.
- *kcal convertita dai kJ se manca*: deterministico, ma presenta come letto un valore derivato.
- *kcal e kJ in due campi, nessuna conversione* (scelta): come sulle etichette italiane; la conversione serve solo a controllare la coerenza tra i due.

**Quando `verifica_allergeni` dice `assente`**
- *Mai*: massima prudenza, ma lo strumento non può mai rassicurare l'utente.
- *Solo se sono compilati sia gli ingredienti sia il campo tracce*: molti prodotti senza dicitura "può contenere" risulterebbero non verificabili.
- *Solo se l'elenco ingredienti è compilato e l'allergene non compare né tra gli allergeni né tra le tracce* (scelta): prudente ma utilizzabile; senza ingredienti l'esito è `non verificabile`.

**Errori**
- *Errore nativo MCP* (`isError` con un testo): standard, ma il tipo di errore va estratto dal testo e alcune librerie client lo trasformano in eccezione.
- *Struttura comune `esito` / `dati` / `errore` con codici fissi* (scelta): l'agente e il pannello degli strumenti leggono tutti i risultati allo stesso modo.

**Dati sugli allergeni mancanti**
- *Errore `dati_allergeni_mancanti`*: segue alla lettera l'elenco degli errori della consegna, ma l'utente non riceve un esito per ciascun allergene.
- *Esito `ok` con ogni allergene `non verificabile` e motivo esplicito* (scelta): il caso è dichiarato e il formato del risultato resta uno solo.

## Decisione

Il formato completo è nel contratto [`docs/contratti/prodotti.md`](../contratti/prodotti.md), richiamato dal README. In sintesi:

1. Ogni strumento restituisce `{"esito": "ok", "dati": …}` oppure `{"esito": "errore", "errore": {"codice", "messaggio", "dettagli"}}`, con codici di errore fissi e documentati. **Si propone la stessa struttura anche per `cerca_linee_guida`**: la scelta spetta al responsabile di `mcp_linee_guida` e al contratto `docs/contratti/ricerca.md`; la richiesta gli arriva con una Issue (decisione 0008).
2. Un dato mancante o dubbio vale `null` e compare in `non_verificabili`; mai stimato, convertito o sostituito con 0. È dubbio un valore negativo, oltre 100 g per 100 g, oltre 900 kcal per 100 g, o con kcal e kJ incoerenti di oltre il 10%.
3. `cerca_prodotto` restituisce al massimo 5 prodotti; oltre, l'errore `troppe_corrispondenze` con alcuni esempi per chiedere un chiarimento.
4. `verifica_allergeni` riconosce i 14 allergeni del Regolamento UE 1169/2011 con una tabella di sinonimi nel codice; ogni nome non riconosciuto è `non verificabile`. L'esito segue la regola: `presente` se in `allergens_tags`, altrimenti `tracce` se in `traces_tags`, altrimenti `assente` solo se gli ingredienti sono compilati, altrimenti `non verificabile`.
5. `confronta_prodotti` accetta da 2 a 5 codici e indica per ogni riga il prodotto `migliore` calcolato dal codice (Nutri-Score più vicino ad `a`, valore più basso per energia, grassi, zuccheri e sale); nessun `migliore` per le proteine né per le righe con valori non verificabili.
6. Ogni risultato con esito `ok` contiene un `avviso` fisso che invita a verificare l'etichetta, inserito dal codice e non dal modello.

## Conseguenze

- **mcp_prodotti**: il catalogo deve conservare `allergens_tags`, `traces_tags`, `ingredients_text`, il Nutri-Score e i nutrienti grezzi, così ogni esito può citare il campo da cui deriva. Le regole di plausibilità e la tabella degli allergeni vanno coperte da test.
- **agente**: legge `esito` prima di tutto; con `troppe_corrispondenze` chiede un chiarimento, con `non_verificabili` dichiara il dato come non disponibile. Il prompt di sistema non deve più garantire da solo l'invito a verificare l'etichetta.
- **mcp_linee_guida**: se la struttura comune viene accettata, `cerca_linee_guida` restituisce i passaggi dentro `dati` e usa la stessa forma per gli errori (per esempio `nessun_risultato`).
- **web**: il pannello degli strumenti può mostrare esito e codice di errore senza conoscere il singolo strumento.
- Limiti noti: le soglie di plausibilità sono semplici e non intercettano valori sbagliati ma plausibili; la tabella degli allergeni copre solo i sinonimi elencati; un prodotto con ingredienti compilati ma allergeni non etichettati in Open Food Facts può risultare `assente` per errore dei dati di origine (motivo dell'`avviso` fisso).
- Le categorie ammesse dal parametro `categoria` si fissano quando si definisce il catalogo; aggiungerle non cambia il formato.
