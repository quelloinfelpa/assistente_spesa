# 0012. Formato di `cerca_linee_guida`

- **Stato:** accettata (2026-12-01, PR #16)
- **Data:** 2026-12-01
- **Proponente:** Michele Molent
- **Componenti coinvolti:** mcp_linee_guida, agente, web (pannello degli strumenti)

## Contesto

`consegna.md` (2.4) fissa i parametri di `cerca_linee_guida` (`query`, `direttiva` facoltativa come filtro, `k`), i campi minimi del risultato (testo, direttiva, sezione, pagina, punteggio) e l'errore "nessun risultato pertinente". Chiede inoltre che le fonti citate riportino documento e sezione e compaiano tra i risultati della ricerca (1.1.5), con un collegamento ove disponibile (3.1.5), e che il formato sia concordato all'avvio (1.3).

Restavano aperti: come l'agente indica la direttiva da filtrare, la struttura del risultato e degli errori (Issue #9), i campi in più che servono alle fonti di [`messaggi.md`](../contratti/messaggi.md), i limiti di `k`.

Il corpus contiene due documenti: le Linee guida 2018 e una selezione del Dossier scientifico. Il Dossier ha 13 capitoli, uno per direttiva, ma li numera in un ordine diverso dalle Linee guida (per esempio il capitolo 2 del Dossier corrisponde alla direttiva 10).

## Alternative considerate

**Valore del filtro `direttiva`**
- *Numero della direttiva* (1-13): semplice, ma per il modello è un numero senza significato, e la numerazione del Dossier è diversa da quella delle Linee guida.
- *Titolo in testo libero, confrontato in modo tollerante*: naturale da scrivere per il modello, ma un abbinamento sbagliato filtra in silenzio la direttiva sbagliata.
- *Identificatore fisso e breve* (scelta, per esempio `zuccheri`): filtro esatto sul payload di Qdrant, leggibile dal modello; un valore sbagliato produce un errore con l'elenco di quelli validi.

**Campo `direttiva` del passaggio**
- *Titolo completo*: pronto per la citazione, ma diverso dal valore che il filtro accetta.
- *Identificatore più `titolo_direttiva`* (scelta): il modello può rifare la ricerca filtrata copiando un valore già visto; il titolo serve alla citazione.

**Struttura del risultato e degli errori**
- *Elenco semplice di passaggi, errore nativo MCP*: più corto, ma diverso dagli strumenti dei prodotti.
- *Struttura comune `esito` / `dati` / `errore` della [0009](0009-formato-strumenti-prodotti.md)* (scelta, proposta nella Issue #9): l'agente e il pannello degli strumenti leggono tutti gli strumenti allo stesso modo.

**Nessun risultato pertinente**
- *Esito `ok` con elenco vuoto*: un caso in meno, ma l'agente deve riconoscere l'elenco vuoto da solo.
- *Errore `nessun_risultato`* (scelta): il caso è esplicito e diventa `esito` `vuoto` nella traccia di `messaggi.md`, già previsto da quel contratto.

**Limite di `k`**
- *Libero*: un modello locale con contesto limitato verrebbe riempito di testo.
- *Da 1 a 10, predefinito 5* (scelta): abbastanza passaggi per una risposta con fonti, senza esaurire il contesto.

## Decisione

Il formato completo è nel contratto [`docs/contratti/ricerca.md`](../contratti/ricerca.md), richiamato dal README. In sintesi:

1. `cerca_linee_guida` usa la struttura comune `esito` / `dati` / `errore` della 0009; i passaggi stanno in `dati.passaggi`.
2. Il parametro `direttiva` accetta uno di 13 identificatori fissi; i capitoli del Dossier portano l'identificatore della direttiva che approfondiscono.
3. Ogni passaggio ha `id`, `testo`, `documento`, `direttiva` (identificatore), `titolo_direttiva`, `sezione`, `pagina`, `punteggio`, `url`.
4. `k` va da 1 a 10, predefinito 5; restituiti solo i passaggi sopra la soglia di pertinenza, quindi possono essere meno di `k`.
5. Codici di errore: `parametri_non_validi`, `direttiva_inesistente`, `nessun_risultato`, `indice_non_pronto`, `errore_interno`.
6. Il server ascolta in streamable HTTP su `/mcp`, porta 8002, come richiesto dalla [0010](0010-stack-agente-e-mcp-prodotti.md).

## Conseguenze

- **mcp_linee_guida**: ogni frammento indicizzato porta nel payload documento, direttiva, sezione e pagina; la soglia di pertinenza e il modello di embedding si scelgono nella specifica del componente (`docs/mcp_linee_guida/`) e non cambiano il formato.
- **agente**: nelle fonti di `messaggi.md` usa `titolo_direttiva` come `direttiva` e l'inizio di `testo` come `estratto`; con `nessun_risultato` dichiara l'assenza di evidenze. Il campo `id` permette di non numerare due volte lo stesso passaggio.
- **web**: nessun cambiamento oltre a quanto già previsto da `messaggi.md`; i campi provvisori delle fonti diventano definitivi.
- Limiti noti: il `punteggio` dipende dal modello di embedding e non è confrontabile tra versioni dell'indice; l'elenco delle direttive è fisso e segue le Linee guida 2018.
