# Pianificazione

Approvata il 24/11/2026 insieme alle decisioni 0001-0005 (PR #1). Consegna: **mercoledì 16 dicembre 2026**. Le date sono indicative: si correggono qui, con una PR.

## Principio

Prima si monta un sistema completo ma finto, poi si sostituiscono i pezzi finti con quelli veri. Ogni componente rispetta da subito i formati concordati restituendo dati fissi, così l'integrazione non si scopre a fine lavoro.

## Traguardi

| Entro | Traguardo | Chi |
|---|---|---|
| ven 27/11 | Decisioni 0001-0005 approvate; collaboratori aggiunti al repository | tutti |
| ven 27/11 | Formati di scambio scritti nel README e approvati | Michele (ricerca), Emanuele (prodotti), Carlo + Emanuele (messaggi) |
| lun 30/11 | Scheletro funzionante: `docker compose up` avvia tutti i container; i server MCP restituiscono dati fissi conformi ai formati; l'interfaccia invia un messaggio e mostra la risposta | tutti, integrazione Carlo |
| lun 30/11 | Catalogo prodotti acquisito e salvato (≥ 50 prodotti, 3-4 categorie) | Emanuele |
| ven 4/12 | Componenti reali: ricerca sulle linee guida con filtro per direttiva; strumenti prodotti e allergeni; ciclo dell'agente con limite di iterazioni; persistenza delle conversazioni | ciascuno |
| lun 7/12 | Sistema integrato con componenti reali; prima esecuzione di tutti i casi di prova | tutti |
| ven 11/12 | Correzioni dai casi di prova; rapporto di valutazione in bozza; prova di avvio su macchina pulita | tutti, rapporto Michele |
| lun 14/12 | README completo; rapporto definitivo; limiti noti documentati | tutti |
| 15/12 | Riserva per imprevisti; prova della presentazione | tutti |
| mer 16/12 | Consegna | |

### Correzioni al 5/12

- **Catalogo prodotti (30/11 → 5/12, Emanuele, PR #41).** Le ricerche di Open Food Facts sono bloccate agli utenti anonimi (risposta 503 dal 2/12), quindi lo script previsto non poteva scegliere i prodotti. Il catalogo si ricava dall'export Parquet ufficiale di Open Food Facts su Hugging Face, letto in parte con DuckDB (decisione interna in `docs/mcp_prodotti/decisione-catalogo-parquet.md`). Catalogo di 80 prodotti in 4 categorie.
- **Scheletro con Compose (30/11 → 5/12).** `docker-compose.yml` e `.env.example` con qdrant, i due server MCP e l'agente sono nella PR #39; il servizio dell'interfaccia è un segnaposto da completare da Carlo.
- I traguardi dal 7/12 in poi restano invariati.

### Correzioni al 9/12

- **Interfaccia web (30/11 → 8/12, Carlo, PR #54).** `frontend`, `backend` e `db` sono nel Compose dall'8/12, provati da Carlo con l'agente a risposte fisse. Il sistema integrato con il modello vero si prova dal 9/12.
- **Tag di rilascio.** `v0.1` e `v0.2` non sono stati fatti e non si recuperano: `dev` si porta in `main` una volta sola, alla consegna (15-16/12), con il tag `v1.0`, attraverso una PR verso `main` approvata dal gruppo (decisione 0006).

### Correzioni al 12/12

- **Sistema integrato (7/12 → 8-11/12).** In ritardo perché dipendeva dall'interfaccia web, unita l'8/12 (PR #54, vedi sopra). Dopo l'integrazione: correzioni all'agente dalle prime prove dall'interfaccia (PR #56, 9/12), taratura della soglia di `cerca_linee_guida` (PR #57, 11/12), rapporto di valutazione in bozza (PR #58, 11/12, nei tempi).
- **Prova da zero con il modello vero dall'interfaccia (9-11/12, Emanuele).** Sul PC di Emanuele: clone pulito, immagini costruite con `--no-cache` (circa 10 minuti), 7 servizi `healthy` in 53 s, 10 casi eseguiti dall'interfaccia. Resoconto in `docs/agente/prove-sistema-completo.md` (PR #62). Non è ancora la prova su macchina pulita del traguardo dell'11/12: restano il riavvio con le chat salvate, il comportamento con LM Studio spento e il controllo nel browser, chiesti a Carlo nella Issue #59.
- **Correzioni dai casi di prova (12/12, PR #62).** Avviso al modello sui server MCP non disponibili a inizio turno (agente), verificato dall'interfaccia con ciascuno dei due server fermo. Il caso combinato, rieseguito con il PC scarico, scade di nuovo a 600 s: resta un limite noto, con la causa probabile documentata (ragionamento del modello attivo in ogni chiamata).
- **Restano:** 14/12 README e rapporto definitivi; 15/12 riserva e prova della presentazione; 16/12 consegna, con la PR verso `main` e il solo tag `v1.0` (vedi "Correzioni al 9/12").

Ai traguardi del 30/11 (scheletro), 7/12 (sistema integrato) e 16/12 (consegna) si porta `dev` in `main` con un tag (`v0.1`, `v0.2`, `v1.0`), vedi decisione 0006.

## Piani dei singoli componenti

Ognuno, dopo l'approvazione, scompone il proprio lavoro in `docs/<componente>/` (specifica e piano) rispettando i traguardi sopra:

- `docs/web/`: Carlo
- `docs/agente/` e `docs/mcp_prodotti/`: Emanuele
- `docs/mcp_linee_guida/`: Michele

Se un piano non riesce a rispettare un traguardo, si aggiorna questo file con una PR invece di slittare in silenzio.
