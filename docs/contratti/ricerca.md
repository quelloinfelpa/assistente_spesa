# Contratto: ricerca nelle linee guida

Formato di `cerca_linee_guida`. Motivazioni e alternative scartate: [decisione 0012](../decisioni/0012-formato-ricerca-linee-guida.md).

- **Espone:** `mcp_linee_guida` (Michele Molent).
- **Usano:** `agente` (Emanuele Oi), che ricava dai passaggi le fonti di [`messaggi.md`](messaggi.md); interfaccia web, pannello degli strumenti (Carlo Giacomini).
- **Modifiche:** si concordano tra le persone coinvolte prima della PR (decisione 0008); chi cambia il contratto aggiorna nello stesso branch questo file e il proprio codice, e apre una Issue per i consumatori che non sono suoi.

## Indirizzo

Server MCP con trasporto streamable HTTP (decisione 0010), endpoint `/mcp`, porta **8002**. Da un altro container: `http://mcp_linee_guida:8002/mcp`, dove `mcp_linee_guida` è il nome del servizio in Docker Compose.

## Struttura comune

La stessa di [`prodotti.md`](prodotti.md): ogni chiamata restituisce un oggetto JSON con una di queste due forme.

```json
{ "esito": "ok", "dati": { } }
```

```json
{ "esito": "errore", "errore": { "codice": "nessun_risultato", "messaggio": "Nessun passaggio pertinente per 'xyz'", "dettagli": { } } }
```

- `codice` è uno di quelli elencati sotto e non cambia; il `messaggio` (in italiano) può cambiare.
- `dettagli` è facoltativo e dipende dal codice.

## Corpus

| `documento` | Contenuto |
|---|---|
| `Linee guida per una sana alimentazione (CREA, 2018)` | il documento completo, 13 direttive |
| `Linee guida per una sana alimentazione - Dossier scientifico (CREA, 2018)` | capitoli e sezioni selezionati, elencati nel README di `mcp_linee_guida` |

Ogni capitolo del Dossier approfondisce una direttiva e porta il suo stesso identificatore: il filtro per direttiva restituisce passaggi di entrambi i documenti.

## Direttive

L'identificatore è il valore accettato dal parametro `direttiva` e restituito nel campo `direttiva` di ogni passaggio. Il titolo è quello delle Linee guida 2018. La numerazione è quella delle Linee guida (il Dossier ordina i capitoli in modo diverso: per questo il filtro usa gli identificatori). Il numero, come testo (`"7"`), è accettato come sinonimo dell'identificatore (Issue #44).

| Identificatore | N. | Titolo (`titolo_direttiva`) |
|---|---|---|
| `peso` | 1 | Controlla il peso e mantieniti sempre attivo |
| `frutta_verdura` | 2 | Più frutta e verdura |
| `cereali_legumi` | 3 | Più cereali integrali e legumi |
| `acqua` | 4 | Bevi ogni giorno acqua in abbondanza |
| `grassi` | 5 | Grassi: scegli quali e limita la quantità |
| `zuccheri` | 6 | Zuccheri, dolci e bevande zuccherate: meno è meglio |
| `sale` | 7 | Il sale? Meno è meglio |
| `alcol` | 8 | Bevande alcoliche: il meno possibile |
| `varieta` | 9 | Varia la tua alimentazione: come e perché |
| `consigli_speciali` | 10 | Consigli speciali per... |
| `diete_integratori` | 11 | Attenti alle diete e all'uso degli integratori senza basi scientifiche |
| `sicurezza` | 12 | La sicurezza degli alimenti dipende anche da te |
| `sostenibilita` | 13 | Sostenibilità delle diete: tutti possiamo contribuire |

I passaggi delle parti introduttive delle Linee guida (presentazione, introduzione, premesse ai gruppi di direttive) hanno `direttiva` `null`: si trovano solo con ricerche senza filtro.

## `cerca_linee_guida`

**Parametri**

| Nome | Tipo | Obbligatorio | Note |
|---|---|---|---|
| `query` | testo | sì | domanda o argomento in linguaggio naturale; non vuoto, al massimo 500 caratteri |
| `direttiva` | testo | no | uno degli identificatori della tabella sopra (nello schema MCP sono elencati in un `enum`), oppure il suo numero come testo; senza filtro se assente |
| `k` | intero | no | numero massimo di passaggi, da 1 a 10; predefinito 5 |

**Risultato**

```json
{
  "esito": "ok",
  "dati": {
    "direttiva": "zuccheri",
    "passaggi": [
      {
        "id": "lg-p0187-02",
        "testo": "Limita il consumo di zuccheri semplici...",
        "documento": "Linee guida per una sana alimentazione (CREA, 2018)",
        "direttiva": "zuccheri",
        "titolo_direttiva": "Zuccheri, dolci e bevande zuccherate: meno è meglio",
        "sezione": "Come comportarsi",
        "pagina": 187,
        "punteggio": 0.71,
        "url": "https://www.crea.gov.it/documents/59764/0/LINEE-GUIDA+DEFINITIVO+%281%29.pdf/3c13ff3d-74dc-88d7-0985-4678aec18537#page=189"
      }
    ]
  }
}
```

Nell'esempio testo, sezione, pagina e punteggio sono inventati e servono solo a mostrare il formato.

| Campo | Tipo | Note |
|---|---|---|
| `dati.direttiva` | testo o `null` | il filtro applicato, sempre come identificatore (anche se è arrivato il numero) |
| `dati.passaggi` | elenco | da 1 a `k` passaggi, in ordine di punteggio decrescente; solo quelli che superano la soglia di pertinenza (quindi possono essere meno di `k`) |
| `id` | testo | identificatore stabile del passaggio: lo stesso passaggio ha lo stesso `id` in chiamate diverse, così l'agente può riconoscere i doppioni |
| `testo` | testo | il testo completo del passaggio |
| `documento` | testo | uno dei due valori della tabella "Corpus" |
| `direttiva` | testo o `null` | identificatore della direttiva |
| `titolo_direttiva` | testo o `null` | titolo della direttiva; è il valore da usare come `direttiva` nelle fonti di `messaggi.md` |
| `sezione` | testo | titolo del paragrafo che contiene il passaggio, come scritto nel documento |
| `pagina` | intero | numero stampato sulla pagina in cui inizia il passaggio |
| `punteggio` | numero | pertinenza rispetto alla `query`, più alto è meglio; serve a ordinare e a mostrare la traccia, non va confrontato con soglie fuori dal server |
| `url` | testo o `null` | collegamento al PDF pubblico, aperto alla pagina del passaggio quando possibile |

**Errori**

| Codice | Quando | `dettagli` |
|---|---|---|
| `parametri_non_validi` | `query` vuota o troppo lunga, `k` fuori intervallo | |
| `direttiva_inesistente` | `direttiva` non è uno degli identificatori | `direttive_valide`: elenco degli identificatori |
| `nessun_risultato` | nessun passaggio supera la soglia di pertinenza | `direttiva` (il filtro applicato, o `null`) e `miglior_punteggio` (o `null` se l'indice non ha restituito nulla) |
| `indice_non_pronto` | l'indicizzazione del primo avvio non è ancora finita | |
| `errore_interno` | database vettoriale non raggiungibile o errore imprevisto | |

Per la traccia di [`messaggi.md`](messaggi.md): `nessun_risultato` dà `esito` `vuoto`; tutti gli altri codici danno `esito` `errore`.

## Corrispondenza con le fonti di `messaggi.md`

Le fonti citate nella risposta vengono solo da `dati.passaggi` dello stesso turno (vincolo di `messaggi.md`).

| Campo della fonte | Campo del passaggio |
|---|---|
| `documento` | `documento` |
| `direttiva` | `titolo_direttiva` |
| `sezione` | `sezione` |
| `pagina` | `pagina` |
| `url` | `url` |
| `estratto` | inizio di `testo` |

Con `nessun_risultato` l'agente dichiara che i documenti non contengono l'informazione e non risponde con conoscenza propria (consegna 1.1.6).
