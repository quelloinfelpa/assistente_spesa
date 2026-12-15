"""Un turno di conversazione: dalla Richiesta dell'interfaccia alla Risposta del contratto.

Ordine (docs/agente/specifica-grafo.md, punti 5 e 6):
1. registro del turno e strumenti caricati dai server MCP (chi non risponde finisce nel registro);
2. grafo, con un tempo massimo sull'intera esecuzione;
3. dopo il grafo, nel codice: citazioni verificate e fonti, frase sui server mancanti, invito a
   verificare l'etichetta, traccia degli strumenti. Queste parti non dipendono dal modello.

`esegui_turno` fa tutto questo producendo anche i passi del turno (docs/agente/specifica-avanzamento.md)
per POST /messaggio/flusso; `rispondi`, usato da POST /messaggio, lo consuma e restituisce solo la
Risposta: i due endpoint condividono la stessa logica.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable

import openai
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.tools import BaseTool

from agente.config import Impostazioni
from agente.errori import modello_non_raggiungibile, tempo_scaduto
from agente.fonti import applica_citazioni, togli_citazioni
from agente.grafo import costruisci_grafo, limite_ricorsione
from agente.modelli import Richiesta, Risposta, VoceCronologia
from agente.nodi import DESCRIZIONE_SERVER
from agente.passi import AVVIO, LETTURA, Passo, passi_avvio_server, passi_dopo
from agente.registro import Registro
from agente.strumenti import STRUMENTI_PRODOTTI

# Carica gli strumenti del turno e annota nel registro i server che non hanno risposto.
Caricatore = Callable[[Registro], Awaitable[list[BaseTool]]]

AVVISO_ETICHETTA = "Verifica sempre l'etichetta: i dati Open Food Facts sono inseriti da volontari."
RISPOSTA_VUOTA = "Non sono riuscito a formulare una risposta. Riprova, magari riformulando la domanda."
FRASE_SERVER = "_Strumenti non disponibili in questo momento: {descrizioni}. La risposta non ne tiene conto._"


def _messaggi_da(cronologia: list[VoceCronologia]) -> list[BaseMessage]:
    """Cronologia in messaggi per il modello; le risposte vecchie senza citazioni [n].

    La numerazione dei passaggi riparte da 1 a ogni turno: le etichette dei turni precedenti
    indicherebbero passaggi diversi. I testi dell'utente restano come sono.
    """
    return [
        HumanMessage(v.testo) if v.ruolo == "utente" else AIMessage(togli_citazioni(v.testo)) for v in cronologia
    ]


def _testo_finale(stato: dict) -> str:
    """Testo del nodo rifiuto o limite; altrimenti l'ultima risposta dell'agente."""
    if testo := stato.get("risposta"):
        return testo
    ultimo = stato["messaggi"][-1] if stato.get("messaggi") else None
    if isinstance(ultimo, AIMessage) and isinstance(ultimo.content, str):
        return ultimo.content.strip()
    return ""


async def esegui_turno(
    richiesta: Richiesta, *, modello: BaseChatModel, caricatore: Caricatore, impostazioni: Impostazioni
) -> AsyncIterator[Passo | Risposta]:
    """Il turno a passi: produce i Passo man mano (specifica-avanzamento.md) e per ultima la Risposta."""
    registro = Registro()
    yield AVVIO
    strumenti = await caricatore(registro)
    for passo in passi_avvio_server(registro.server_non_disponibili):
        yield passo
    grafo = costruisci_grafo(modello, strumenti, impostazioni, registro)

    ingresso = {"cronologia": _messaggi_da(richiesta.cronologia), "domanda": richiesta.messaggio}
    yield LETTURA
    # Il tempo massimo vale per il grafo. Una scadenza unica attorno a ogni attesa del grafo, mai attorno
    # a un yield: il tempo in cui il lettore elabora una riga non conta, e una scadenza non può
    # scattare mentre il generatore è sospeso (cancellerebbe il codice di chi legge).
    scadenza = asyncio.get_running_loop().time() + impostazioni.tempo_massimo
    eventi = grafo.astream(
        ingresso, config={"recursion_limit": limite_ricorsione(impostazioni)}, stream_mode=["updates", "values"]
    )
    stato: dict = {}
    nodo: str | None = None
    try:
        while True:
            try:
                async with asyncio.timeout_at(scadenza):
                    modo, dati = await anext(eventi)
            except StopAsyncIteration:
                break
            except TimeoutError:
                raise tempo_scaduto() from None
            except (openai.APIConnectionError, openai.NotFoundError):
                # LM Studio spento o irraggiungibile (connessione), oppure acceso senza il modello configurato (404).
                raise modello_non_raggiungibile() from None
            # GraphRecursionError e ogni altro errore risalgono: app.py risponde 500 errore_interno.
            if modo == "updates":
                # Per ogni nodo arriva prima "updates" (chi è finito), poi "values" (lo stato completo dopo di lui).
                nodo = next(iter(dati), None)
            else:
                stato = dati
                if nodo is not None:
                    for passo in passi_dopo(nodo, stato, impostazioni):
                        yield passo
                    nodo = None
    finally:
        # Anche quando chi legge chiude il flusso a metà: l'esecuzione del grafo si ferma qui.
        await eventi.aclose()

    yield _risposta(stato, registro)


async def rispondi(
    richiesta: Richiesta, *, modello: BaseChatModel, caricatore: Caricatore, impostazioni: Impostazioni
) -> Risposta:
    """Il turno intero per POST /messaggio: la stessa logica di esegui_turno, senza i passi."""
    risposta = None
    async for evento in esegui_turno(richiesta, modello=modello, caricatore=caricatore, impostazioni=impostazioni):
        risposta = evento
    assert isinstance(risposta, Risposta)
    return risposta


def _risposta(stato: dict, registro: Registro) -> Risposta:
    """Dopo il grafo, nel codice: citazioni verificate e fonti, frase sui server mancanti, avviso, traccia."""
    testo, fonti, scartate = applica_citazioni(_testo_finale(stato), registro)
    if not testo.strip():
        # Dopo la pulizia: un testo fatto solo di citazioni scartate o di nomi di strumenti ("[5]",
        # "[verifica_allergeni]") resterebbe vuoto, e il back-end di web/ lo rifiuta (502).
        testo = RISPOSTA_VUOTA

    aggiunte = []
    if registro.server_non_disponibili and stato.get("iterazioni", 0) > 0:
        # Solo se il turno è passato dall'agente: a un rifiuto gli strumenti non servivano.
        descrizioni = ", ".join(DESCRIZIONE_SERVER.get(s, s) for s in registro.server_non_disponibili)
        aggiunte.append(FRASE_SERVER.format(descrizioni=descrizioni))
    usati_prodotti = any(c.nome in STRUMENTI_PRODOTTI for c in registro.traccia)
    if usati_prodotti and "etichetta" not in testo.lower():
        aggiunte.append(AVVISO_ETICHETTA)

    return Risposta(
        risposta="\n\n".join([testo, *aggiunte]),
        fonti=fonti,
        strumenti=registro.traccia,
        citazioni_scartate=scartate,
        limite_raggiunto=bool(stato.get("limite_raggiunto")),
    )
