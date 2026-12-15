# Specifica del rapporto di valutazione

Approvata da Michele l'11/12/2026. Riguarda `docs/valutazione/rapporto.md`, richiesto dalla consegna (4.1, punto 4) e affidato a Michele dalla decisione 0002 (Issue #47).

## Perché e per chi

Due lettori:
- **il docente**, che deve verificare che il sistema funzioni: per ogni tipologia della consegna (4.2) vuole vedere cosa si è chiesto, quali strumenti sono stati chiamati, cosa ha risposto il sistema e con quale esito, e dove trovare il risultato registrato;
- **il gruppo, alla presentazione**: un filo da seguire, cioè caso → limite emerso → soluzione adottata o tentata (consegna, ultima riga di 4.2).

## Obiettivi

- Un solo file che si legge da solo e contiene la tabella dei casi di prova e i limiti noti, come chiede la consegna.
- "Sintetico": circa 3-4 pagine. I dettagli restano nei documenti dei componenti, raggiungibili con un collegamento da ogni riga.

## Non obiettivi

- Nessuna prova nuova eseguita per il rapporto: si riporta solo quanto già registrato da Emanuele, Carlo e Michele. Se una verifica manca, si scrive che manca e chi la fa.
- Non sostituisce i documenti dei componenti e non li modifica.

## Da evitare

- Esiti più belli di quelli registrati: "superato con riserve" resta tale, con le riserve.
- Numeri o risposte non presenti nei documenti di origine.
- Una seconda versione della tabella di Emanuele che dice cose diverse: dove i suoi documenti cambiano (casi 1 e 4 dopo la PR #57, prove dall'interfaccia), il rapporto si riallinea prima della consegna.

## Approcci considerati

| Approccio | Pro | Contro |
|---|---|---|
| **A. Rapporto unico che si legge da solo** (scelto da Michele) | il docente trova tutto in un file | la tabella esiste in due posti: va riallineata alla fine |
| B. Rapporto indice che rimanda alle tabelle dei componenti | niente duplicati | cinque file da aprire; la consegna chiede un rapporto "comprensivo della tabella" |
| C. Rapporto generato da uno script dai JSON dei risultati | sempre allineato | risultati grezzi di forme diverse, giudizi comunque scritti a mano, poco tempo |

## Contenuto (scelte di Claude, da correggere)

1. **Sistema e condizioni delle prove.** Tre righe sul sistema e sulle condizioni (data, modello, hardware, catalogo e indice veri, `TEMPO_MASSIMO`), riprese da `docs/agente/tabella-casi-rapporto.md`.
2. **Tabella dei casi di prova.** Una riga per caso con le colonne della consegna (tipologia, richiesta, strumenti invocati con argomenti ed esito, risposta in sintesi, esito) più tempo e collegamento ai dettagli. Fonte: la tabella di Emanuele (casi 1-11), accorciata nella colonna "risposta". Le 7 tipologie della consegna vengono prima; i casi aggiunti (8-11) dopo, segnati come aggiuntivi.
3. **Ricerca nei documenti (`cerca_linee_guida`).** Riepilogo della taratura dell'11/12 (`docs/mcp_linee_guida/taratura.md`): hit@1 e hit@5, soglia e perché, tabella breve con le query reali dell'agente (sale, kombucha, alghe) e l'esito del server. Sono prove dello strumento senza modello, e lo si dice.
4. **Avvio e interfaccia (consegna 4.3).** Per ciascuno dei tre punti: cosa è stato verificato, quando, da chi e con quale agente (finto, testi fissi o modello vero), con collegamento (`docs/web/prove-scheletro.md`, `docs/web/prove-agente.md`). Quello che non è ancora stato fatto, per esempio la prova su macchina pulita, compare come "da verificare", con il responsabile.
5. **Limiti noti.** Una sola tabella per tutto il sistema (limite, caso collegato, soluzione adottata o tentata), unendo i limiti di `tabella-casi-rapporto.md`, `appunti-presentazione.md` e del README di `mcp_linee_guida`. Si tengono quelli che un docente o un utente noterebbe; quelli interni al codice restano nei documenti dei componenti.
6. **Collegamenti**: dove stanno risultati grezzi, casi completi, taratura.

## Tempi e aggiornamenti

- Bozza ora, con i dati al 11/12, e PR verso `dev`. `docs/valutazione/` richiede l'approvazione di uno degli altri due (CODEOWNERS): revisore Emanuele, perché la maggior parte dei casi viene da lui.
- Prima del 14/12 (rapporto definitivo, `docs/pianificazione.md`): riallineamento con i casi 1 e 4 rieseguiti, le prove dall'interfaccia e la prova su macchina pulita, quando esistono.

## Lasciato a chi scrive

Formulazione delle sintesi, ordine dei limiti, quali limiti interni lasciare fuori (con un rimando al documento del componente).

## Piano

1. Raccogliere dai documenti di origine, senza aggiungere nulla: condizioni e casi 1-11 (`docs/agente/tabella-casi-rapporto.md`), risultati della taratura (`docs/mcp_linee_guida/taratura.md`), verifiche dell'interfaccia (`docs/web/prove-scheletro.md`, `docs/web/prove-agente.md`), limiti (`tabella-casi-rapporto.md`, `appunti-presentazione.md`, README principale e di `mcp_linee_guida`).
2. Scrivere `docs/valutazione/rapporto.md` nelle sei sezioni sopra. Controllare a mano ogni numero e ogni esito contro la fonte.
3. Nel README principale (sezioni "Casi di prova e valutazione" e "Limiti noti"): collegamento al rapporto e frase sulla soglia aggiornata alla PR #57. Il README è condiviso e la PR chiede comunque un'approvazione.
4. PR verso `dev` con revisore Emanuele; commento nella Issue #47 con cosa resta da riallineare.
