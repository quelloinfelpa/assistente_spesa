# Assistente spesa

Prototipo di assistente agentico per la scelta consapevole di prodotti alimentari confezionati. Specifica: [`consegna.md`](consegna.md). Decisioni di progetto: [`docs/decisioni/`](docs/decisioni/README.md).

<!-- Prerequisiti, configurazione, ingestion e avvio: sezioni da completare (vedi decisione 0002). -->

## Contratti tra componenti

Formati concordati tra i componenti (decisione 0008). Ogni contratto sta in un file di `docs/contratti/`.

| Contratto | Tra | File |
|---|---|---|
| Risultati di ricerca (`cerca_linee_guida`) | `mcp_linee_guida` → `agente`, `web` | [`docs/contratti/ricerca.md`](docs/contratti/ricerca.md) |
| Prodotti e allergeni (`cerca_prodotto`, `verifica_allergeni`, `confronta_prodotti`) | `mcp_prodotti` → `agente`, `web` | [`docs/contratti/prodotti.md`](docs/contratti/prodotti.md) |
| Messaggi tra interfaccia e agente | `web` ↔ `agente` | [`docs/contratti/messaggi.md`](docs/contratti/messaggi.md) |
