# Assistente spesa

Prototipo di assistente agentico per la scelta consapevole di prodotti alimentari confezionati. Specifica: [`consegna.md`](consegna.md). Decisioni di progetto: [`docs/decisioni/`](docs/decisioni/README.md).

<!-- Prerequisiti, configurazione, ingestion e avvio: sezioni da completare (vedi decisione 0002). -->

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
