# Assistente spesa

Prototipo di assistente agentico per la scelta consapevole di prodotti alimentari confezionati. Specifica: [`consegna.md`](consegna.md). Decisioni di progetto: [`docs/decisioni/`](docs/decisioni/README.md).

## Avvio

**Prerequisiti:** Docker con Docker Compose v2 (su Docker Desktop lasciare al motore almeno 6 GB di memoria: il solo `mcp_linee_guida` ne usa circa 2), [LM Studio](https://lmstudio.ai) sull'host con il server locale attivo sulla porta 1234 e il modello `google/gemma-4-e4b` caricato (o un altro, indicato in `MODELLO`).

```bash
cp .env.example .env          # configurazione: valori già adatti a Compose, commentati nel file
docker compose up -d --build  # costruisce le immagini e avvia qdrant, mcp_linee_guida, mcp_prodotti, agente
docker compose ps             # stato e controlli di salute dei servizi
```

- **Primo build:** qualche minuto e la rete; `mcp_linee_guida` scarica il modello di embedding (~1,5 GB) e i PDF del corpus, verificati con la loro impronta (decisione 0013).
- **Indicizzazione automatica:** al primo avvio `mcp_linee_guida` indicizza da solo il corpus in Qdrant (~21 minuti su CPU); intanto `cerca_linee_guida` risponde `indice_non_pronto`. L'indice resta nel volume `assistente_spesa_qdrant_dati`: ai riavvii successivi il server è pronto in pochi secondi. Per reindicizzare a mano: `docker compose exec mcp_linee_guida mcp-linee-guida-indicizza --forza` (oppure `docker compose down -v`, che cancella il volume).
- **Catalogo prodotti:** è già nell'immagine di `mcp_prodotti`, nessuna chiamata a Open Food Facts all'avvio (decisione 0004).
- **Indirizzi sull'host** (solo `127.0.0.1`, per le prove): agente `http://localhost:8000` (`GET /salute`, `POST /messaggio`), `mcp_prodotti` `http://localhost:8001/mcp`, `mcp_linee_guida` `http://localhost:8002/mcp`. Qdrant resta interno.
- **Senza LM Studio** l'agente parte comunque (`/salute` risponde 200) e a ogni messaggio restituisce l'errore `modello_non_raggiungibile`; con `AGENTE_FINTO=1` in `.env` usa risposte fisse, utili per provare l'interfaccia.
- **Arresto:** `docker compose down` (l'indice resta nel volume).

L'interfaccia web (`web/`) non è ancora nel Compose: il segnaposto in `docker-compose.yml` indica cosa serve.

## Corpus documentale

Documenti del CREA scaricati dai siti ufficiali durante il build di `mcp_linee_guida` e verificati con la loro impronta SHA-256: non sono inclusi nel repository perché riportano "Tutti i diritti sono riservati" (decisione [0013](docs/decisioni/0013-corpus-scaricato-e-indice-persistente.md)).

- *Linee guida per una sana alimentazione*, revisione 2018: documento completo, 13 direttive.
- *Dossier scientifico* delle Linee guida, edizione 2018, parti selezionate:

| Parte | Pagine |
|---|---|
| Cap. 4 Più cereali integrali e legumi | 645-706 |
| Cap. 6 I grassi alimentari | 759-856 |
| Cap. 7 Zuccheri ed edulcoranti naturali e sintetici | 857-930 |
| Cap. 8 Sale | 931-978 |
| Cap. 10 §4 Porzioni standard e frequenze di consumo | 1117-1126 |
| Cap. 12 §7 Allergie e intolleranze alimentari | 1415-1424 |
| Cap. 12 §8 L'etichettatura degli alimenti | 1425-1445 |

Criterio: le parti che riguardano la scelta di prodotti confezionati (zuccheri, grassi, sale, cereali, frequenze di consumo, etichetta, allergeni). Le Linee guida complete coprono comunque tutte le 13 direttive.

## Contratti tra componenti

Formati concordati tra i componenti (decisione 0008). Ogni contratto sta in un file di `docs/contratti/`.

| Contratto | Tra | File |
|---|---|---|
| Risultati di ricerca (`cerca_linee_guida`) | `mcp_linee_guida` → `agente`, `web` | [`docs/contratti/ricerca.md`](docs/contratti/ricerca.md) |
| Prodotti e allergeni (`cerca_prodotto`, `verifica_allergeni`, `confronta_prodotti`) | `mcp_prodotti` → `agente`, `web` | [`docs/contratti/prodotti.md`](docs/contratti/prodotti.md) |
| Messaggi tra interfaccia e agente | `web` ↔ `agente` | [`docs/contratti/messaggi.md`](docs/contratti/messaggi.md) |
