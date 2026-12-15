# Contratto: prodotti e allergeni

Formato dei risultati di `cerca_prodotto`, `verifica_allergeni` e `confronta_prodotti`. Motivazioni e alternative scartate: [decisione 0009](../decisioni/0009-formato-strumenti-prodotti.md).

- **Espone:** `mcp_prodotti` (Emanuele Oi).
- **Usano:** `agente` (Emanuele Oi); interfaccia web, pannello degli strumenti (Carlo Giacomini).
- **Modifiche:** si concordano tra le persone coinvolte prima della PR (decisione 0008); chi cambia il contratto aggiorna nello stesso branch questo file e il proprio codice, e apre una Issue per i consumatori che non sono suoi.

## Struttura comune

Ogni strumento restituisce un oggetto JSON con una di queste due forme:

```json
{ "esito": "ok", "dati": { } }
```

```json
{ "esito": "errore", "errore": { "codice": "nessun_prodotto", "messaggio": "Nessun prodotto trovato per 'xyz'", "dettagli": { } } }
```

- `codice` è uno dei codici elencati sotto per ciascuno strumento; il codice non cambia, il `messaggio` (in italiano) può cambiare.
- `dettagli` è facoltativo e dipende dal codice.
- Per tutti gli strumenti: `errore_interno` se il server non riesce a leggere il catalogo o incontra un errore imprevisto.
- I risultati con esito `ok` contengono sempre il campo `avviso` con il testo fisso: "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta."

## Valori non verificabili

Un dato mancante o dubbio non viene mai stimato, convertito o sostituito con 0: vale `null` e il suo nome compare nell'elenco `non_verificabili` del prodotto.

Un valore numerico è dubbio se:

| Regola | Campi |
|---|---|
| è negativo | tutti i valori per 100 g |
| supera 100 g per 100 g | `grassi_g`, `zuccheri_g`, `sale_g`, `proteine_g` |
| supera 900 kcal per 100 g | `energia_kcal` |
| kcal e kJ differiscono di oltre il 10% rispetto alla conversione 1 kcal = 4,184 kJ | `energia_kcal` ed `energia_kj` (entrambi) |

Il Nutri-Score è non verificabile se Open Food Facts lo indica come sconosciuto, non applicabile o non lo riporta.

## `cerca_prodotto`

**Parametri**

| Nome | Tipo | Obbligatorio | Note |
|---|---|---|---|
| `nome` | testo | uno tra `nome` e `codice_a_barre` | cercato nel nome e nella marca, senza distinzione tra maiuscole e minuscole |
| `codice_a_barre` | testo | uno tra `nome` e `codice_a_barre` | corrispondenza esatta; testo per non perdere gli zeri iniziali |
| `categoria` | testo | no | una delle categorie del catalogo |

**Risultato** (al massimo 5 prodotti)

```json
{
  "esito": "ok",
  "dati": {
    "prodotti": [
      {
        "codice_a_barre": "8076809513388",
        "nome": "Biscotti frollini",
        "marca": "Marca",
        "categoria": "biscotti",
        "nutriscore": "d",
        "valori_100g": {
          "energia_kcal": 480,
          "energia_kj": 2010,
          "grassi_g": 22.0,
          "zuccheri_g": null,
          "sale_g": 0.6,
          "proteine_g": 6.5
        },
        "non_verificabili": ["zuccheri_g"]
      }
    ],
    "avviso": "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta."
  }
}
```

- `marca`: la prima marca indicata in Open Food Facts, oppure `null` se non è indicata (anche in `verifica_allergeni`, `confronta_prodotti` e negli `esempi` di `troppe_corrispondenze`).
- `nutriscore`: lettera minuscola da `a` a `e`, oppure `null`.
- `non_verificabili`: nomi dei campi (`nutriscore` o chiavi di `valori_100g`) che valgono `null`; elenco vuoto se tutti i dati sono verificabili.

**Errori**

| Codice | Quando | `dettagli` |
|---|---|---|
| `parametri_non_validi` | né `nome` né `codice_a_barre`, oppure entrambi; categoria inesistente | |
| `nessun_prodotto` | nessun prodotto corrisponde | |
| `troppe_corrispondenze` | più di 5 prodotti corrispondono | `totale` e fino a 5 `esempi` con `codice_a_barre`, `nome`, `marca` |

## `verifica_allergeni`

**Parametri**

| Nome | Tipo | Obbligatorio | Note |
|---|---|---|---|
| `codice_a_barre` | testo | sì | |
| `allergeni` | elenco di testi | sì, almeno uno | come li ha scritti l'utente |

**Allergeni riconosciuti**: i 14 del Regolamento UE 1169/2011, con i sinonimi accettati.

| Categoria | Tag Open Food Facts | Sinonimi accettati |
|---|---|---|
| glutine | `en:gluten` | frumento, grano |
| crostacei | `en:crustaceans` | gamberi |
| uova | `en:eggs` | uovo |
| pesce | `en:fish` | |
| arachidi | `en:peanuts` | noccioline |
| soia | `en:soybeans` | |
| latte | `en:milk` | latticini, proteine del latte |
| frutta a guscio | `en:nuts` | nocciole, mandorle, noci |
| sedano | `en:celery` | |
| senape | `en:mustard` | |
| sesamo | `en:sesame-seeds` | |
| anidride solforosa e solfiti | `en:sulphur-dioxide-and-sulphites` | solfiti |
| lupini | `en:lupin` | |
| molluschi | `en:molluscs` | |

Il confronto ignora maiuscole, minuscole e spazi iniziali e finali. Un nome non presente in tabella (per esempio "lattosio") ha esito `non verificabile` con motivo "allergene non riconosciuto".

**Regola dell'esito**, applicata in quest'ordine per ciascun allergene:

1. il tag compare in `allergens_tags` → `presente`;
2. il tag compare in `traces_tags` → `tracce`;
3. l'elenco ingredienti (`ingredients_text`) è compilato e il tag non compare in nessuno dei due campi → `assente`;
4. in ogni altro caso → `non verificabile`.

**Risultato**

```json
{
  "esito": "ok",
  "dati": {
    "prodotto": { "codice_a_barre": "8076809513388", "nome": "Biscotti frollini", "marca": "Marca" },
    "risultati": [
      {
        "allergene": "nocciole",
        "categoria": "frutta a guscio",
        "esito": "tracce",
        "campo": "traces_tags",
        "motivo": "en:nuts presente tra le tracce dichiarate"
      },
      {
        "allergene": "latte",
        "categoria": "latte",
        "esito": "assente",
        "campo": "allergens_tags, traces_tags, ingredients_text",
        "motivo": "ingredienti compilati, en:milk non presente né tra gli allergeni né tra le tracce"
      },
      {
        "allergene": "lattosio",
        "categoria": null,
        "esito": "non verificabile",
        "campo": null,
        "motivo": "allergene non riconosciuto"
      }
    ],
    "avviso": "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta."
  }
}
```

- `esito`: `presente`, `tracce`, `assente` oppure `non verificabile`.
- `campo`: il campo o i campi del prodotto da cui deriva l'esito; `null` se l'esito non deriva da alcun campo.
- Un risultato per ogni allergene richiesto, nello stesso ordine.
- Se mancano i dati sugli allergeni (ingredienti non compilati e tag assenti), l'esito resta `ok` e ogni allergene risulta `non verificabile` con motivo "ingredienti non compilati".

**Errori**

| Codice | Quando | `dettagli` |
|---|---|---|
| `parametri_non_validi` | codice a barre mancante o elenco di allergeni vuoto | |
| `prodotto_inesistente` | nessun prodotto con quel codice nel catalogo | |

## `confronta_prodotti`

**Parametri**

| Nome | Tipo | Obbligatorio | Note |
|---|---|---|---|
| `codici_a_barre` | elenco di testi | sì | da 2 a 5 codici, senza duplicati |

**Risultato**

```json
{
  "esito": "ok",
  "dati": {
    "prodotti": [
      { "codice_a_barre": "8076809513388", "nome": "Biscotti frollini", "marca": "Marca A" },
      { "codice_a_barre": "8000300123456", "nome": "Biscotti integrali", "marca": "Marca B" }
    ],
    "tabella": [
      { "voce": "nutriscore", "valori": { "8076809513388": "d", "8000300123456": "b" }, "migliore": ["8000300123456"] },
      { "voce": "energia_kcal", "valori": { "8076809513388": 480, "8000300123456": 440 }, "migliore": ["8000300123456"] },
      { "voce": "energia_kj", "valori": { "8076809513388": 2010, "8000300123456": 1841 }, "migliore": ["8000300123456"] },
      { "voce": "grassi_g", "valori": { "8076809513388": 22.0, "8000300123456": 15.0 }, "migliore": ["8000300123456"] },
      { "voce": "zuccheri_g", "valori": { "8076809513388": null, "8000300123456": 18.0 }, "migliore": null },
      { "voce": "sale_g", "valori": { "8076809513388": 0.6, "8000300123456": 0.6 }, "migliore": ["8076809513388", "8000300123456"] },
      { "voce": "proteine_g", "valori": { "8076809513388": 6.5, "8000300123456": 9.0 }, "migliore": null }
    ],
    "non_verificabili": { "8076809513388": ["zuccheri_g"] },
    "avviso": "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta."
  }
}
```

- La tabella ha una riga per il Nutri-Score e una per ciascun valore di `valori_100g`, con le stesse regole sui valori non verificabili di `cerca_prodotto`.
- `migliore`, calcolato dal codice: per il Nutri-Score la lettera più vicina ad `a`; per energia, grassi, zuccheri e sale il valore più basso. È un elenco perché più prodotti possono essere a pari merito.
- `migliore` è `null` per le proteine (nessun criterio di preferenza, per non dare giudizi nutrizionali) e per ogni riga che contiene almeno un valore non verificabile.
- `non_verificabili` riporta solo i prodotti che hanno almeno un campo non verificabile.

**Errori**

| Codice | Quando | `dettagli` |
|---|---|---|
| `parametri_non_validi` | meno di 2 o più di 5 codici, oppure codici duplicati | |
| `prodotto_inesistente` | uno o più codici non sono nel catalogo | `codici_mancanti` |
