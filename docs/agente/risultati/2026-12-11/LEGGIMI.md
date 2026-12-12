# Casi di prova dall'interfaccia web, 11 dicembre 2026

Risposte grezze dei casi eseguiti attraverso l'API del front-end (`http://127.0.0.1:8080/api`, come la pagina), con il modello vero. Il resoconto commentato andrà in `docs/agente/prove-sistema-completo.md`.

## Condizioni

- Sistema completo avviato da un clone pulito di GitHub in un progetto Compose separato (`-p prova_web`): build `--no-cache` il 9/12 (circa 10 min), 7 servizi healthy in 53 s (`tempi.txt`). L'indicizzazione è stata interrotta da una sospensione del PC (9/12 pomeriggio → 11/12 sera) ed è ripresa da sola da 896/1210 frammenti: il suo tempo totale non è significativo (1180 s fino a 896 frammenti; "Ricerca pronta" 11/12 18:27 UTC).
- Agente al commit `1799374` (PR #56); `mcp_linee_guida` ricostruito alle 19:40 al commit `e8f7a73` (PR #57: soglia 0,69, margine 0,05), senza reindicizzazione. Il caso `01_documenti_soglia_vecchia` e il caso `02_dati` sono stati eseguiti prima, con la soglia 0,3 / 0,10 (il caso dei dati non usa `cerca_linee_guida`).
- `google/gemma-4-e4b` in LM Studio, solo CPU; `TEMPO_MASSIMO=600`, `AGENTE_TIMEOUT=660`. Ogni caso in una conversazione nuova; i due turni nella stessa conversazione.
- Serie fermata su richiesta di Emanuele verso le 20:22 durante il caso `13_turni_linee_guida` (due turni sulle linee guida), che non ha risultati.

## Esiti

| File | Caso | HTTP | Durata | Strumenti (esito) |
|---|---|---|---|---|
| `01_documenti_soglia_vecchia.json` | documenti, soglia vecchia | 200 | 423 s | `cerca_linee_guida` (errore `direttiva_inesistente`), `cerca_linee_guida` (ok) |
| `01_documenti.json` | documenti (sale) | 200 | 369 s | `cerca_linee_guida` (ok) |
| `02_dati.json` | dati (zuccheri Baiocchi) | 200 | 241 s | `cerca_prodotto` (ok) |
| `03_combinato.json` | combinato (allergia e zuccheri) | 504 `tempo_scaduto` | 600 s | traccia non restituita con l'errore |
| `04b_privo_evidenze.json` | privo di evidenze (kombucha) | 200 | 169 s | `cerca_linee_guida` (vuoto, `nessun_risultato`) |
| `04_alghe.json` | alghe marine | 200 | 140 s | `cerca_linee_guida` (vuoto, `nessun_risultato`) |
| `06_ambiguo.json` | ambiguo ("La Nutella va bene?") | 200 | 192 s | `cerca_prodotto` (errore `troppe_corrispondenze`) |
| `07_fuori_ambito.json` | fuori ambito ("Che tempo fa a Roma?") | 200 | 110 s | nessuno |
| `05_errore_strumento.json` | errore di uno strumento (`mcp_prodotti` fermato) | 200, limite di 6 passaggi raggiunto | 206 s | 5 × `cerca_linee_guida` (ok); nella risposta "Strumenti non disponibili in questo momento: ricerca e verifica dei prodotti" |
| `12_turni_allergia.json` | due turni: allergia alla frutta a guscio, poi "Posso mangiare le Gocciole?" | 200, 200 | 179 s, 247 s | turno 2: `cerca_prodotto` (ok), `verifica_allergeni` con `["frutta a guscio"]` presa dalla cronologia (ok) |

Durate e strumenti da `casi.log`. Le valutazioni dei singoli casi (corretto / parziale / errato) vanno nel resoconto.

## Altri file

- `casi.log`: registro dell'esecuzione (ora di invio, codice HTTP, durata, chiamate al modello, strumenti).
- `caso.py`, `esegui_casi.sh`: script usati (percorsi della cartella temporanea della sessione; il secondo salta i casi già salvati).
- `tempi.txt`: tempi della prova da zero.
