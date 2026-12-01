"""Server MCP `mcp_linee_guida` (decisioni 0003, 0010, 0012: SDK ufficiale `mcp`, streamable HTTP su /mcp).

Nell'SDK `mcp` 2.x la classe FastMCP si chiama MCPServer: è la stessa libreria scelta nella 0010.
"""

import logging
import os
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from mcp_linee_guida import ricerca
from mcp_linee_guida.direttive import DIRETTIVE
from mcp_linee_guida.motore_fisso import MotoreFisso
from mcp_linee_guida.risposte import errore

logger = logging.getLogger(__name__)

# PROVVISORIO: soglie pensate per il punteggio fittizio del motore fisso (frazione di parole in comune).
# Dalla fase 4 i valori predefiniti vengono dalla taratura (specifica §3.5 e §6).
SOGLIA_ASSOLUTA_PREDEFINITA = 0.3
MARGINE_RELATIVO_PREDEFINITO = 0.10

# PROVVISORIO: passaggi fissi; dalla fase 3 il motore Qdrant.
motore: ricerca.Motore = MotoreFisso()

_ELENCO_DIRETTIVE = "\n".join(f"- `{id_}`: {d.numero}. {d.titolo}" for id_, d in DIRETTIVE.items())

server = MCPServer(
    name="mcp_linee_guida",
    instructions=(
        "Ricerca nelle Linee guida per una sana alimentazione (CREA, 2018) e in capitoli scelti del "
        "Dossier scientifico. Ogni risposta è JSON con esito 'ok' (campo 'dati') oppure 'errore' "
        "(campo 'errore' con codice e messaggio). Citare solo i passaggi restituiti, con documento e sezione."
    ),
)


def _soglie() -> ricerca.Soglie:
    """Lette a ogni chiamata, così si possono cambiare senza toccare il codice (né reindicizzare)."""
    return ricerca.Soglie(
        assoluta=float(os.environ.get("SOGLIA_ASSOLUTA", SOGLIA_ASSOLUTA_PREDEFINITA)),
        margine=float(os.environ.get("MARGINE_RELATIVO", MARGINE_RELATIVO_PREDEFINITO)),
    )


@server.tool(
    description=(
        "Cerca passaggi nelle Linee guida per una sana alimentazione (CREA, 2018) e in capitoli scelti del "
        "Dossier scientifico che le approfondisce. Restituisce i passaggi più pertinenti con testo, documento, "
        "direttiva, sezione, pagina e punteggio: citare documento e sezione di ogni informazione usata, e solo "
        "passaggi restituiti da questo strumento.\n"
        "Il filtro `direttiva` è facoltativo: senza filtro si cerca in tutto il corpus (comprese le parti "
        "introduttive). Identificatori validi:\n"
        f"{_ELENCO_DIRETTIVE}\n"
        "Errori: parametri_non_validi, direttiva_inesistente, nessun_risultato (i documenti non contengono "
        "l'informazione: dichiararlo, senza rispondere con conoscenza propria), indice_non_pronto (riprovare più "
        "tardi), errore_interno."
    )
)
def cerca_linee_guida(
    query: Annotated[str, Field(description="Domanda o argomento in linguaggio naturale, al massimo 500 caratteri")],
    direttiva: Annotated[
        str | None, Field(description="Identificatore della direttiva per restringere la ricerca; assente = tutto")
    ] = None,
    k: Annotated[int | None, Field(description="Numero massimo di passaggi, da 1 a 10 (predefinito 5)")] = None,
) -> dict[str, Any]:
    try:
        return ricerca.cerca_linee_guida(motore, _soglie(), query, direttiva=direttiva, k=k)
    except Exception:
        # `ricerca` gestisce già gli errori del motore; qui resta la rete di sicurezza per tutto il resto
        # (per esempio una variabile d'ambiente con una soglia non numerica).
        logger.exception("Errore imprevisto in cerca_linee_guida")
        return errore("errore_interno", "Errore interno del server linee guida: riprovare più tardi.")


def main() -> None:
    """Avvia il server in streamable HTTP su /mcp.

    stateless_http: ogni richiesta è indipendente, senza sessione da ricordare; se il container
    si riavvia, l'agente non resta con una sessione scaduta.
    json_response: risposte JSON semplici invece di uno stream SSE; lo strumento non invia
    aggiornamenti intermedi, e il JSON si legge facilmente anche con curl.
    """
    logging.basicConfig(level=logging.INFO)
    server.run(
        "streamable-http",
        host=os.environ.get("MCP_LINEE_GUIDA_HOST", "127.0.0.1"),
        port=int(os.environ.get("MCP_LINEE_GUIDA_PORT", "8002")),
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
    )


if __name__ == "__main__":
    main()
