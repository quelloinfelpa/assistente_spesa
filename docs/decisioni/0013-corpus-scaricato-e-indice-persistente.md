# 0013. Corpus scaricato durante il build e indice persistente

- **Stato:** accettata (2026-12-01, PR #19)
- **Data:** 2026-12-01
- **Proponente:** Michele Molent
- **Componenti coinvolti:** mcp_linee_guida; web (Docker Compose: volume di Qdrant)
- **Sostituisce in parte:** [0004](0004-dati-versionati-e-indicizzazione-automatica.md), solo il punto "i PDF del corpus sono salvati in `mcp_linee_guida/data/`"

## Contesto

La 0004 prevede di versionare i PDF del corpus nel repository. Il repository è pubblico, e i PDF delle Linee guida e del Dossier riportano "Tutti i diritti sono riservati": ripubblicarli nel repository non è opportuno, anche se sono scaricabili gratuitamente dai siti ufficiali.

`consegna.md` (2.2) chiede inoltre di scegliere i capitoli del Dossier scientifico ed elencarli nel README. Il Dossier ha 1557 pagine, troppe da indicizzare per intero con un modello di embedding locale e in gran parte estranee alla scelta di prodotti confezionati.

L'indicizzazione richiede tempo; rifarla a ogni riavvio dei container rallenterebbe le prove e la presentazione.

## Alternative considerate

**Dove stanno i PDF**
- *Versionati nel repository* (0004): nessuna dipendenza dalla rete, ma ripubblica documenti con tutti i diritti riservati.
- *Testo estratto versionato al posto dei PDF*: stesso problema di diritti, in forma diversa.
- *Scaricati dai siti ufficiali da uno script, con controllo dell'impronta SHA-256* (scelta): nel repository ci sono solo indirizzi e impronte; il file scaricato è garantito identico a quello su cui è stato costruito e provato il sistema.

**Quando si scaricano**
- *Durante il build dell'immagine* (scelta): un sito irraggiungibile o un file cambiato fermano il build con un messaggio chiaro, prima che il sistema sia acceso; l'immagine costruita funziona senza rete, come già previsto per il modello di embedding (0004). Costa circa 30 MB in più nell'immagine.
- *Al primo avvio, in un volume*: immagine più leggera, ma un errore di rete compare a sistema acceso e richiede logica di tentativi.
- *A mano, prima di `docker compose up`*: un passo in più, contrario all'avvio con un solo comando (consegna 1.1.8).

Su una macchina pulita la rete serve comunque al primo `docker compose up` (immagini e pacchetti): scaricare i PDF nello stesso momento non aggiunge una dipendenza nuova.

**Quanto del Dossier**
- *Tutto*: 1557 pagine, indicizzazione lunga e risultati diluiti da temi estranei (gravidanza, contaminanti, sorveglianza).
- *Capitoli interi pertinenti*: mancherebbero frequenze di consumo, etichetta e allergeni, che stanno dentro capitoli lunghi (10 e 12).
- *Capitoli interi più sezioni mirate* (scelta): circa 320 pagine, tutte sul tema dell'assistente.

**Persistenza dell'indice**
- *Reindicizzare a ogni avvio*: sempre aggiornato, ma lento a ogni riavvio.
- *Volume Docker e indicizzazione solo se la collezione è vuota* (0004): veloce, ma un indice costruito con impostazioni vecchie resterebbe in uso dopo un cambio di chunking o di modello.
- *Volume Docker più impronta della configurazione* (scelta): si reindicizza solo se la collezione è vuota o se l'impronta registrata è diversa da quella attuale.

## Decisione

1. **Corpus.**
   - *Linee guida per una sana alimentazione, revisione 2018* (CREA): documento completo.
   - *Dossier scientifico, edizione 2018* (CREA), selezione (pagine stampate, che nel PDF coincidono con quelle del file):

   | Parte del Dossier | Pagine | Direttiva |
   |---|---|---|
   | Cap. 4 Più cereali integrali e legumi | 645-706 | `cereali_legumi` |
   | Cap. 6 I grassi alimentari | 759-856 | `grassi` |
   | Cap. 7 Zuccheri ed edulcoranti naturali e sintetici | 857-930 | `zuccheri` |
   | Cap. 8 Sale | 931-978 | `sale` |
   | Cap. 10 §4 Porzioni standard e frequenze di consumo | 1117-1126 | `varieta` |
   | Cap. 12 §7 Allergie e intolleranze alimentari | 1415-1424 | `sicurezza` |
   | Cap. 12 §8 L'etichettatura degli alimenti | 1425-1445 | `sicurezza` |

2. **Scaricamento.** Uno script in `mcp_linee_guida/` scarica i due PDF durante il build dell'immagine e ne verifica l'impronta; se l'impronta non coincide il build fallisce. Indirizzi e impronte stanno in un file di configurazione versionato, insieme agli intervalli di pagine della tabella sopra:

   | Documento | Indirizzi (in ordine di tentativo) | SHA-256 |
   |---|---|---|
   | Linee guida | `https://www.crea.gov.it/documents/59764/0/LINEE-GUIDA+DEFINITIVO+%281%29.pdf/3c13ff3d-74dc-88d7-0985-4678aec18537` | `61eea995b7760191c931ef8cd09b17ad9ea246899861e5d95ae0c27a47760bfd` |
   | Dossier | `https://www.epicentro.iss.it/alimentazione/pdf/Dossier-Scientifico-Linee-Guida-2018.pdf`, poi `https://www.crea.gov.it/documents/59764/0/Dossier+Scientifico+Linee+Guida+2018.pdf` | `bf62cd49776c9d825b7bfd525cce7221133e73e774007a9b5c1d3603b482001d` |

   Lo script usa uno User-Agent che identifica il progetto e scarica ogni file una sola volta per build.

3. **Indice persistente.** I dati di Qdrant stanno in un volume Docker con nome, quindi sopravvivono a riavvii e ricostruzioni dei container. All'avvio `mcp_linee_guida` calcola un'impronta della configurazione dell'indice (impronte dei PDF, intervalli di pagine, parametri di chunking, modello di embedding) e la confronta con quella salvata nella collezione: reindicizza solo se la collezione è vuota o se le impronte differiscono. Durante l'indicizzazione `cerca_linee_guida` risponde `indice_non_pronto` ([contratto di ricerca](../contratti/ricerca.md)).

4. Resta valido il resto della 0004: indicizzazione automatica, comando per rieseguirla a mano documentato nel README, nessuna chiamata esterna mentre il sistema è in uso (a parte LM Studio).

## Conseguenze

- **mcp_linee_guida**: script di scaricamento e file di configurazione del corpus; Dockerfile che li esegue durante il build; logica di confronto dell'impronta all'avvio. Le pagine fuori dagli intervalli non vengono estratte.
- **web (Docker Compose)**: serve un volume con nome per lo spazio dati di Qdrant (`/qdrant/storage`). La richiesta arriva con una Issue al responsabile dopo l'accettazione.
- **README**: elenca il corpus come richiesto da `consegna.md` 2.2 e spiega come forzare la reindicizzazione (per esempio cancellando il volume).
- Limiti noti:
  - se un sito ufficiale cambia o rimuove il file, il build fallisce: per il Dossier c'è un secondo indirizzo, per le Linee guida no (la copia trovata su un altro sito non è più disponibile). In quel caso si aggiorna il file di configurazione con il nuovo indirizzo e, se il file è diverso, con la nuova impronta e una verifica delle pagine;
  - l'immagine di `mcp_linee_guida` contiene i PDF: va bene per un prototipo eseguito in locale, non per una distribuzione pubblica dell'immagine (fuori perimetro).
