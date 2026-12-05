# Grafo dell'agente: piano di implementazione

> **Per chi esegue con un agente:** usare superpowers:subagent-driven-development (consigliato) o superpowers:executing-plans, un task alla volta. I passi usano le caselle (`- [ ]`) per tenere traccia.

**Obiettivo:** sostituire le risposte fisse di `POST /messaggio` con il grafo LangGraph descritto nella specifica, provato senza LM Studio e senza rete.

**Architettura:** un grafo con sette nodi (riassunto, router, rifiuto, agente, strumenti, revisore, limite) costruito a ogni richiesta con modello e strumenti passati dall'esterno. Un registro del turno, fuori dallo stato del grafo, raccoglie la traccia degli strumenti e i passaggi numerati. Dopo il grafo il codice costruisce la risposta del contratto (fonti verificate, frasi fisse, traccia).

**Stack:** Python 3.14, uv, pytest, FastAPI (esistente), `langgraph`, `langchain-openai`, SDK `mcp` 2.x (esistente).

**Specifica:** [`docs/agente/specifica-grafo.md`](specifica-grafo.md). Decisione sul client MCP: [0014](../decisioni/0014-client-mcp-agente-sdk-mcp.md).

## Vincoli globali

- Tutti i comandi si lanciano da `agente/`; in Git Bash prima `export PATH="$HOME/.local/bin:$PATH"; unset VIRTUAL_ENV`.
- `uv run pytest` non usa mai la rete né LM Studio: modello finto, server MCP in memoria.
- Nomi, messaggi, commenti e prompt in italiano. Nomi degli strumenti fissi: `cerca_prodotto`, `verifica_allergeni`, `confronta_prodotti`, `cerca_linee_guida`.
- Formati di `docs/contratti/messaggi.md` invariati: `Risposta`, `Fonte`, `ChiamataStrumento` di `agente/src/agente/modelli.py` non cambiano.
- Valori predefiniti: `MAX_ITERAZIONI=6`, `MAX_RIMANDI=1`, `SOGLIA_RIASSUNTO=8`, `MESSAGGI_RECENTI=4`, `TEMPO_MASSIMO=240` (secondi; portato a 480 dopo le misure del Task 9, vedi `specifica-grafo.md`), `AGENTE_FINTO=0`; temperatura 0; timeout `tools/list` 2 s.
- Codici di `esito`: `nessun_prodotto` e `nessun_risultato` → `vuoto`; server che non risponde → `errore` con `strumento_non_disponibile` e `risultato` `null`.
- **Il Task 7 (client MCP) si esegue solo dopo l'accettazione della decisione 0014.** Gli altri task non dipendono dalla 0014.
- Commit in Conventional Commits con ambito `agente`, sul branch `feature/agente-grafo` nato da `dev` dopo l'unione della PR di specifica e piano.

## Attenzione in revisione

Casi che la specifica implica ma che nessun gruppo di test copre di per sé; ognuno ha il suo test nel task indicato.

1. **Il modello risponde con testo vuoto** dopo gli strumenti (succede con modelli piccoli): l'utente deve ricevere una frase esplicita, non una risposta vuota. → Task 6.
2. **Lo stesso passaggio citato più volte** (`[1] ... [1, 2]`): compare una volta sola in `fonti`. → Task 3.
3. **Uno strumento restituisce un JSON malformato** (non oggetto, senza `esito`): la traccia registra `errore` / `errore_interno` e il ciclo continua. → Task 4.
4. **Il modello chiama uno strumento inesistente:** nessuna eccezione, il modello riceve l'errore e il ciclo prosegue entro il limite. → Task 5.
5. **Cronologia esattamente alla soglia:** con 8 messaggi nessun riassunto, con 9 sì. → Task 5.

---

### Task 1: dipendenze e impostazioni

**File:**
- Modifica: `agente/pyproject.toml`, `agente/uv.lock` (con `uv add`)
- Modifica: `agente/src/agente/config.py`
- Test: `agente/tests/test_config.py`

**Interfacce:**
- Produce: `Impostazioni` con i campi nuovi `max_iterazioni: int`, `max_rimandi: int`, `soglia_riassunto: int`, `messaggi_recenti: int`, `tempo_massimo: float`, `agente_finto: bool`; `leggi_impostazioni()` li legge da `MAX_ITERAZIONI`, `MAX_RIMANDI`, `SOGLIA_RIASSUNTO`, `MESSAGGI_RECENTI`, `TEMPO_MASSIMO`, `AGENTE_FINTO`.

- [x] **Passo 1: aggiungere le dipendenze**

Run: `uv add "langgraph>=1.2" "langchain-openai>=1.8"`
Atteso: `uv.lock` aggiornato, nessun conflitto (in particolare `mcp>=2.3.0` resta).

- [x] **Passo 2: scrivere i test**

```python
def test_valori_predefiniti(monkeypatch):
    for nome in ["MAX_ITERAZIONI", "MAX_RIMANDI", "SOGLIA_RIASSUNTO", "MESSAGGI_RECENTI", "TEMPO_MASSIMO", "AGENTE_FINTO"]:
        monkeypatch.delenv(nome, raising=False)
    i = leggi_impostazioni()
    assert (i.max_iterazioni, i.max_rimandi, i.soglia_riassunto, i.messaggi_recenti) == (6, 1, 8, 4)
    assert i.tempo_massimo == 240.0 and i.agente_finto is False

def test_valori_da_ambiente(monkeypatch):
    monkeypatch.setenv("MAX_ITERAZIONI", "3"); monkeypatch.setenv("AGENTE_FINTO", "1"); monkeypatch.setenv("TEMPO_MASSIMO", "12.5")
    i = leggi_impostazioni()
    assert i.max_iterazioni == 3 and i.agente_finto is True and i.tempo_massimo == 12.5

@pytest.mark.parametrize("nome,valore", [("MAX_ITERAZIONI", "0"), ("MAX_ITERAZIONI", "tre"), ("MESSAGGI_RECENTI", "0"), ("MAX_RIMANDI", "-1"), ("TEMPO_MASSIMO", "0")])
def test_valori_non_validi(monkeypatch, nome, valore):
    monkeypatch.setenv(nome, valore)
    with pytest.raises(ValueError, match=nome):
        leggi_impostazioni()
```

- [x] **Passo 3: verificare che falliscano** — `uv run pytest tests/test_config.py -v` → FAIL (`AttributeError` sui campi nuovi).

- [x] **Passo 4: implementare** in `config.py`: `MAX_RIMANDI` ammette 0, gli altri interi devono essere ≥ 1, `TEMPO_MASSIMO` > 0; `AGENTE_FINTO` vero solo per `"1"`. Il messaggio di `ValueError` nomina la variabile. Commento accanto a ogni predefinito con il motivo (specifica, punto 7).

- [x] **Passo 5: verificare** — `uv run pytest -v` → tutti PASS (compresi i 29 test esistenti).

- [x] **Passo 6: commit** — `feat(agente): dipendenze LangGraph e impostazioni del grafo`

---

### Task 2: modello finto per i test

**File:**
- Crea: `agente/tests/finti.py`
- Test: `agente/tests/test_finti.py`

**Interfacce:**
- Produce: `FintoModello(risposte: list)`, sottoclasse di `BaseChatModel`. Ogni chiamata consuma la prossima voce di `risposte`:
  - `ainvoke(messaggi)` e `bind_tools(strumenti).ainvoke(messaggi)` si aspettano un `AIMessage` (eventualmente con `tool_calls`);
  - `with_structured_output(schema, **kw).ainvoke(messaggi)` si aspetta un `dict` (validato con `schema.model_validate`, quindi un `dict` non valido solleva `ValidationError`);
  - una voce che è un'eccezione viene sollevata.
  - Attributi: `chiamate: list[tuple[str, list[BaseMessage]]]` con tipo `"testo"`, `"strumenti"` o `"strutturata"`; `strumenti_collegati: list[str]` (nomi passati a `bind_tools`); `ritardo: float = 0` (secondi di `asyncio.sleep` prima di rispondere).
- Produce: `chiamata(nome: str, argomenti: dict, id: str = "c1") -> AIMessage` (messaggio con una `tool_call`).

- [x] **Passo 1: test** — `test_consuma_le_risposte_in_ordine` (testo, poi strutturata, poi eccezione), `test_registra_tipo_e_messaggi`, `test_bind_tools_registra_i_nomi`, `test_dict_non_valido_solleva_validation_error`, `test_risposte_esaurite_solleva_assertion_error`.
- [x] **Passo 2: FAIL** — `uv run pytest tests/test_finti.py -v`.
- [x] **Passo 3: implementare** `FintoModello` (`_generate` per il testo; `bind_tools` restituisce un oggetto che segna il tipo `"strumenti"`; `with_structured_output` restituisce un `RunnableLambda` asincrono).
- [x] **Passo 4: PASS** — `uv run pytest tests/test_finti.py -v`.
- [x] **Passo 5: commit** — `test(agente): modello finto con risposte preparate`

---

### Task 3: registro del turno e fonti

**File:**
- Crea: `agente/src/agente/registro.py`, `agente/src/agente/fonti.py`
- Test: `agente/tests/test_fonti.py`

**Interfacce:**
- Produce in `registro.py`:
  ```python
  @dataclass
  class Registro:
      traccia: list[ChiamataStrumento] = field(default_factory=list)
      passaggi: dict[int, dict] = field(default_factory=dict)      # numero -> passaggio di cerca_linee_guida
      numeri_per_id: dict[str, int] = field(default_factory=dict)  # id del passaggio -> numero
      server_non_disponibili: list[str] = field(default_factory=list)
  ```
- Produce in `fonti.py`:
  - `numera_passaggi(registro: Registro, risultato: dict) -> dict`: copia di un risultato `ok` di `cerca_linee_guida` con `numero` aggiunto a ogni passaggio; numeri da 1, stesso `id` → stesso numero; aggiorna il registro.
  - `applica_citazioni(testo: str, registro: Registro) -> tuple[str, list[Fonte], list[int]]`: testo ripulito, fonti in ordine di numero, citazioni scartate in ordine di apparizione senza doppioni.
  - `LUNGHEZZA_ESTRATTO = 200`.

- [x] **Passo 1: test**

```python
def test_numera_da_1_e_riusa_il_numero_per_lo_stesso_id(): ...
    # due ricerche: [A, B] poi [B, C] -> A=1, B=2, C=3; il secondo risultato ha B con numero 2
def test_citazione_valida_diventa_fonte_con_i_campi_del_passaggio(): ...
    # Fonte(numero=1, documento=..., direttiva=<titolo_direttiva>, sezione=..., pagina=..., url=..., estratto=...)
def test_citazione_inesistente_tolta_e_scartata():
    # "Limita gli zuccheri [9]." -> "Limita gli zuccheri.", scartate == [9]
def test_citazione_multipla_tiene_solo_i_numeri_validi():
    # "Testo [1, 9, 2]." -> "Testo [1, 2].", scartate == [9]
def test_stesso_passaggio_citato_piu_volte_compare_una_volta():
    # "[1] ... [1, 2]" -> fonti numeri [1, 2], testo invariato
def test_estratto_tagliato_a_parola_intera_con_puntini():
    # testo di 300 caratteri -> len(estratto) <= 201, termina con "…", non spezza una parola
def test_estratto_corto_resta_intero(): ...
def test_direttiva_null_resta_null(): ...
def test_testo_senza_citazioni_invariato(): ...
```

- [x] **Passo 2: FAIL** — `uv run pytest tests/test_fonti.py -v`.
- [x] **Passo 3: implementare.** Citazioni con l'espressione `(\s*)\[(\d+(?:\s*,\s*\d+)*)\]`: se restano numeri validi si sostituisce con lo spazio originale più `[n, m]`; se non ne resta nessuno si toglie anche lo spazio che precede.
- [x] **Passo 4: PASS.**
- [x] **Passo 5: commit** — `feat(agente): registro del turno e verifica delle citazioni`

---

### Task 4: involucro degli strumenti

**File:**
- Crea: `agente/src/agente/strumenti.py`
- Test: `agente/tests/test_involucro.py`

**Interfacce:**
- Consuma: `Registro`, `numera_passaggi` (Task 3).
- Produce in `strumenti.py`:
  - `class ServerNonDisponibile(Exception)`.
  - `Chiamata = Callable[[dict[str, Any]], Awaitable[Any]]`: esegue lo strumento e restituisce il JSON già decodificato; solleva `ServerNonDisponibile` se il server non risponde.
  - `esito_e_codice(risultato: Any) -> tuple[Literal["ok", "vuoto", "errore"], str | None]`.
  - `avvolgi(nome: str, descrizione: str, schema: dict[str, Any], chiama: Chiamata, registro: Registro) -> StructuredTool`.
  - `STRUMENTI_PRODOTTI = frozenset({"cerca_prodotto", "verifica_allergeni", "confronta_prodotti"})`.

- [x] **Passo 1: test**

```python
@pytest.mark.parametrize("risultato,atteso", [
    ({"esito": "ok", "dati": {}}, ("ok", None)),
    ({"esito": "errore", "errore": {"codice": "nessun_prodotto", "messaggio": "x"}}, ("vuoto", "nessun_prodotto")),
    ({"esito": "errore", "errore": {"codice": "nessun_risultato", "messaggio": "x"}}, ("vuoto", "nessun_risultato")),
    ({"esito": "errore", "errore": {"codice": "troppe_corrispondenze", "messaggio": "x"}}, ("errore", "troppe_corrispondenze")),
    ({"esito": "errore", "errore": {"codice": "indice_non_pronto", "messaggio": "x"}}, ("errore", "indice_non_pronto")),
    (None, ("errore", "strumento_non_disponibile")),
    (["non", "un", "oggetto"], ("errore", "errore_interno")),
    ({"dati": {}}, ("errore", "errore_interno")),
])
def test_esito_e_codice(risultato, atteso): ...

async def test_registra_nome_argomenti_esito_durata_e_risultato(): ...
    # strumento con schema JSON {"type":"object","properties":{"nome":{"type":"string"}},"required":["nome"]}
    # await strumento.ainvoke({"nome": "frollini"}) -> traccia[0] con argomenti {"nome": "frollini"}, durata_ms >= 0
async def test_server_non_disponibile_restituisce_errore_al_modello_e_risultato_null():
    # chiama solleva ServerNonDisponibile -> json del testo restituito ha errore.codice "strumento_non_disponibile"; traccia risultato None
async def test_cerca_linee_guida_passa_al_modello_i_passaggi_numerati_ma_traccia_originale(): ...
async def test_json_malformato_non_interrompe(): ...  # chiama restituisce "testo" -> traccia esito "errore", codice "errore_interno"
def test_schema_json_arriva_al_formato_openai():
    # convert_to_openai_tool(avvolgi(...))["function"]["parameters"] == schema  (verifica della 0014)
```

- [x] **Passo 2: FAIL** — `uv run pytest tests/test_involucro.py -v`.
- [x] **Passo 3: implementare `avvolgi`.** `StructuredTool(name=..., description=..., args_schema=schema, coroutine=esegui)`; `esegui(**argomenti)` misura con `time.perf_counter()`, intercetta `ServerNonDisponibile`, registra in `registro.traccia`, numera i passaggi solo per `cerca_linee_guida` con esito `ok`, restituisce `json.dumps(..., ensure_ascii=False)`. Al modello, per il server mancante: `{"esito": "errore", "errore": {"codice": "strumento_non_disponibile", "messaggio": "Il server dello strumento non risponde: dichiaralo all'utente senza inventare il dato."}}`. Se `StructuredTool` non accetta lo schema `dict`, convertirlo in un modello Pydantic con `pydantic.create_model` (limite noto della 0014).
- [x] **Passo 4: PASS.**
- [x] **Passo 5: commit** — `feat(agente): involucro degli strumenti con traccia e numerazione`

---

### Task 5: grafo, nodi e prompt

**File:**
- Crea: `agente/src/agente/stato.py`, `agente/src/agente/nodi.py`, `agente/src/agente/grafo.py`
- Crea: `agente/src/agente/prompt/riassunto.md`, `router.md`, `rifiuto.md`, `agente.md`, `revisore.md`
- Modifica: `agente/pyproject.toml` (i `.md` di `prompt/` inclusi nel pacchetto, se `uv_build` non li include già: verificare con `uv build`)
- Test: `agente/tests/test_grafo.py`

**Interfacce:**
- Consuma: `Registro` (Task 3), `Impostazioni` (Task 1), `FintoModello`, `chiamata` (Task 2), `avvolgi` (Task 4, per gli strumenti finti dei test).
- Produce in `stato.py`: `Stato(TypedDict, total=False)` con `cronologia: list[BaseMessage]`, `domanda: str`, `messaggi: Annotated[list[BaseMessage], add_messages]`, `ambito: str`, `motivo_ambito: str`, `iterazioni: int`, `rimandi: int`, `motivo_revisione: str`, `risposta: str`, `limite_raggiunto: bool`.
- Produce in `nodi.py`: `Instradamento(BaseModel)` (`ambito: Literal["in_ambito", "fuori_ambito"]`, `motivo: str`), `Revisione(BaseModel)` (`esito: Literal["coerente", "non_coerente"]`, `motivo: str`), `chiedi_strutturato(modello, schema, messaggi) -> BaseModel | None` (restituisce `None` solo per `OutputParserException`, `ValidationError`, `ValueError`; ogni altra eccezione, in particolare quelle di `openai`, risale), `leggi_prompt(nome: str) -> str`.
- Produce in `grafo.py`: `costruisci_grafo(modello: BaseChatModel, strumenti: list[BaseTool], impostazioni: Impostazioni, registro: Registro) -> CompiledStateGraph`; `limite_ricorsione(impostazioni) -> int` = `4 * (max_iterazioni + max_rimandi) + 10`.

Comportamento dei nodi e degli archi: specifica, punti 1 e 2. Dettagli che il piano fissa:
- `riassunto`: se `len(cronologia) > soglia_riassunto`, una chiamata `ainvoke` con il prompt `riassunto.md` e i messaggi vecchi come testo (`Utente: ...` / `Assistente: ...`); `messaggi` = `[SystemMessage("Riassunto della conversazione precedente: " + testo)]` + ultimi `messaggi_recenti` + `HumanMessage(domanda)`. Sotto la soglia: cronologia + domanda, senza chiamate. Ogni nodo che chiama il modello unisce il riassunto al proprio prompt: al modello arriva **un solo** messaggio di sistema (prompt del nodo, poi il riassunto), perché i template di chat tipo Gemma possono rifiutare due messaggi di sistema.
- Una chiamata a uno strumento inesistente arriva al modello come errore del `ToolNode` ma non entra nella traccia per l'interfaccia (servirebbe un codice nuovo in `messaggi.md`).
- `agente`: `modello.bind_tools(strumenti).ainvoke([SystemMessage(prompt), *messaggi])`; il prompt è `agente.md` più, se ci sono, la nota `Strumenti non disponibili in questo turno: <descrizioni>.` e la nota `Il revisore ha segnalato un problema nella risposta precedente: <motivo>. Correggi la risposta.`; incrementa `iterazioni`.
- `strumenti`: `ToolNode(strumenti)`.
- `revisore`: un `HumanMessage` con domanda, contenuto dei `ToolMessage` del turno e risposta proposta; `with_structured_output(Revisione, method="json_schema")` tramite `chiedi_strutturato`.
- `rifiuto`: `ainvoke` con `rifiuto.md` più `Motivo indicato dal router: <motivo>`; scrive `risposta`.
- `limite`: scrive `risposta` con il testo fisso della specifica, punto 1:
  `Non sono riuscito a completare la richiesta entro il numero massimo di passaggi ({max_iterazioni}). Strumenti usati: {nome (esito), ...}. Prova a riformularla o a dividerla in domande più semplici.` (con `Nessuno strumento usato.` se la traccia è vuota) e `limite_raggiunto=True`.
- Descrizioni dei server per la nota: `mcp_prodotti` → `ricerca e verifica dei prodotti`, `mcp_linee_guida` → `ricerca nelle linee guida`.
- Contenuto dei prompt: specifica, punto 4 (agente) e tabella dei nodi (router, rifiuto, revisore, riassunto).

- [x] **Passo 1: test di instradamento e riassunto**

```python
async def test_fuori_ambito_va_al_rifiuto_senza_strumenti(): ...
    # risposte: [riassunto non chiamato] {"ambito":"fuori_ambito","motivo":"medico"}, AIMessage("Non posso...")
    # stato["risposta"] == "Non posso...", tipi delle chiamate == ["strutturata", "testo"], registro.traccia == []
async def test_uscita_non_valida_del_router_va_all_agente(): ...  # {"ambito": "boh"}
async def test_cronologia_alla_soglia_nessun_riassunto(): ...     # 8 messaggi: prima chiamata è "strutturata" (router)
async def test_oltre_la_soglia_riassunto_e_ultimi_messaggi_intatti(): ...
    # 9 messaggi: prima chiamata "testo" (riassunto); messaggi passati al router = SystemMessage(riassunto) + ultimi 4 + domanda
```

- [x] **Passo 2: test del ciclo e del limite**

```python
async def test_si_ferma_quando_il_modello_non_chiede_strumenti(): ...
async def test_esegue_lo_strumento_e_torna_all_agente(): ...      # traccia con 1 chiamata, iterazioni == 2
async def test_piu_strumenti_nello_stesso_passo_contano_una_iterazione(): ...
async def test_al_limite_nodo_limite_con_traccia_conservata():
    # MAX_ITERAZIONI=2, il modello chiede sempre strumenti -> limite_raggiunto, "numero massimo di passaggi (2)" in risposta,
    # nessuna chiamata "strutturata" dopo l'ultima chiamata "strumenti" (revisore saltato), traccia con le chiamate fatte
async def test_strumento_inesistente_non_interrompe_il_ciclo(): ...
async def test_nota_server_non_disponibili_nel_prompt_dell_agente(): ...
```

- [x] **Passo 3: test del revisore**

```python
async def test_non_coerente_rimanda_una_volta_con_il_motivo_poi_passa():
    # revisore: non_coerente "manca la citazione", poi non_coerente di nuovo -> finisce comunque; il prompt della
    # seconda chiamata all'agente contiene "manca la citazione"; stato["rimandi"] == 1
async def test_uscita_non_valida_del_revisore_vale_coerente(): ...
async def test_le_chiamate_dopo_il_rimando_contano_nel_limite(): ...
    # MAX_ITERAZIONI=1: non_coerente non rimanda perché iterazioni == MAX
async def test_errore_di_connessione_del_modello_risale(): ...   # openai.APIConnectionError non viene inghiottito da chiedi_strutturato
```

- [x] **Passo 4: FAIL** — `uv run pytest tests/test_grafo.py -v`.
- [x] **Passo 5: implementare** `stato.py`, `nodi.py`, `grafo.py` e i cinque prompt.
- [x] **Passo 6: PASS** — `uv run pytest -v`.
- [x] **Passo 7: commit** — `feat(agente): grafo LangGraph con riassunto, router, revisore e limite`

---

### Task 6: servizio e costruzione della risposta

**File:**
- Crea: `agente/src/agente/servizio.py`
- Test: `agente/tests/test_servizio.py`

**Interfacce:**
- Consuma: `costruisci_grafo`, `limite_ricorsione` (Task 5), `Registro`, `applica_citazioni` (Task 3), `STRUMENTI_PRODOTTI` (Task 4).
- Produce:
  - `Caricatore = Callable[[Registro], Awaitable[list[BaseTool]]]`: carica gli strumenti del turno e annota nel registro i server mancanti.
  - `async def rispondi(richiesta: Richiesta, *, modello: BaseChatModel, caricatore: Caricatore, impostazioni: Impostazioni) -> Risposta`.
  - Costanti: `AVVISO_ETICHETTA = "Verifica sempre l'etichetta: i dati Open Food Facts sono inseriti da volontari."`; `RISPOSTA_VUOTA = "Non sono riuscito a formulare una risposta. Riprova, magari riformulando la domanda."`; frase sui server: `"_Strumenti non disponibili in questo momento: {descrizioni}. La risposta non ne tiene conto._"`.

Ordine: registro → `caricatore(registro)` → grafo → `asyncio.timeout(tempo_massimo)` attorno a `ainvoke(..., config={"recursion_limit": limite_ricorsione(...)})` → testo (`risposta` dello stato, altrimenti contenuto dell'ultimo `AIMessage`; se vuoto, `RISPOSTA_VUOTA`) → `applica_citazioni` → frase sui server (solo se `iterazioni > 0`) → avviso sull'etichetta (se in traccia c'è uno strumento di `STRUMENTI_PRODOTTI` e `"etichetta"` non è nel testo, senza distinguere maiuscole) → `Risposta`. Errori: `openai.APIConnectionError` e `openai.NotFoundError` → `modello_non_raggiungibile()`; `TimeoutError` → `tempo_scaduto()`; il resto risale (500 da `app.py`).

- [x] **Passo 1: test**

```python
async def test_risposta_completa_con_fonti_traccia_e_citazioni_scartate(): ...
    # cerca_linee_guida finto con 2 passaggi; il modello cita [1] e [7] -> fonti [1], citazioni_scartate [7]
async def test_avviso_etichetta_aggiunto_una_volta_solo_dopo_strumenti_prodotti(): ...
    # con verifica_allergeni: una volta in fondo; se il testo contiene già "etichetta": nessuna aggiunta; con solo cerca_linee_guida: nessuna
async def test_frase_server_non_disponibili_non_aggiunta_al_rifiuto(): ...
async def test_frase_server_non_disponibili_dopo_l_agente(): ...
async def test_limite_raggiunto_nella_risposta(): ...
async def test_testo_vuoto_diventa_risposta_esplicita(): ...
async def test_modello_irraggiungibile_diventa_503(): ...   # ErroreAgente con stato_http 503, codice "modello_non_raggiungibile"
async def test_tempo_scaduto_diventa_504(): ...             # FintoModello(ritardo=1), tempo_massimo=0.05
async def test_cronologia_convertita_in_messaggi(): ...     # utente -> HumanMessage, assistente -> AIMessage, in ordine
```

- [x] **Passo 2: FAIL** — `uv run pytest tests/test_servizio.py -v`.
- [x] **Passo 3: implementare** `servizio.py`.
- [x] **Passo 4: PASS** — `uv run pytest -v`.
- [x] **Passo 5: commit** — `feat(agente): costruzione della risposta del contratto dopo il grafo`

---

### Task 7: client MCP con l'SDK `mcp` 2.x (dopo l'accettazione della 0014)

**File:**
- Modifica: `agente/src/agente/strumenti.py`
- Test: `agente/tests/test_client_mcp.py`

**Interfacce:**
- Consuma: `avvolgi`, `ServerNonDisponibile` (Task 4), `Registro` (Task 3).
- Produce: `async def carica_strumenti(server: dict[str, Any], registro: Registro, timeout_s: float = 2.0) -> list[BaseTool]` (`server`: nome → URL o istanza `MCPServer` per i test, nell'ordine `mcp_prodotti`, `mcp_linee_guida`); `TIMEOUT_CHIAMATA_S = 30.0`.

Caricamento in parallelo con un gruppo di task `anyio`; per ogni server `anyio.fail_after(timeout_s)` attorno a `Client(server).list_tools()`; in caso di qualunque eccezione il nome va in `registro.server_non_disponibili` (in ordine di `server`, non di completamento). Ogni strumento diventa `avvolgi(tool.name, tool.description or "", tool.input_schema, chiama, registro)`; `chiama` apre un `Client` per chiamata (i server sono senza sessione), usa `anyio.fail_after(TIMEOUT_CHIAMATA_S)`, decodifica il JSON dal primo contenuto testuale di `call_tool` e trasforma ogni eccezione di connessione o di timeout in `ServerNonDisponibile`; un testo non JSON viene restituito così com'è (l'involucro lo registra come `errore_interno`).

- [x] **Passo 1: test** con due `MCPServer` in memoria (`cerca_prodotto` che restituisce il JSON d'esempio di `prodotti.md`; `cerca_linee_guida` con due passaggi):
  - `test_carica_gli_strumenti_di_entrambi_i_server_con_nome_descrizione_e_schema`;
  - `test_chiamata_passa_dal_server_e_finisce_nella_traccia`;
  - `test_server_che_non_risponde_va_in_server_non_disponibili` (URL `http://127.0.0.1:9/mcp`, `timeout_s=0.5`): gli strumenti dell'altro server ci sono;
  - `test_server_che_cade_durante_la_chiamata_da_strumento_non_disponibile`: strumento costruito con lo schema di un server in memoria e chiamata verso `http://127.0.0.1:9/mcp`.
- [x] **Passo 2: FAIL** — `uv run pytest tests/test_client_mcp.py -v`.
- [x] **Passo 3: implementare** `carica_strumenti`.
- [x] **Passo 4: PASS** — `uv run pytest -v`.
- [x] **Passo 5: commit** — `feat(agente): client MCP con l'SDK mcp 2.x (0014)`

---

### Task 8: integrazione nell'API, `AGENTE_FINTO`, documentazione

**File:**
- Modifica: `agente/src/agente/app.py`, `agente/src/agente/risposte_fisse.py` (solo la docstring: non più "sparirà", ora dietro `AGENTE_FINTO`)
- Modifica: `agente/tests/test_messaggio.py` (fixture `autouse` con `AGENTE_FINTO=1`)
- Crea: `agente/tests/test_api_grafo.py`
- Modifica: `agente/README.md`, `docs/agente/appunti-presentazione.md`

**Interfacce:**
- Consuma: `rispondi`, `Caricatore` (Task 6), `carica_strumenti` (Task 7).
- Produce in `app.py`: `crea_modello(impostazioni: Impostazioni) -> BaseChatModel` = `ChatOpenAI(base_url=lmstudio_url, api_key="lm-studio", model=modello, temperature=0, timeout=tempo_massimo, max_retries=0)`; `crea_caricatore(impostazioni: Impostazioni) -> Caricatore`. `POST /messaggio` usa `risposte_fisse.rispondi` se `agente_finto`, altrimenti `servizio.rispondi`.

- [x] **Passo 1: test** in `test_api_grafo.py`, con `monkeypatch` su `agente.app.crea_modello` (modello finto) e `agente.app.crea_caricatore` (server in memoria):
  - `test_post_messaggio_da_capo_a_fondo` (200, campi del contratto, fonti e traccia);
  - `test_modello_irraggiungibile_503_nel_formato_del_contratto`;
  - `test_agente_finto_usa_le_risposte_fisse` (`AGENTE_FINTO=1`, parola chiave `#limite` → `limite_raggiunto` true).
- [x] **Passo 2: FAIL** — `uv run pytest tests/test_api_grafo.py -v`.
- [x] **Passo 3: implementare** l'integrazione in `app.py` e la fixture in `test_messaggio.py`.
- [x] **Passo 4: PASS** — `uv run pytest -v`; `docker build -t agente .` riuscito (immagine con LangGraph su `python:3.14-slim`, limite noto della 0010).
- [x] **Passo 5: documentazione.** README di `agente/`: grafo (schema della specifica), tabella delle variabili nuove con il motivo dei predefiniti, `AGENTE_FINTO`, struttura dei file. Appunti per la presentazione: domande probabili su grafo, limite di iterazioni, revisore e client MCP; limite noto sui tempi.
- [x] **Passo 6: commit** — `feat(agente): POST /messaggio con il grafo, risposte fisse dietro AGENTE_FINTO`

---

### Task 9: prova con LM Studio e passaggi verso gli altri

Non automatizzato: richiede LM Studio acceso con `google/gemma-4-e4b` e il server `mcp_prodotti` dello scheletro (`uv run mcp-prodotti` in `mcp_prodotti/`).

> **Esito (5/12).** Task 1-8 uniti con la PR #36. Task 9: misure del 2/12 in `docs/agente/casi-di-prova.md`; correzioni che ne sono derivate (citazioni di 1-3 cifre, `TEMPO_MASSIMO` 480 s) unite con la PR #38. Il passo 4 è stato fatto con `.env.example` e `docker-compose.yml` nella PR #39 (che chiude la #18) invece che con un commento; per il passo 5, "Stack e indirizzi" di `CLAUDE.md` riporta già il client con l'SDK `mcp` 2.x (PR #35) e le variabili del grafo sono documentate nel README di `agente/` e in `.env.example`.

- [x] **Passo 1: avvio** — in `agente/`: `LMSTUDIO_URL=http://localhost:1234/v1 MCP_PRODOTTI_URL=http://localhost:8001/mcp MCP_LINEE_GUIDA_URL=http://localhost:8002/mcp uv run agente`.
- [x] **Passo 2: uscite strutturate** — una domanda fuori ambito ("Che tempo fa a Roma?") e una in ambito: nel log nessun avviso di uscita non valida di router e revisore. Se Gemma non rispetta lo schema, passare in `chiedi_strutturato` alla lettura del JSON dal testo (specifica, punto 6) con un test che lo copra.
- [x] **Passo 3: misure** — per i casi fuori ambito, prodotto (scheletro di `mcp_prodotti`), linee guida non disponibili (server spento → frase fissa): tempo totale e numero di chiamate al modello, annotati in `docs/agente/appunti-presentazione.md` ("Limiti noti").
- [x] **Passo 4: passaggi verso Carlo** — commento sulla Issue #18 (o Issue nuova assegnata a `Giacooo`): variabili nuove per `.env.example`, `AGENTE_FINTO=1` per provare l'interfaccia senza LM Studio, `TEMPO_MASSIMO` misurato e timeout dell'interfaccia da tenere più lungo.
- [x] **Passo 5: `CLAUDE.md`** — sezione "Stack e indirizzi" (variabili dell'agente, niente `langchain-mcp-adapters`) in una PR `docs/…` separata, che richiede l'approvazione di uno degli altri due.
