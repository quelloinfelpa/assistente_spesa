# Casi di prova dall'interfaccia web, 12 dicembre 2026

Risposte grezze dei casi rimasti in attesa dopo la serie dell'11/12, eseguiti come allora attraverso l'API del front-end (`http://127.0.0.1:8080/api`, come la pagina), con il modello vero. Resoconto commentato in [`docs/agente/prove-sistema-completo.md`](../../prove-sistema-completo.md).

## Condizioni

- Stesso sistema dell'11/12: progetto Compose separato `prova_web`, avviato da un clone pulito di GitHub ([`../2026-12-11/LEGGIMI.md`](../2026-12-11/LEGGIMI.md)), indice già nel volume.
- Casi 13 e 03: clone al commit `a268593`, agente dell'immagine del 9/12 (commit `1799374`, PR #56), `mcp_linee_guida` con la PR #57. Casi 05 e 05b: clone portato a `6742208` (branch `fix/agente-server-non-disponibili`, contiene l'avviso sui server non disponibili del commit `c0c59f1`), ricostruito solo l'agente.
- LM Studio con `google/gemma-4-e4b`, contesto 8192, 4 richieste in parallelo (`n_slots = 4`), solo CPU; modello caricato alle 13:44 e riscaldato con una richiesta (33 s). `TEMPO_MASSIMO=600`, `AGENTE_TIMEOUT=660`.
- Prima del combinato: 18,1 GB di memoria libera su 47,7, CPU allo 0% (`casi.log`).
- Ogni caso in una conversazione nuova; i due turni del caso 13 nella stessa conversazione. Nei casi 05 e 05b il servizio è stato fermato prima della domanda (aspettando che `/salute` lo desse non raggiungibile) e riavviato dopo.

## Esiti

| File | Caso | HTTP | Durata | Strumenti (esito) |
|---|---|---|---|---|
| `13_turni_linee_guida.json` | due turni sulle linee guida | 200, 200 | 451,9 s, 320,1 s | turno 1: `cerca_linee_guida` (ok); turno 2: `cerca_linee_guida` (ok) |
| `03_combinato.json` | combinato (allergia e zuccheri), seconda esecuzione | 504 `tempo_scaduto` | 600,0 s | traccia non restituita con l'errore; dal log di LM Studio: `cerca_prodotto`, `cerca_linee_guida`, 3 × `verifica_allergeni` |
| `05_errore_strumento.json` | `mcp_prodotti` fermo, agente con l'avviso | 200 | 96,9 s | nessuno; frase fissa sugli strumenti non disponibili |
| `05b_linee_guida_giu.json` | `mcp_linee_guida` fermo, agente con l'avviso | 200 | 97,0 s | nessuno; frase fissa sugli strumenti non disponibili |

Durate e strumenti da `casi.log`; valutazioni nel resoconto.

## Altri file

- `casi.log`: registro dell'esecuzione (ora di invio, codice HTTP, durata, chiamate al modello, strumenti, carico del PC, `/salute` prima e dopo i casi con un server fermo) e note di analisi.
- `lms_input.jsonl`: i prompt completi inviati al modello (eventi `llm.prediction.input` del registro di LM Studio, uno per chiamata, scritti alla fine della chiamata). Mostra la cronologia del caso 13 senza `[n]`, l'avviso sui server mancanti nei casi 05 e 05b e il marcatore `<|think|>` (ragionamento attivo) in tutte le chiamate.
- `lmstudio_server_2026-12-12.log`: registro del server di LM Studio (tempi di ogni chiamata, token generati e di ragionamento, chiamate a strumenti, "Client disconnected" del combinato alle 14:11:32).
- `caso.py`, `esegui_13.sh`, `esegui_03.sh`, `esegui_giu.sh`, `mostra.py`: script usati (percorsi della cartella temporanea della sessione).
