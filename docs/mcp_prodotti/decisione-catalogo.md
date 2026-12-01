# Catalogo prodotti: formato, categorie e acquisizione

- **Stato:** accettata
- **Data:** 2026-12-01
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** mcp_prodotti (decisione interna: nessun altro componente legge il catalogo)
- **Riferimenti:** decisione 0004 (catalogo generato una volta e versionato), decisione 0009 e `docs/contratti/prodotti.md` (regole sugli esiti), `consegna.md` 2.3

## Contesto

`consegna.md` (2.3) chiede un catalogo locale di almeno 50 prodotti in 3-4 categorie, generato una sola volta da uno script che rispetti i limiti di Open Food Facts (OFF), con User-Agent personalizzato; gli strumenti non devono mai interrogare l'API dal vivo. La 0004 fissa dove stanno script e dati (`mcp_prodotti/scripts/`, `mcp_prodotti/data/`, versionati). La 0009 vuole che ogni esito citi il campo del prodotto da cui deriva: il catalogo deve quindi conservare i campi originali di OFF.

L'aula condivide lo stesso indirizzo IP: lo script deve fare poche richieste, lente, e poter riprendere senza ripeterle.

Fatti verificati nella documentazione OFF (pagine delle API e schema in `openfoodfacts-server/docs/api/ref/`, 1/12/2026):

- ricerca strutturata `GET /api/v2/search` con filtri sui tag (`categories_tags`, `countries_tags`), ordinamento `sort_by` (tra i valori `popularity_key`, `unique_scans_n`), scelta dei campi con `fields`, paginazione con `page` e `page_size`;
- limiti: 10 ricerche/min e 15 letture di prodotto/min per indirizzo IP; superarli può portare al blocco dell'IP;
- User-Agent richiesto nel formato `NomeApp/versione (contatto)`;
- campi del prodotto: `code`, `product_name` e `product_name_<lingua>`, `brands`, `nutriscore_grade` (a-e), `nutriments.<nutriente>_100g` (kcal per `energy-kcal`, kJ per `energy-kj`), `allergens_tags`, `traces_tags`, `ingredients_text`, `categories_tags`, `countries_tags`, `last_modified_t`;
- dati sotto licenza ODbL (contenuti sotto Database Contents License).

## Alternative considerate

**Formato**
- *SQLite*: interrogazioni SQL, ma file binario: nelle PR non si vedono le differenze e serve uno schema; per meno di 100 prodotti non dà vantaggi.
- *JSON Lines* (un prodotto per riga): diff per riga, ma righe lunghissime e poco leggibili.
- *Un file JSON indentato*: leggibile e revisionabile nelle PR, nessuna dipendenza, caricato in memoria all'avvio. **Scelto.**

**Contenuto**
- *Valori già elaborati nel formato del contratto* (o grezzi più elaborati): meno lavoro nel server, ma due copie che possono divergere e una nuova acquisizione a ogni cambio di regola.
- *Solo campi grezzi OFF, elaborati dal server a ogni richiesta*: una sola fonte di verità; le regole della 0009 stanno nel codice, coperte da test; ogni `campo` citato negli esiti esiste davvero nel file. **Scelto.**

**Selezione dei prodotti**
- *Codici scelti a mano*: massimo controllo, ma circa 60 letture di prodotto e lavoro manuale di scelta.
- *Solo prodotti con dati completi*: risposte più ricche, ma spariscono i casi reali di dato mancante (`non verificabile`), che andrebbero creati a mano.
- *I più diffusi in Italia per categoria, tenendo anche i dati incompleti*: prodotti riconoscibili in presentazione, poche richieste (una ricerca restituisce già tutti i campi), casi `non verificabile` naturali. **Scelto.**

**Categorie**
- *Merendine e yogurt* al posto di cereali e creme: più latte e uova, ma gli yogurt hanno molte varianti e dati spesso incompleti.
- *Solo 3 categorie*: il minimo della consegna, meno varietà nei confronti.
- *Biscotti, cereali da colazione, snack salati, creme spalmabili*: coprono zuccheri, sale e grassi (direttive 5, 6 e 7 delle linee guida), si confrontano bene all'interno della categoria e hanno allergeni vari (glutine, latte, frutta a guscio, tracce). **Scelto.**

## Decisione

1. **Categorie.** Quattro, circa 15 prodotti ciascuna (60 in totale, minimo 50). L'identificatore è il valore del parametro `categoria` di `cerca_prodotto` e del campo `categoria` nei risultati.

   | `categoria` | Tag OFF proposto |
   |---|---|
   | `biscotti` | `en:biscuits` |
   | `cereali_colazione` | `en:breakfast-cereals` |
   | `snack_salati` | `en:salty-snacks` |
   | `creme_spalmabili` | `en:sweet-spreads` |

   I tag delle categorie e quello dell'Italia (`en:italy`) seguono la convenzione dei tag OFF ma non sono mostrati come esempio nella documentazione: lo script li verifica alla prima esecuzione (una categoria che non restituisce prodotti ferma lo script con un errore chiaro, senza altre richieste) e si correggono qui prima di riprovare.

2. **Acquisizione in due fasi**, nello script `mcp_prodotti/scripts/acquisisci_catalogo.py`:
   - **`scarica`** (rete): per ogni categoria una ricerca `GET https://world.openfoodfacts.org/api/v2/search` con il tag della categoria, `countries_tags_en=italy`, `sort_by=popularity_key`, `page_size=30` e `fields` limitato ai campi del punto 3. Se dopo i filtri restano meno di 15 prodotti, chiede la pagina successiva (al massimo 2 pagine per categoria, quindi al massimo 8 ricerche). Ogni risposta è salvata così com'è in `mcp_prodotti/data/grezzi/<categoria>-p<n>.json`.
   - **`costruisci`** (senza rete): legge i file in `grezzi/` e scrive `mcp_prodotti/data/catalogo.json`. È deterministica, si riesegue quando si vuole e si prova con dati finti.
3. **Contenuto di `catalogo.json`.**
   - `meta`: fonte e licenza (ODbL, con attribuzione a Open Food Facts), data dell'acquisizione, User-Agent, parametri di ricerca, numero di prodotti per categoria.
   - `prodotti`: elenco di oggetti con `categoria` (assegnata dallo script) e i soli campi OFF `code`, `product_name`, `product_name_it`, `brands`, `nutriscore_grade`, `nutriments` (solo `energy-kcal_100g`, `energy-kj_100g`, `fat_100g`, `sugars_100g`, `salt_100g`, `proteins_100g`), `allergens_tags`, `traces_tags`, `ingredients_text`, `categories_tags`, `countries_tags`, `last_modified_t`. I campi mancanti in OFF restano assenti o `null`: lo script non li completa né li corregge.
4. **Filtri dello script** (in `costruisci`): si scartano solo i prodotti senza `code` o senza nome (`product_name_it` e `product_name` entrambi vuoti) e i doppioni (un codice già presente in una categoria precedente resta nella prima). I dati incompleti si tengono: diventano `non verificabile` secondo la 0009.
5. **Lettura nel server.** `mcp_prodotti` carica `catalogo.json` all'avvio e applica a ogni richiesta le regole della 0009 (nome mostrato: `product_name_it`, altrimenti `product_name`; marca: la prima di `brands`; plausibilità dei valori; esiti degli allergeni). Se il file manca o non è valido, gli strumenti rispondono `errore_interno` (contratto `prodotti.md`).
6. **Rispetto dei limiti e dell'aula.**
   - User-Agent `AssistenteSpesa/0.1 (progetto didattico)`: nome e versione, senza contatti né dati personali.
   - Una richiesta ogni 7 secondi al massimo (circa 8,5 al minuto, sotto le 10 ricerche/min), con l'attesa scritta nel codice.
   - Su 429 o 5xx: attesa di 60 secondi e al massimo 2 nuovi tentativi, poi lo script si ferma conservando le pagine già salvate.
   - **Ripresa:** una pagina già presente in `grezzi/` non viene richiesta di nuovo.
   - Lo script si esegue **una sola volta, solo con il consenso esplicito del responsabile**, non durante le prove degli altri gruppi e mai in un ciclo. Per sviluppo e test si usano dati finti locali: i test non usano mai la rete.
7. **Versionamento.** `grezzi/` e `catalogo.json` sono versionati (0004): chiunque ricostruisce il catalogo con `costruisci` senza toccare la rete.

## Conseguenze

- **mcp_prodotti:** il catalogo fisso dello scheletro (`catalogo_fisso.py`) viene sostituito dalla lettura di `catalogo.json`; le regole di plausibilità e degli allergeni della 0009 si implementano sui campi grezzi, con test su un piccolo catalogo finto. Il README del componente riporta l'attribuzione ODbL e i comandi `scarica` / `costruisci`.
- **Contratto `prodotti.md`:** nessun cambiamento di formato. I valori validi di `categoria` diventano i quattro identificatori sopra (l'esempio del contratto usa già `biscotti`).
- **Altri componenti:** nessun effetto; il catalogo è nell'immagine di `mcp_prodotti`, senza volumi.
- **Più facile:** cambiare una regola senza riacquisire; rivedere il catalogo nelle PR; rigenerarlo senza rete.
- **Limiti noti:**
  - la popolarità in OFF non coincide con le vendite reali; alcuni prodotti potrebbero non essere più in commercio;
  - i dati sono inseriti da volontari: valori sbagliati ma plausibili non vengono intercettati (resta l'`avviso` sull'etichetta);
  - le categorie OFF sono assegnate dai volontari: un prodotto può finire in una categoria poco adatta (si può escludere a mano in `costruisci` con un elenco di codici scartati, motivato nel README);
  - lo User-Agent senza contatto non segue del tutto il formato richiesto da OFF; con meno di 10 richieste in totale il rischio è trascurabile.
