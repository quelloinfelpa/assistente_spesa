"""Nodi del grafo (docs/agente/specifica-grafo.md, punto 1).

Lo stesso modello svolge tutti i nodi, ciascuno con il proprio prompt di sistema (cartella `prompt/`).
Ogni funzione `nodo_*` riceve ciò che le serve e restituisce la funzione asincrona del nodo, che
legge lo stato e restituisce solo i campi che cambia.

Regola comune: al modello arriva **un solo** messaggio di sistema, il primo. Se lo stato contiene il
riassunto della conversazione (un SystemMessage in testa a `messaggi`), viene unito al prompt del nodo:
i template di chat di alcuni modelli locali (per esempio Gemma) rifiutano due messaggi di sistema.
"""

import logging
from collections.abc import Awaitable, Callable
from importlib.resources import files
from typing import Any, Literal

from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel, ValidationError

from agente.config import Impostazioni
from agente.registro import Registro
from agente.stato import Stato

log = logging.getLogger(__name__)

Nodo = Callable[[Stato], Awaitable[dict[str, Any]]]

# Come la frase finale del codice (servizio.py) descrive all'utente gli strumenti che mancano nel turno.
# Per ognuno di questi server c'è anche l'avviso per il modello in prompt/non_disponibile_<server>.md.
DESCRIZIONE_SERVER = {
    "mcp_prodotti": "ricerca e verifica dei prodotti",
    "mcp_linee_guida": "ricerca nelle linee guida",
}

TITOLO_AVVISO_SERVER = "## Strumenti non disponibili in questo turno"

PREFISSO_RIASSUNTO = "Riassunto della conversazione precedente: "


class Instradamento(BaseModel):
    """Uscita del router."""

    ambito: Literal["in_ambito", "fuori_ambito"]
    motivo: str


class Revisione(BaseModel):
    """Uscita del revisore."""

    esito: Literal["coerente", "non_coerente"]
    motivo: str


def leggi_prompt(nome: str) -> str:
    """Testo del prompt `prompt/<nome>.md`, distribuito dentro il pacchetto."""
    return (files("agente") / "prompt" / f"{nome}.md").read_text(encoding="utf-8")


async def chiedi_strutturato[T: BaseModel](modello: BaseChatModel, schema: type[T], messaggi: list[BaseMessage]) -> T | None:
    """Chiede al modello un oggetto dello schema (response_format JSON schema di LM Studio).

    Restituisce None se l'uscita non è valida: il chiamante usa il valore predefinito. Gli errori di
    connessione (eccezioni di `openai`) non sono uscite non valide: risalgono e diventano
    `modello_non_raggiungibile`.
    """
    try:
        risultato = await modello.with_structured_output(schema, method="json_schema").ainvoke(messaggi)
    except (OutputParserException, ValidationError, ValueError) as errore:
        log.warning("Uscita strutturata non valida per %s: %s", schema.__name__, errore)
        return None
    return risultato if isinstance(risultato, schema) else None


def con_sistema(prompt: str, messaggi: list[BaseMessage]) -> list[BaseMessage]:
    """Prompt del nodo come unico messaggio di sistema, unito all'eventuale riassunto in testa."""
    if messaggi and isinstance(messaggi[0], SystemMessage):
        return [SystemMessage(f"{prompt}\n\n{messaggi[0].content}"), *messaggi[1:]]
    return [SystemMessage(prompt), *messaggi]


def avviso_server(server_non_disponibili: list[str]) -> str:
    """Avviso per il modello sui server MCP che non hanno risposto all'elenco degli strumenti; "" se rispondono tutti.

    Non basta che gli strumenti manchino: nella prova dell'11/12 (`mcp_prodotti` fermo, "Quanti zuccheri hanno
    i Baiocchi?") il modello, piccolo, ha chiamato cinque volte `cerca_linee_guida` cercando il dato del prodotto
    nei documenti, fino al limite di iterazioni (206 s). L'avviso dice quale servizio manca, che il dato va
    dichiarato non verificabile ora e che non va cercato nell'altro strumento né dato a memoria.
    """
    if not server_non_disponibili:
        return ""
    parti = [TITOLO_AVVISO_SERVER]
    for server in server_non_disponibili:
        if server in DESCRIZIONE_SERVER:
            parti.append(leggi_prompt(f"non_disponibile_{server}").strip())
        else:
            # Non succede con i due server di app.py; un nome nuovo non deve far cadere il turno.
            parti.append(f"**Avviso: il servizio {server} non è disponibile in questo turno.** Non sostituire i suoi dati con risposte a memoria.")
    return "\n\n".join(parti)


def _come_testo(messaggi: list[BaseMessage]) -> str:
    righe = []
    for messaggio in messaggi:
        chi = "Utente" if isinstance(messaggio, HumanMessage) else "Assistente"
        righe.append(f"{chi}: {messaggio.content}")
    return "\n".join(righe)


# --- Nodi ---------------------------------------------------------------------------------------

def nodo_riassunto(modello: BaseChatModel, impostazioni: Impostazioni) -> Nodo:
    async def riassunto(stato: Stato) -> dict[str, Any]:
        cronologia = stato.get("cronologia", [])
        domanda = HumanMessage(stato["domanda"])
        vecchi = cronologia[:-impostazioni.messaggi_recenti]
        if len(cronologia) <= impostazioni.soglia_riassunto or not vecchi:
            # Sotto la soglia nessuna chiamata al modello: la cronologia passa così com'è.
            return {"messaggi": [*cronologia, domanda]}
        testo = await modello.ainvoke([SystemMessage(leggi_prompt("riassunto")), HumanMessage(_come_testo(vecchi))])
        recenti = cronologia[-impostazioni.messaggi_recenti:]
        return {"messaggi": [SystemMessage(PREFISSO_RIASSUNTO + str(testo.content)), *recenti, domanda]}

    return riassunto


def nodo_router(modello: BaseChatModel) -> Nodo:
    async def router(stato: Stato) -> dict[str, Any]:
        uscita = await chiedi_strutturato(modello, Instradamento, con_sistema(leggi_prompt("router"), stato["messaggi"]))
        if uscita is None:
            # Strada meno dannosa: in ambito, l'agente può sempre chiedere chiarimenti o rifiutare.
            log.warning("Router: uscita non valida, considero la richiesta in ambito")
            return {"ambito": "in_ambito", "motivo_ambito": ""}
        return {"ambito": uscita.ambito, "motivo_ambito": uscita.motivo}

    return router


def nodo_rifiuto(modello: BaseChatModel) -> Nodo:
    async def rifiuto(stato: Stato) -> dict[str, Any]:
        prompt = f"{leggi_prompt('rifiuto')}\n\nMotivo indicato dal router: {stato.get('motivo_ambito', '')}"
        risposta = await modello.ainvoke(con_sistema(prompt, stato["messaggi"]))
        return {"risposta": str(risposta.content)}

    return rifiuto


def nodo_agente(modello: BaseChatModel, strumenti: list[BaseTool], registro: Registro) -> Nodo:
    # Senza strumenti (entrambi i server giù) non si collega un elenco vuoto: alcuni server lo rifiutano.
    collegato = modello.bind_tools(strumenti) if strumenti else modello
    # Il grafo si costruisce dopo il caricamento degli strumenti (servizio.py): i server mancanti sono
    # già noti e restano gli stessi per tutto il turno, quindi l'avviso si prepara una volta sola.
    avviso = avviso_server(registro.server_non_disponibili)

    async def agente(stato: Stato) -> dict[str, Any]:
        prompt = leggi_prompt("agente")
        if avviso:
            prompt += f"\n\n{avviso}"
        if motivo := stato.get("motivo_revisione"):
            prompt += f"\n\nIl revisore ha segnalato un problema nella risposta precedente: {motivo}. Correggi la risposta."
        risposta = await collegato.ainvoke(con_sistema(prompt, stato["messaggi"]))
        return {"messaggi": [risposta], "iterazioni": stato.get("iterazioni", 0) + 1}

    return agente


def nodo_revisore(modello: BaseChatModel, impostazioni: Impostazioni) -> Nodo:
    async def revisore(stato: Stato) -> dict[str, Any]:
        messaggi = stato["messaggi"]
        risultati = [str(m.content) for m in messaggi if isinstance(m, ToolMessage)]
        da_controllare = "\n\n".join([
            f"Domanda dell'utente:\n{stato['domanda']}",
            "Risultati degli strumenti in questo turno:\n" + ("\n".join(risultati) if risultati else "nessuno"),
            f"Risposta proposta:\n{messaggi[-1].content}",
        ])
        uscita = await chiedi_strutturato(
            modello, Revisione, [SystemMessage(leggi_prompt("revisore")), HumanMessage(da_controllare)]
        )
        if uscita is None:
            # Strada meno dannosa: un falso allarme costerebbe un giro in più senza garanzie di miglioramento.
            log.warning("Revisore: uscita non valida, considero la risposta coerente")
            return {"motivo_revisione": None}

        rimandi = stato.get("rimandi", 0)
        if (
            uscita.esito == "non_coerente"
            and rimandi < impostazioni.max_rimandi
            and stato.get("iterazioni", 0) < impostazioni.max_iterazioni
        ):
            return {"rimandi": rimandi + 1, "motivo_revisione": uscita.motivo}
        if uscita.esito == "non_coerente":
            log.warning("Revisore: risposta non coerente (%s), rimandi o iterazioni esauriti: passa così", uscita.motivo)
        return {"motivo_revisione": None}

    return revisore


def nodo_limite(impostazioni: Impostazioni, registro: Registro) -> Nodo:
    async def limite(stato: Stato) -> dict[str, Any]:
        if registro.traccia:
            usati = "Strumenti usati: " + ", ".join(f"{c.nome} ({c.esito})" for c in registro.traccia) + "."
        else:
            usati = "Nessuno strumento usato."
        testo = (
            "Non sono riuscito a completare la richiesta entro il numero massimo di passaggi "
            f"({impostazioni.max_iterazioni}). {usati} "
            "Prova a riformularla o a dividerla in domande più semplici."
        )
        return {"risposta": testo, "limite_raggiunto": True}

    return limite


def instrada_dopo_router(stato: Stato) -> Literal["rifiuto", "agente"]:
    return "rifiuto" if stato.get("ambito") == "fuori_ambito" else "agente"


def instrada_dopo_agente(impostazioni: Impostazioni) -> Callable[[Stato], Literal["strumenti", "limite", "revisore"]]:
    def instrada(stato: Stato) -> Literal["strumenti", "limite", "revisore"]:
        ultimo = stato["messaggi"][-1]
        if isinstance(ultimo, AIMessage) and ultimo.tool_calls:
            # Le chiamate chieste all'ultima iterazione non vengono eseguite: il turno si chiude col limite.
            return "limite" if stato.get("iterazioni", 0) >= impostazioni.max_iterazioni else "strumenti"
        return "revisore"

    return instrada


def instrada_dopo_revisore(stato: Stato) -> Literal["agente", "fine"]:
    # Il revisore imposta motivo_revisione solo quando decide un rimando.
    return "agente" if stato.get("motivo_revisione") else "fine"
