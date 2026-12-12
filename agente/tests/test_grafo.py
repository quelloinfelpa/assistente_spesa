"""Grafo dell'agente: instradamento, riassunto, ciclo con gli strumenti, limite, revisore.

Tutto con il modello finto (risposte preparate, consumate in ordine) e strumenti finti avvolti
dall'involucro vero: niente LM Studio, niente rete. Specifica: docs/agente/specifica-grafo.md, punti 1 e 2.
"""

from dataclasses import replace

import httpx
import openai
import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from agente.config import Impostazioni
from agente.grafo import costruisci_grafo, limite_ricorsione
from agente.nodi import leggi_prompt
from agente.registro import Registro
from agente.strumenti import avvolgi
from finti import FintoModello, chiamata

pytestmark = pytest.mark.anyio

IMPOSTAZIONI = Impostazioni(
    lmstudio_url="http://lmstudio.finto/v1",
    modello="finto",
    mcp_prodotti_url="http://prodotti.finto/mcp",
    mcp_linee_guida_url="http://linee-guida.finto/mcp",
    host="127.0.0.1",
    port=8000,
    max_iterazioni=6,
    max_rimandi=1,
    soglia_riassunto=8,
    messaggi_recenti=4,
    tempo_massimo=600.0,
    agente_finto=False,
)

SCHEMA_NOME = {"type": "object", "properties": {"nome": {"type": "string"}}, "required": ["nome"]}
OK_PRODOTTO = {"esito": "ok", "dati": {"prodotti": [{"codice_a_barre": "123", "nome": "Biscotti"}]}}

IN_AMBITO = {"ambito": "in_ambito", "motivo": "spesa"}
COERENTE = {"esito": "coerente", "motivo": "ok"}


def strumento(registro, nome="cerca_prodotto", risultato=OK_PRODOTTO):
    async def chiama(argomenti):
        return risultato

    return avvolgi(nome, f"Strumento finto {nome}.", SCHEMA_NOME, chiama, registro)


async def esegui(risposte, *, cronologia=(), domanda="Com'è la Nutella?", impostazioni=IMPOSTAZIONI,
                 registro=None, nomi_strumenti=("cerca_prodotto",)):
    """Costruisce il grafo con il modello finto ed esegue un turno; restituisce stato, modello, registro."""
    registro = registro or Registro()
    modello = FintoModello(risposte)
    strumenti = [strumento(registro, nome) for nome in nomi_strumenti]
    grafo = costruisci_grafo(modello, strumenti, impostazioni, registro)
    stato = await grafo.ainvoke(
        {"cronologia": list(cronologia), "domanda": domanda},
        config={"recursion_limit": limite_ricorsione(impostazioni)},
    )
    return stato, modello, registro


def tipi(modello):
    return [tipo for tipo, _ in modello.chiamate]


def prompt_di_sistema(messaggi):
    assert isinstance(messaggi[0], SystemMessage), "il primo messaggio di ogni chiamata è il prompt di sistema"
    return messaggi[0].content


def contenuti(messaggi):
    """Tipo e contenuto: add_messages assegna un id ai messaggi, quindi non si confrontano gli oggetti."""
    return [(type(m).__name__, m.content) for m in messaggi]


def cronologia_di(n):
    """n messaggi alternati utente/assistente, numerati per riconoscerli."""
    return [HumanMessage(f"utente {i}") if i % 2 == 0 else AIMessage(f"assistente {i}") for i in range(n)]


# --- Instradamento e riassunto ---------------------------------------------------------------

async def test_fuori_ambito_va_al_rifiuto_senza_strumenti():
    stato, modello, registro = await esegui([
        {"ambito": "fuori_ambito", "motivo": "richiesta medica"},
        AIMessage("Non posso dare indicazioni mediche: rivolgiti al medico."),
    ], domanda="Che dieta devo seguire per il diabete?")

    assert tipi(modello) == ["strutturata", "testo"]
    assert stato["ambito"] == "fuori_ambito"
    assert stato["risposta"] == "Non posso dare indicazioni mediche: rivolgiti al medico."
    assert "Motivo indicato dal router: richiesta medica" in prompt_di_sistema(modello.chiamate[1][1])
    assert registro.traccia == []


async def test_uscita_non_valida_del_router_va_all_agente():
    stato, modello, _ = await esegui([{"ambito": "boh"}, AIMessage("Risposta."), COERENTE])

    assert tipi(modello) == ["strutturata", "strumenti", "strutturata"]
    assert stato["ambito"] == "in_ambito"


async def test_cronologia_alla_soglia_nessun_riassunto():
    cronologia = cronologia_di(8)
    _, modello, _ = await esegui([IN_AMBITO, AIMessage("Risposta."), COERENTE], cronologia=cronologia)

    assert tipi(modello)[0] == "strutturata"  # la prima chiamata è il router, non il riassunto
    messaggi_router = modello.chiamate[0][1]
    assert contenuti(messaggi_router[1:]) == contenuti([*cronologia, HumanMessage("Com'è la Nutella?")])


async def test_oltre_la_soglia_riassunto_e_ultimi_messaggi_intatti():
    cronologia = cronologia_di(9)
    _, modello, _ = await esegui(
        [AIMessage("L'utente è allergico alle arachidi."), IN_AMBITO, AIMessage("Risposta."), COERENTE],
        cronologia=cronologia,
    )

    assert tipi(modello) == ["testo", "strutturata", "strumenti", "strutturata"]
    # Il riassunto riceve i messaggi vecchi come testo.
    testo_vecchi = modello.chiamate[0][1][-1].content
    assert "Utente: utente 0" in testo_vecchi
    assert "Utente: utente 4" in testo_vecchi and "assistente 5" not in testo_vecchi
    # Il router riceve un solo messaggio di sistema (prompt + riassunto), poi gli ultimi 4 intatti e la domanda.
    messaggi_router = modello.chiamate[1][1]
    sistema = prompt_di_sistema(messaggi_router)
    assert "Riassunto della conversazione precedente: L'utente è allergico alle arachidi." in sistema
    assert contenuti(messaggi_router[1:]) == contenuti([*cronologia[-4:], HumanMessage("Com'è la Nutella?")])


# --- Ciclo agente ⇄ strumenti e limite ---------------------------------------------------------

async def test_si_ferma_quando_il_modello_non_chiede_strumenti():
    stato, modello, registro = await esegui([IN_AMBITO, AIMessage("Risposta diretta."), COERENTE])

    assert tipi(modello) == ["strutturata", "strumenti", "strutturata"]
    assert stato["iterazioni"] == 1
    assert stato["messaggi"][-1].content == "Risposta diretta."
    assert not stato.get("limite_raggiunto")
    assert registro.traccia == []


async def test_esegue_lo_strumento_e_torna_all_agente():
    stato, modello, registro = await esegui([
        IN_AMBITO,
        chiamata("cerca_prodotto", {"nome": "Nutella"}),
        AIMessage("La Nutella ha Nutri-Score E."),
        COERENTE,
    ])

    assert tipi(modello) == ["strutturata", "strumenti", "strumenti", "strutturata"]
    assert stato["iterazioni"] == 2
    assert [(c.nome, c.argomenti, c.esito) for c in registro.traccia] == [("cerca_prodotto", {"nome": "Nutella"}, "ok")]
    # La seconda chiamata all'agente vede il risultato dello strumento.
    risultato = modello.chiamate[2][1][-1]
    assert isinstance(risultato, ToolMessage) and "Biscotti" in risultato.content
    # Il revisore riceve domanda, risultati degli strumenti e risposta proposta.
    per_il_revisore = modello.chiamate[3][1][-1].content
    assert "Com'è la Nutella?" in per_il_revisore
    assert "Biscotti" in per_il_revisore
    assert "La Nutella ha Nutri-Score E." in per_il_revisore


async def test_piu_strumenti_nello_stesso_passo_contano_una_iterazione():
    due_chiamate = AIMessage(content="", tool_calls=[
        {"name": "cerca_prodotto", "args": {"nome": "A"}, "id": "c1", "type": "tool_call"},
        {"name": "verifica_allergeni", "args": {"nome": "A"}, "id": "c2", "type": "tool_call"},
    ])
    stato, _, registro = await esegui(
        [IN_AMBITO, due_chiamate, AIMessage("Fatto."), COERENTE],
        nomi_strumenti=("cerca_prodotto", "verifica_allergeni"),
    )

    assert stato["iterazioni"] == 2
    assert [c.nome for c in registro.traccia] == ["cerca_prodotto", "verifica_allergeni"]


async def test_al_limite_nodo_limite_con_traccia_conservata():
    impostazioni = replace(IMPOSTAZIONI, max_iterazioni=2)
    stato, modello, registro = await esegui([
        IN_AMBITO,
        chiamata("cerca_prodotto", {"nome": "A"}, id="c1"),
        chiamata("cerca_prodotto", {"nome": "B"}, id="c2"),
    ], impostazioni=impostazioni)

    assert stato["limite_raggiunto"] is True
    assert stato["iterazioni"] == 2
    assert "numero massimo di passaggi (2)" in stato["risposta"]
    assert "cerca_prodotto (ok)" in stato["risposta"]
    # Il revisore è saltato: dopo l'ultima chiamata dell'agente non ci sono altre chiamate.
    assert tipi(modello) == ["strutturata", "strumenti", "strumenti"]
    # La seconda chiamata chiesta non viene eseguita: in traccia c'è solo la prima.
    assert [c.argomenti for c in registro.traccia] == [{"nome": "A"}]


async def test_limite_senza_strumenti_usati():
    impostazioni = replace(IMPOSTAZIONI, max_iterazioni=1)
    stato, _, _ = await esegui([IN_AMBITO, chiamata("cerca_prodotto", {"nome": "A"})], impostazioni=impostazioni)

    assert stato["limite_raggiunto"] is True
    assert "Nessuno strumento usato." in stato["risposta"]


async def test_strumento_inesistente_non_interrompe_il_ciclo():
    stato, modello, _ = await esegui([
        IN_AMBITO,
        chiamata("strumento_inventato", {"nome": "A"}),
        AIMessage("Non ho potuto usare quello strumento."),
        COERENTE,
    ])

    errore = modello.chiamate[2][1][-1]
    assert isinstance(errore, ToolMessage) and "strumento_inventato" in errore.content
    assert stato["iterazioni"] == 2


# --- Avviso sui server MCP non disponibili a inizio turno ------------------------------------------
# Prova dell'11/12 (caso "errore di uno strumento"): con mcp_prodotti fermo il modello ha cercato gli
# zuccheri di un prodotto con cerca_linee_guida cinque volte, fino al limite. L'avviso nel prompt
# dell'agente dice quale servizio manca e cosa non fare al suo posto.

AVVISO_PRODOTTI = leggi_prompt("non_disponibile_mcp_prodotti").strip()
AVVISO_LINEE_GUIDA = leggi_prompt("non_disponibile_mcp_linee_guida").strip()


def test_avvisi_nominano_il_servizio_e_vietano_di_supplire():
    assert "cerca_prodotto" in AVVISO_PRODOTTI and "verifica_allergeni" in AVVISO_PRODOTTI
    assert "Non cercare" in AVVISO_PRODOTTI and "cerca_linee_guida" in AVVISO_PRODOTTI
    assert "a memoria" in AVVISO_PRODOTTI and "non sono verificabili" in AVVISO_PRODOTTI

    assert "cerca_linee_guida" in AVVISO_LINEE_GUIDA and "cerca_prodotto" not in AVVISO_LINEE_GUIDA
    assert "a memoria" in AVVISO_LINEE_GUIDA and "citazioni" in AVVISO_LINEE_GUIDA


async def test_avviso_prodotti_non_disponibili_nel_prompt_dell_agente():
    registro = Registro(server_non_disponibili=["mcp_prodotti"])
    _, modello, _ = await esegui(
        [IN_AMBITO, AIMessage("Non posso verificarlo ora."), COERENTE],
        registro=registro, nomi_strumenti=("cerca_linee_guida",),
    )

    prompt = prompt_di_sistema(modello.chiamate[1][1])
    assert "## Strumenti non disponibili in questo turno" in prompt
    assert AVVISO_PRODOTTI in prompt
    assert AVVISO_LINEE_GUIDA not in prompt


async def test_avviso_linee_guida_non_disponibili_nel_prompt_dell_agente():
    registro = Registro(server_non_disponibili=["mcp_linee_guida"])
    _, modello, _ = await esegui([IN_AMBITO, AIMessage("Risposta."), COERENTE], registro=registro)

    prompt = prompt_di_sistema(modello.chiamate[1][1])
    assert AVVISO_LINEE_GUIDA in prompt
    assert AVVISO_PRODOTTI not in prompt


async def test_avviso_entrambi_i_server_non_disponibili_nell_ordine_del_registro():
    registro = Registro(server_non_disponibili=["mcp_prodotti", "mcp_linee_guida"])
    _, modello, _ = await esegui(
        [IN_AMBITO, AIMessage("Non posso verificarlo ora."), COERENTE], registro=registro, nomi_strumenti=(),
    )

    prompt = prompt_di_sistema(modello.chiamate[1][1])
    assert AVVISO_PRODOTTI in prompt and AVVISO_LINEE_GUIDA in prompt
    assert prompt.index(AVVISO_PRODOTTI) < prompt.index(AVVISO_LINEE_GUIDA)
    assert prompt.count("## Strumenti non disponibili in questo turno") == 1


async def test_avviso_ripetuto_a_ogni_chiamata_dell_agente_nel_turno():
    registro = Registro(server_non_disponibili=["mcp_prodotti"])
    modello = FintoModello([
        IN_AMBITO,
        chiamata("cerca_linee_guida", {"nome": "zuccheri Baiocchi"}),
        AIMessage("Non posso verificarlo ora."),
        COERENTE,
    ])
    vuoto = {"esito": "errore", "errore": {"codice": "nessun_risultato", "messaggio": "Nessun passaggio."}}
    grafo = costruisci_grafo(
        modello, [strumento(registro, "cerca_linee_guida", vuoto)], IMPOSTAZIONI, registro
    )
    await grafo.ainvoke({"cronologia": [], "domanda": "Quanti zuccheri hanno i Baiocchi?"},
                        config={"recursion_limit": limite_ricorsione(IMPOSTAZIONI)})

    chiamate_agente = [messaggi for tipo, messaggi in modello.chiamate if tipo == "strumenti"]
    assert len(chiamate_agente) == 2
    assert all(AVVISO_PRODOTTI in prompt_di_sistema(m) for m in chiamate_agente)


async def test_avviso_solo_nel_prompt_dell_agente():
    registro = Registro(server_non_disponibili=["mcp_prodotti"])
    _, modello, _ = await esegui([IN_AMBITO, AIMessage("Risposta."), COERENTE], registro=registro)

    router, revisore = modello.chiamate[0][1], modello.chiamate[2][1]
    assert AVVISO_PRODOTTI not in prompt_di_sistema(router)
    assert AVVISO_PRODOTTI not in prompt_di_sistema(revisore)


async def test_avviso_generico_per_un_server_sconosciuto():
    registro = Registro(server_non_disponibili=["mcp_altro"])
    _, modello, _ = await esegui([IN_AMBITO, AIMessage("Risposta."), COERENTE], registro=registro)

    prompt = prompt_di_sistema(modello.chiamate[1][1])
    assert "## Strumenti non disponibili in questo turno" in prompt
    assert "mcp_altro" in prompt


async def test_nessun_avviso_se_i_server_rispondono():
    _, modello, _ = await esegui([IN_AMBITO, AIMessage("Risposta."), COERENTE])

    prompt = prompt_di_sistema(modello.chiamate[1][1])
    assert "Strumenti non disponibili" not in prompt
    assert "Avviso" not in prompt


# --- Revisore ---------------------------------------------------------------------------------

async def test_non_coerente_rimanda_una_volta_con_il_motivo_poi_passa():
    stato, modello, _ = await esegui([
        IN_AMBITO,
        AIMessage("Prima versione."),
        {"esito": "non_coerente", "motivo": "manca la citazione"},
        AIMessage("Seconda versione."),
        {"esito": "non_coerente", "motivo": "ancora qualcosa"},
    ])

    assert tipi(modello) == ["strutturata", "strumenti", "strutturata", "strumenti", "strutturata"]
    assert stato["rimandi"] == 1
    assert "manca la citazione" not in prompt_di_sistema(modello.chiamate[1][1])
    assert "Il revisore ha segnalato un problema nella risposta precedente: manca la citazione." in (
        prompt_di_sistema(modello.chiamate[3][1])
    )
    assert stato["messaggi"][-1].content == "Seconda versione."


async def test_uscita_non_valida_del_revisore_vale_coerente():
    stato, modello, _ = await esegui([IN_AMBITO, AIMessage("Risposta."), {"esito": "forse"}])

    assert tipi(modello) == ["strutturata", "strumenti", "strutturata"]
    assert not stato.get("rimandi")
    assert stato["messaggi"][-1].content == "Risposta."


async def test_le_chiamate_dopo_il_rimando_contano_nel_limite():
    impostazioni = replace(IMPOSTAZIONI, max_iterazioni=1)
    stato, modello, _ = await esegui(
        [IN_AMBITO, AIMessage("Risposta."), {"esito": "non_coerente", "motivo": "x"}],
        impostazioni=impostazioni,
    )

    # Con iterazioni == MAX_ITERAZIONI il rimando non parte: il turno finisce con la risposta che c'è.
    assert tipi(modello) == ["strutturata", "strumenti", "strutturata"]
    assert not stato.get("rimandi")


async def test_errore_di_connessione_del_modello_risale():
    errore = openai.APIConnectionError(request=httpx.Request("POST", "http://lmstudio.finto/v1/chat/completions"))

    with pytest.raises(openai.APIConnectionError):
        await esegui([errore])


# --- Prompt -----------------------------------------------------------------------------------

@pytest.mark.parametrize("nome", ["riassunto", "router", "rifiuto", "agente", "revisore"])
def test_prompt_presenti(nome):
    assert leggi_prompt(nome).strip()


def test_prompt_dell_agente_contiene_le_regole_obbligatorie():
    # Regole di CLAUDE.md (vincoli non negoziabili), della specifica (punto 4) e della Issue #29.
    prompt = leggi_prompt("agente")
    for frammento in [
        "cerca_prodotto", "verifica_allergeni", "cerca_linee_guida",  # dati solo dagli strumenti
        "[n]",                                                        # citazioni numerate
        "nessun_risultato", "indice_non_pronto",                      # vuoti ed errori dichiarati
        "troppe_corrispondenze",                                      # richiesta di chiarimento
        "medico",                                                     # perimetro
        "etichetta",                                                  # dati inseriti da volontari
        "non rispondono alla domanda",                                # Issue #29: passaggi fuori tema
        "chiama sempre `confronta_prodotti`",                         # confronti fatti dal codice (caso 9)
        "può contenere tracce di",                                    # esito tracce (caso 10)
    ]:
        assert frammento in prompt, frammento


def test_prompt_del_revisore_controlla_confronti_e_tracce():
    # Casi aggiuntivi del 5/12: confronto fatto dal modello (caso 9), "sì, contiene" per le tracce (caso 10).
    prompt = leggi_prompt("revisore")
    assert "`confronta_prodotti` non compare tra i risultati" in prompt
    assert "un allergene in `tracce` è presentato come contenuto" in prompt
