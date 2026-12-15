# Catalogo prodotti: acquisizione dall'export Parquet di Open Food Facts

- **Stato:** accettata (2026-12-04)
- **Data:** 2026-12-04
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** mcp_prodotti (decisione interna)
- **Sostituisce:** i punti 2 (acquisizione), 4 (filtri) e 6 (limiti) della [decisione sul catalogo](decisione-catalogo.md). Formato, categorie, contenuto e versionamento (punti 1, 3, 5, 7) restano validi.

## Contesto

Dal 2/12 Open Food Facts (OFF) risponde **503 a tutte le ricerche degli utenti anonimi**: sia `/api/v2/search` sia `/cgi/search.pl`, con una pagina che invita a registrarsi o a scaricare i dati. La lettura dei singoli prodotti funziona ancora, ma la v3 non ha la ricerca. La documentazione OFF chiede di usare gli export per più di qualche centinaio di prodotti, e la consegna (2.3) cita espressamente le "esportazioni dei dati".

OFF pubblica su Hugging Face un export ufficiale in Parquet (`openfoodfacts/product-database`): libero, senza accesso, licenza ODbL, aggiornato ogni giorno. Fatti verificati il 4/12 leggendo solo i metadati:

- `food.parquet`: 7,1 GB, 4,83 milioni di prodotti, 4.831 blocchi da circa 1.000 righe;
- ci sono `code`, `brands`, `nutriscore_grade`, `allergens_tags`, `traces_tags`, `categories_tags`, `countries_tags`, `last_modified_t`, `popularity_key`;
- `product_name` e `ingredients_text` sono elenchi di `{lang, text}`; `nutriments` è un elenco di `{name, 100g, unit, …}`, con `100g` in virgola mobile a 32 bit;
- leggendo solo le colonne necessarie: circa 110 MB per scegliere i prodotti e circa 13 MB per i loro dati.

## Alternative considerate

- *Account OFF per le ricerche:* script quasi invariato, ma credenziali personali da proteggere, e la documentazione non garantisce che l'accesso sblocchi le ricerche.
- *Elenco fisso di codici + lettura v3:* funziona oggi, ma i codici sarebbero scritti a mano (alcuni sbagliati), il criterio diventerebbe "scelti da noi" e servirebbero ~100 richieste a OFF dall'IP dell'aula.
- *Export completo CSV/JSONL:* fonte ufficiale, ma diversi GB da scaricare per tenerne 80 prodotti.
- *Export Parquet letto con DuckDB:* nessuna richiesta a OFF; stesso criterio di popolarità; circa 120 MB di traffico verso Hugging Face; in cambio va convertita la forma di tre colonne. **Scelto.**

## Decisione

1. **Fonte fissata.** `scarica` legge una volta dall'API di Hugging Face il commit corrente del dataset e da quel momento usa solo `…/product-database/resolve/<commit>/food.parquet`. Il commit va in `grezzi/acquisizione.json`: una ripresa usa lo stesso, e chiunque può rileggere esattamente gli stessi dati.
2. **Stesso criterio di prima.** Valgono le quattro categorie con i loro tag (punto 1 della decisione sul catalogo) e il filtro `countries_tags` contenente `en:italy`. L'ordine è `popularity_key` decrescente e, a parità, `code` crescente, così il risultato è deterministico.
3. **`scarica` in due passi** (DuckDB via HTTP, nessuna richiesta a OFF):
   - **passo 1:** legge `code`, `categories_tags`, `countries_tags` e `popularity_key` e salva i primi **30 candidati** per categoria in `grezzi/candidati.json`. Sono 30 per avere margine sui prodotti senza nome, come la vecchia pagina da 30;
   - **passo 2:** per ogni categoria legge le colonne del punto 3 della decisione sul catalogo, solo per i suoi candidati, con le sole lingue `main` e `it` di nomi e ingredienti e i soli sei nutrienti del punto 4, e salva le righe **nella forma del Parquet** in `grezzi/<categoria>.json`;
   - **ripresa:** un file già presente in `grezzi/` non viene riletto;
   - **errori:** su un errore di rete aspetta 60 s e ritenta al massimo 2 volte, poi si ferma conservando i file già salvati. Una categoria senza prodotti ferma lo script con un errore chiaro, come prima.
4. **`costruisci` (senza rete) riporta le righe nella forma dell'API**, così `catalogo.json` e il server non cambiano:
   - `product_name`: testo con `lang` = `main` → `product_name`; testo con `lang` = `it` → `product_name_it`;
   - `ingredients_text`: testo `main` → `ingredients_text`;
   - `nutriments`: per `energy-kcal`, `energy-kj`, `fat`, `sugars`, `salt`, `proteins` il valore `100g` → `nutriments.<nome>_100g`. `100g` è il campo `<nome>_100g` dell'API, già normalizzato da OFF (g; kcal e kJ per l'energia) qualunque sia `unit`. `unit` e `value` sono l'unità e il valore come inseriti dal volontario, spesso per porzione, e non si usano. Verificato il 4/12 sulle prime 5.000 righe: sale con `unit` = `mg`, `value` 1340 → `100g` 1,34. Il valore si scrive con le cifre significative di un numero a 32 bit (7): 1,340000033 diventa 1,34. È solo una questione di rappresentazione, non una stima;
   - **nessun valore convertito, stimato o completato:** un nutriente assente o con `100g` nullo resta assente (quindi `non verificabile` per la 0009). I valori non plausibili li scartano le regole del server, come per l'API.
   - gli altri campi restano come sono. Filtri invariati: si scartano i prodotti senza codice o senza nome e i doppioni (resta la prima categoria), e si tengono i primi 20 per categoria;
   - `meta` riporta, al posto dei parametri di ricerca, la fonte (dataset, commit, file) e i parametri di selezione.
5. **Dipendenza.** `duckdb` va nel gruppo `dev` di `pyproject.toml`: è usato solo dallo script e dai test, e l'immagine (`uv sync --no-dev`) non lo contiene.
6. **Rete e aula.** Nessuna richiesta a OFF. Verso Hugging Face circa 120 MB una sola volta. Lo script si esegue **solo con il consenso esplicito del responsabile**, e i test usano un piccolo Parquet finto creato in locale, mai la rete.

## Conseguenze

- **mcp_prodotti:** in `scripts/acquisisci_catalogo.py` cambiano `scarica` (riscritta, la modalità con le ricerche viene tolta e resta nella storia di git) e la lettura dei grezzi in `costruisci`; `test_acquisizione.py` va riscritto. Server e regole non cambiano. Il Dockerfile copia `data/` nell'immagine. Il README aggiorna i comandi.
- **Contratto `prodotti.md`:** nessun cambiamento.
- **Limiti noti** (in aggiunta a quelli della decisione sul catalogo, che restano):
  - l'export è una "versione semplificata" del dump giornaliero: alcuni campi potrebbero differire dall'API, e la conversione del punto 4 lo dichiara;
  - si dipende da Hugging Face e dalla forma attuale delle colonne, che la scheda dichiara provvisoria ("for now"). Il commit fissato garantisce la riproducibilità, ma un nuovo export potrebbe richiedere di adattare `costruisci`;
  - il primo passo legge circa 110 MB su 4.831 blocchi, quindi richiede qualche minuto.
- **Decisione sul catalogo:** cambia solo la riga di stato, con il rimando a questa.

## Esito delle prove (4-5/12)

Il catalogo è stato acquisito il 5/12 (esito finale in fondo, "Ripresa del passo 2"). Fatti verificati durante le prove, da cui dipende se questa strada resta valida:

- **Limite di Hugging Face su `/resolve/`:** al massimo 3.000 richieste ogni 5 minuti per IP da anonimi, 5.000 con un token (intestazioni `RateLimit-Policy`). DuckDB legge il Parquet con migliaia di richieste a pezzi: il primo `scarica` ha ricevuto 429 nel passo 1. Lo script ora chiede `/resolve/` una sola volta e legge dall'indirizzo firmato del CDN (`risolvi_cdn`).
- **Il CDN accetta letture a pezzi:** `HEAD` 200 con `accept-ranges: bytes` e `content-length` (7.757.660.979 byte); `Range` di 1 KB → 206 con i primi byte `PAR1`.
- **DuckDB legge molto più del previsto:** con l'indirizzo del CDN il passo 1 ha occupato 3,2 GB di memoria in circa 15 minuti senza finire, ed è stato interrotto. Ipotesi da verificare: DuckDB unisce le letture vicine e, con blocchi da circa 1,5 MB, legge quasi tutto il file invece delle sole quattro colonne (circa 110 MB). Da provare con `disable_parquet_prefetching` su pochi blocchi e un tetto ai byte ricevuti.
- **Dataset Viewer (`/filter`) scartato salvo conferma:** la documentazione ammette in `where` solo confronti e `AND`/`OR`/`NOT` (nessuna funzione sulle liste documentata) e sopra i 5 GB indicizza solo i primi 5 GB; il file sembra ordinato per codice, quindi i codici italiani (80-83) cadrebbero probabilmente nella parte esclusa.

Se nessuna verifica regge, la strada di riserva è l'elenco fisso di codici con la lettura v3 dei singoli prodotti, da registrare con una nuova decisione che sostituisca questa.

### Prove del 5/12

Misure dal log HTTP di DuckDB 2.0.1 (somma dei `content-length` delle risposte), con un processo di sorveglianza che ferma tutto oltre un tetto di byte e di memoria. Nessuna richiesta a Open Food Facts.

- **I metadati di `food.parquet` sono 103 MiB** (footer di 108.473.858 byte, letto con una richiesta da 8 byte). Ogni connessione DuckDB li scarica prima di qualunque lettura: la stima di partenza (110 + 13 MB) non li contava.
- **Prova su `beauty.parquet`** (stesso dataset e stesso CDN, 70 MB, 80 blocchi), lettura delle quattro colonne del passo 1 (1,46 MiB secondo i metadati):
  - impostazioni predefinite: oltre 50 MiB in 4 secondi, interrotta dal tetto. DuckDB unisce le letture vicine e le allarga ai blocchi della sua cache dei file remoti;
  - con `disable_parquet_prefetching = true`, `enable_external_file_cache = false`, `parquet_metadata_cache = true`, `memory_limit = '1GB'`: 1,1 MiB di metadati + 0,64 MiB di colonne, 962 richieste, meno di 100 MiB di memoria. Impostazioni portate nello script (`IMPOSTAZIONI_DUCKDB`), con una sola connessione per tutta l'esecuzione di `scarica`.
- **Passo 1 su `food.parquet` riuscito:** 345 s, circa 70.000 richieste al CDN senza errori, 209,5 MiB ricevuti (103 di metadati + circa 107 di colonne, in linea con la stima), memoria massima 1,2 GB. `grezzi/candidati.json`: 30 candidati per ciascuna delle quattro categorie, quindi i tag delle categorie e di `en:italy` sono corretti.
- **Passo 2 interrotto:** con `WHERE code IN (...)` DuckDB non ha saltato blocchi e leggeva tutte le colonne chieste di tutto il file. Fermato a mano dopo 92 MiB per la sola prima categoria (301,3 MiB in totale), sotto il tetto di 400 MiB ma già oltre il budget concordato (circa 250 MB). Una prova locale (Parquet di 200 blocchi servito da un server HTTP su 127.0.0.1) conferma il comportamento: con `code IN` di 30 codici DuckDB salta i blocchi solo se il file è ordinato per codice (1,2 MB letti su 3,9), altrimenti legge quasi tutto il file (4,7 MB su 4,7); con un filtro su `file_row_number` salta sempre i blocchi senza le righe chieste (5 righe con 20 richieste, 0,2 MB).
- **Correzione nello script:** il passo 1 salva la posizione di ogni candidato (`file_row_number`, colonna virtuale senza costo) e il passo 2 legge per posizione. Per i candidati già salvati senza posizione, la ripresa fa una lettura della sola colonna `code` per tutte le categorie. Costo previsto della ripresa: 103 MiB di metadati + la colonna `code` (dimensione non misurata) + al massimo 120 blocchi per il passo 2.

### Ripresa del passo 2 (5/12, con il consenso del responsabile)

- **Esito:** riuscita. 183,7 MiB ricevuti in circa 160 s, 26.689 richieste al CDN, nessuna risposta diversa da 200/206, memoria massima 1,1 GB (tetti: 400 MiB e 2 GB). Composizione: 103 MiB di metadati, poi le posizioni dei 119 codici candidati distinti (un prodotto è candidato sia tra i biscotti sia tra i cereali) dalla sola colonna `code`, poi circa 12 MiB per categoria di righe. Prima che il passo 2 iniziasse si era a 136,5 MiB.
- **Traffico totale verso Hugging Face il 5/12:** circa 540 MiB (passo 1 e passo 2 interrotto 301,3; ripresa 183,7; prove su `beauty.parquet` e `petfood.parquet` circa 55). Più di quanto previsto da questa decisione (circa 120 MB): la differenza viene dai metadati da 103 MiB, letti a ogni esecuzione, e dal passo 2 interrotto. Un `scarica` da zero con lo script attuale dovrebbe costare circa 260 MiB.
- **Catalogo (`costruisci`):** 80 prodotti, 20 per categoria. Su 80 prodotti, 3 valori risultano `non verificabili`: 2 Nutri-Score (un miele e una confettura) e 1 `energia_kcal` (Baiocchi al pistacchio: 5.054 kcal per 100 g, oltre il limite di 900). 1 prodotto non ha marca e 3 non hanno l'elenco ingredienti. Esiti di `verifica_allergeni` per glutine, latte e frutta a guscio su tutto il catalogo: 117 `presente`, 45 `tracce`, 69 `assente`, 9 `non verificabile`.
- **Da controllare a mano:** `popularity_key` è globale, quindi tra i più popolari venduti in Italia ci sono molti prodotti con codice francese, tedesco o britannico e nomi non in italiano (per esempio "cruesly mélange de noix", "Pâte à tartiner Nutella", "Confiture de fraise"). In `brands` compaiono anche ragioni sociali o testi in altre lingue (per esempio "Mondelez Schweiz GmbH"). Lo script non corregge nulla: eventuali esclusioni vanno motivate nel README.
