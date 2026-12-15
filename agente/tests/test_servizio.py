"""Servizio: dal messaggio dell'interfaccia alla Risposta del contratto (docs/agente/specifica-grafo.md, punti 5 e 6).

Il grafo gira davvero, con il modello finto e strumenti finti avvolti dall'involucro vero; il caricatore
finto imita quello del Task 7 (strumenti del turno e server mancanti annotati nel registro).
"""

import asyncio
from dataclasses import replace

import httpx
import openai
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agente.errori import ErroreAgente
from agente.modelli import Richiesta, VoceCronologia
from agente.nodi import leggi_prompt
from agente.modelli import Risposta
from agente.passi import Passo
from agente.servizio import AVVISO_ETICHETTA, RISPOSTA_VUOTA, esegui_turno, rispondi
from agente.strumenti import avvolgi
from finti import FintoModello, chiamata
from test_grafo import COERENTE, IMPOSTAZIONI, IN_AMBITO

pytestmark = pytest.mark.anyio

SCHEMA = {"type": "object", "properties": {"query": {"type": "string"}}}


def passaggio(id, testo):
    return {
        "id": id, "testo": testo, "documento": "Linee guida per una sana alimentazione (2018)",
        "direttiva": "zuccheri", "titolo_direttiva": "Zuccheri, dolci e bevande zuccherate: meno è meglio",
        "sezione": "Perché limitare gli zuccheri", "pagina": 70, "punteggio": 0.8, "url": None,
    }


RISULTATI = {
    "cerca_linee_guida": {"esito": "ok", "dati": {"passaggi": [
        passaggio("lg-1", "Limitare il consumo di zuccheri semplici."),
        passaggio("lg-2", "Le bevande zuccherate apportano calorie."),
    ]}},
    "verifica_allergeni": {"esito": "ok", "dati": {"codice_a_barre": "123", "allergeni": []}},
    "cerca_prodotto": {"esito": "ok", "dati": {"prodotti": []}},
}


def caricatore(nomi=("cerca_linee_guida", "verifica_allergeni"), mancanti=()):
    """Caricatore finto: avvolge strumenti dai risultati fissi e annota i server mancanti."""

    async def carica(registro):
        registro.server_non_disponibili.extend(mancanti)
        strumenti = []
        for nome in nomi:
            async def chiama(argomenti, nome=nome):
                return RISULTATI[nome]
            strumenti.append(avvolgi(nome, f"Strumento finto {nome}.", SCHEMA, chiama, registro))
        return strumenti

    return carica


async def chiedi(risposte, *, messaggio="Quanti zuccheri?", cronologia=(), impostazioni=IMPOSTAZIONI,
                 carica=None, ritardo=0.0):
    modello = FintoModello(risposte, ritardo=ritardo)
    richiesta = Richiesta(messaggio=messaggio, cronologia=list(cronologia))
    risposta = await rispondi(richiesta, modello=modello, caricatore=carica or caricatore(), impostazioni=impostazioni)
    return risposta, modello


# --- Risposta completa, fonti e citazioni ------------------------------------------------------

async def test_risposta_completa_con_fonti_traccia_e_citazioni_scartate():
    risposta, _ = await chiedi([
        IN_AMBITO,
        chiamata("cerca_linee_guida", {"query": "zuccheri"}),
        AIMessage("Limita gli zuccheri semplici [1] e il sale [7]."),
        COERENTE,
    ])

    assert risposta.risposta == "Limita gli zuccheri semplici [1] e il sale."
    assert [f.numero for f in risposta.fonti] == [1]
    assert risposta.fonti[0].direttiva == "Zuccheri, dolci e bevande zuccherate: meno è meglio"
    assert risposta.citazioni_scartate == [7]
    assert [(c.nome, c.esito) for c in risposta.strumenti] == [("cerca_linee_guida", "ok")]
    # Nella traccia il risultato resta quello originale, senza i numeri aggiunti per il modello.
    assert "numero" not in risposta.strumenti[0].risultato["dati"]["passaggi"][0]
    assert risposta.limite_raggiunto is False


async def test_cronologia_convertita_in_messaggi():
    cronologia = [VoceCronologia(ruolo="utente", testo="Ciao"), VoceCronologia(ruolo="assistente", testo="Salve!")]
    _, modello = await chiedi([IN_AMBITO, AIMessage("Risposta."), COERENTE], cronologia=cronologia)

    messaggi_router = modello.chiamate[0][1][1:]
    assert [(type(m), m.content) for m in messaggi_router] == [
        (HumanMessage, "Ciao"), (AIMessage, "Salve!"), (HumanMessage, "Quanti zuccheri?"),
    ]


async def test_citazioni_tolte_dalle_risposte_vecchie_ma_non_dai_messaggi_dell_utente():
    # Ogni turno rinumera da 1 i passaggi: un [2] di una risposta vecchia indicherebbe un altro passaggio.
    cronologia = [
        VoceCronologia(ruolo="utente", testo="Cosa dice il punto [1]?"),
        VoceCronologia(ruolo="assistente", testo="Meno zuccheri [1] e meno sale [2, 3]; prodotto [8076809513388]."),
    ]
    _, modello = await chiedi([IN_AMBITO, AIMessage("Risposta."), COERENTE], cronologia=cronologia)

    messaggi_router = modello.chiamate[0][1][1:]
    assert [(type(m), m.content) for m in messaggi_router] == [
        (HumanMessage, "Cosa dice il punto [1]?"),
        (AIMessage, "Meno zuccheri e meno sale; prodotto [8076809513388]."),
        (HumanMessage, "Quanti zuccheri?"),
    ]


# --- Frasi fisse aggiunte dal codice -----------------------------------------------------------

async def test_avviso_etichetta_aggiunto_una_volta_dopo_strumenti_prodotti():
    risposta, _ = await chiedi([
        IN_AMBITO, chiamata("verifica_allergeni", {"query": "123"}), AIMessage("Non contiene latte."), COERENTE,
    ])

    assert risposta.risposta == f"Non contiene latte.\n\n{AVVISO_ETICHETTA}"


async def test_avviso_etichetta_non_ripetuto_se_il_testo_la_cita_gia():
    testo = "Non contiene latte. Controlla comunque l'Etichetta."
    risposta, _ = await chiedi([IN_AMBITO, chiamata("verifica_allergeni", {"query": "123"}), AIMessage(testo), COERENTE])

    assert risposta.risposta == testo


async def test_avviso_etichetta_assente_senza_strumenti_prodotti():
    risposta, _ = await chiedi([
        IN_AMBITO, chiamata("cerca_linee_guida", {"query": "zuccheri"}), AIMessage("Meno zuccheri [1]."), COERENTE,
    ])

    assert AVVISO_ETICHETTA not in risposta.risposta


async def test_frase_server_non_disponibili_dopo_l_agente():
    risposta, _ = await chiedi(
        [IN_AMBITO, AIMessage("Risposta."), COERENTE], carica=caricatore(mancanti=["mcp_linee_guida"]),
    )

    assert risposta.risposta == (
        "Risposta.\n\n_Strumenti non disponibili in questo momento: ricerca nelle linee guida. "
        "La risposta non ne tiene conto._"
    )


async def test_prodotti_non_disponibili_avviso_al_modello_e_frase_finale():
    # Caso "errore di uno strumento" dell'11/12: mcp_prodotti fermo, resta solo cerca_linee_guida.
    risposta, modello = await chiedi(
        [IN_AMBITO, AIMessage("Ora non posso verificare gli zuccheri dei Baiocchi."), COERENTE],
        messaggio="Quanti zuccheri hanno i Baiocchi?",
        carica=caricatore(nomi=("cerca_linee_guida",), mancanti=["mcp_prodotti"]),
    )

    prompt_agente = modello.chiamate[1][1][0].content
    assert leggi_prompt("non_disponibile_mcp_prodotti").strip() in prompt_agente
    assert risposta.risposta.endswith(
        "_Strumenti non disponibili in questo momento: ricerca e verifica dei prodotti. La risposta non ne tiene conto._"
    )


async def test_frase_server_non_disponibili_non_aggiunta_al_rifiuto():
    risposta, _ = await chiedi(
        [{"ambito": "fuori_ambito", "motivo": "non alimentare"}, AIMessage("Non posso aiutarti con questo.")],
        carica=caricatore(mancanti=["mcp_linee_guida"]),
    )

    assert risposta.risposta == "Non posso aiutarti con questo."


async def test_limite_raggiunto_nella_risposta():
    risposta, _ = await chiedi(
        [IN_AMBITO, chiamata("cerca_linee_guida", {"query": "a"})], impostazioni=replace(IMPOSTAZIONI, max_iterazioni=1),
    )

    assert risposta.limite_raggiunto is True
    assert "numero massimo di passaggi (1)" in risposta.risposta
    assert risposta.strumenti == []


async def test_testo_vuoto_diventa_risposta_esplicita():
    risposta, _ = await chiedi([IN_AMBITO, AIMessage(""), COERENTE])

    assert risposta.risposta == RISPOSTA_VUOTA


@pytest.mark.parametrize(("testo", "scartate"), [
    ("[5]", [5]),
    ("[verifica_allergeni]", []),
    ("[5] [nessun_risultato]", [5]),
])
async def test_testo_vuoto_dopo_le_citazioni_diventa_risposta_esplicita(testo, scartate):
    # Il back-end di web/ rifiuta una risposta vuota (502): il controllo va fatto dopo la pulizia.
    risposta, _ = await chiedi([IN_AMBITO, AIMessage(testo), COERENTE])

    assert risposta.risposta == RISPOSTA_VUOTA
    assert risposta.citazioni_scartate == scartate
    assert risposta.fonti == []


# --- Errori ------------------------------------------------------------------------------------

RICHIESTA_HTTP = httpx.Request("POST", "http://lmstudio.finto/v1/chat/completions")


@pytest.mark.parametrize("errore", [
    openai.APIConnectionError(request=RICHIESTA_HTTP),
    openai.NotFoundError("modello non caricato", response=httpx.Response(404, request=RICHIESTA_HTTP), body=None),
])
async def test_modello_irraggiungibile_diventa_503(errore):
    with pytest.raises(ErroreAgente) as info:
        await chiedi([errore])

    assert (info.value.stato_http, info.value.codice) == (503, "modello_non_raggiungibile")


async def test_tempo_scaduto_diventa_504():
    with pytest.raises(ErroreAgente) as info:
        await chiedi([IN_AMBITO], impostazioni=replace(IMPOSTAZIONI, tempo_massimo=0.05), ritardo=1.0)

    assert (info.value.stato_http, info.value.codice) == (504, "tempo_scaduto")


# --- Passi del turno (docs/agente/specifica-avanzamento.md) ---------------------------------

async def passi_di(risposte, *, impostazioni=IMPOSTAZIONI, carica=None, ritardo=0.0):
    """Consuma esegui_turno: (fase, testo) dei passi, risposta finale e modello finto."""
    modello = FintoModello(risposte, ritardo=ritardo)
    richiesta = Richiesta(messaggio="Quanti zuccheri?", cronologia=[])
    passi, finale = [], None
    async for evento in esegui_turno(richiesta, modello=modello, caricatore=carica or caricatore(),
                                     impostazioni=impostazioni):
        if isinstance(evento, Passo):
            assert finale is None, "nessun passo dopo la risposta"
            passi.append((evento.fase, evento.testo))
        else:
            finale = evento
    assert isinstance(finale, Risposta)
    return passi, finale, modello


def fasi(passi):
    return [fase for fase, _ in passi]


CON_STRUMENTO = [
    IN_AMBITO,
    chiamata("cerca_linee_guida", {"query": "zuccheri"}),
    AIMessage("Limita gli zuccheri [1]."),
    COERENTE,
]


async def test_passi_turno_con_strumento():
    passi, finale, _ = await passi_di(CON_STRUMENTO)

    assert fasi(passi) == ["avvio", "lettura", "ragionamento", "strumento", "ragionamento", "revisione"]
    assert passi[3] == ("strumento", "Cerco nelle linee guida")
    attesa, _ = await chiedi(CON_STRUMENTO)
    # La durata degli strumenti cambia da un'esecuzione all'altra: si confronta tutto il resto.
    for risposta in (finale, attesa):
        for chiamata_strumento in risposta.strumenti:
            chiamata_strumento.durata_ms = 0
    assert finale == attesa


async def test_passi_fuori_ambito():
    passi, finale, _ = await passi_di([{"ambito": "fuori_ambito", "motivo": "meteo"}, AIMessage("Non posso.")])

    assert fasi(passi) == ["avvio", "lettura", "rifiuto"]
    assert finale.risposta == "Non posso."


async def test_passi_al_limite():
    passi, finale, _ = await passi_di(
        [IN_AMBITO, chiamata("cerca_linee_guida", {"query": "x"})], impostazioni=replace(IMPOSTAZIONI, max_iterazioni=1),
    )

    assert passi[-1] == ("limite", "Raggiunto il limite di iterazioni")
    assert finale.limite_raggiunto is True


async def test_passi_rimando_del_revisore():
    passi, _, _ = await passi_di([
        IN_AMBITO, AIMessage("Prima."), {"esito": "non_coerente", "motivo": "m"}, AIMessage("Seconda."), COERENTE,
    ])

    assert fasi(passi)[-3:] == ["revisione", "correzione", "revisione"]


async def test_passi_server_non_disponibile():
    passi, _, _ = await passi_di([IN_AMBITO, AIMessage("Ecco."), COERENTE], carica=caricatore(mancanti=["mcp_prodotti"]))

    assert passi[:3] == [
        ("avvio", "Collego gli strumenti"),
        ("avvio", "Strumenti dei prodotti non disponibili: proseguo senza"),
        ("lettura", "Leggo la domanda"),
    ]


async def test_esegui_turno_tempo_scaduto():
    modello = FintoModello([IN_AMBITO], ritardo=1.0)
    richiesta = Richiesta(messaggio="Quanti zuccheri?", cronologia=[])
    ricevuti = []
    with pytest.raises(ErroreAgente) as info:
        async for evento in esegui_turno(richiesta, modello=modello, caricatore=caricatore(),
                                         impostazioni=replace(IMPOSTAZIONI, tempo_massimo=0.05)):
            ricevuti.append(evento.fase)

    assert (info.value.stato_http, info.value.codice) == (504, "tempo_scaduto")
    assert ricevuti == ["avvio", "lettura"]


async def test_tempo_massimo_non_conta_il_tempo_del_lettore():
    # Il back-end può leggere le righe lentamente: il tempo massimo vale per il grafo, non per l'attesa
    # tra un passo e l'altro, e l'attesa del lettore non deve far scattare un CancelledError fuori posto.
    modello = FintoModello([IN_AMBITO, AIMessage("Ecco."), COERENTE])
    richiesta = Richiesta(messaggio="Quanti zuccheri?", cronologia=[])
    finale = None
    async for evento in esegui_turno(richiesta, modello=modello, caricatore=caricatore(),
                                     impostazioni=replace(IMPOSTAZIONI, tempo_massimo=0.3)):
        await asyncio.sleep(0.1)  # 5 passi: il lettore da solo impiega più del tempo massimo
        finale = evento

    assert isinstance(finale, Risposta)


async def test_chiusura_anticipata_ferma_il_grafo():
    modello = FintoModello([IN_AMBITO, AIMessage("Ecco."), COERENTE])
    richiesta = Richiesta(messaggio="Quanti zuccheri?", cronologia=[])
    turno = esegui_turno(richiesta, modello=modello, caricatore=caricatore(), impostazioni=IMPOSTAZIONI)
    async for evento in turno:
        if evento.fase == "ragionamento":
            break
    await turno.aclose()

    assert len(modello.chiamate) == 1  # solo il router: il nodo agente non è partito