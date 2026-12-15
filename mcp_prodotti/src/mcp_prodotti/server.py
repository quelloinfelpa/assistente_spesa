"""Server MCP `mcp_prodotti` (decisione 0010: SDK ufficiale `mcp`, streamable HTTP su /mcp).

Nell'SDK `mcp` 2.x la classe FastMCP si chiama MCPServer: è la stessa libreria scelta nella 0010.
"""

import logging
import os
from collections.abc import Callable
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from mcp_prodotti import strumenti
from mcp_prodotti.catalogo import ErroreCatalogo
from mcp_prodotti.risposte import errore

logger = logging.getLogger(__name__)

server = MCPServer(
    name="mcp_prodotti",
    instructions=(
        "Prodotti alimentari confezionati del catalogo locale Open Food Facts. "
        "Ogni risposta è JSON con esito 'ok' (campo 'dati') oppure 'errore' (campo 'errore' con codice e messaggio). "
        "I valori null sono non verificabili: non vanno stimati."
    ),
)


def _protetto(chiamata: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Catalogo mancante o eccezione imprevista diventano `errore_interno` del contratto, non un crash del server."""
    try:
        return chiamata()
    except ErroreCatalogo:
        logger.exception("Catalogo prodotti non disponibile")
        return errore(
            "errore_interno",
            "Catalogo prodotti non disponibile: il server non riesce a leggere i dati dei prodotti.",
        )
    except Exception:
        logger.exception("Errore imprevisto in uno strumento")
        return errore("errore_interno", "Errore interno del server prodotti: riprovare più tardi.")


@server.tool(
    description=(
        "Cerca prodotti nel catalogo per nome (anche parziale, cercato in nome e marca) oppure per codice a barre. "
        "Indicare uno solo dei due. Restituisce al massimo 5 prodotti con Nutri-Score e valori per 100 g "
        "(energia, grassi, zuccheri, sale, proteine); i valori null sono non verificabili. "
        "Errori: parametri_non_validi, nessun_prodotto, troppe_corrispondenze (chiedere all'utente di precisare)."
    )
)
def cerca_prodotto(
    nome: Annotated[str | None, Field(description="Nome o marca del prodotto, anche parziale")] = None,
    codice_a_barre: Annotated[str | None, Field(description="Codice a barre esatto (EAN), come testo")] = None,
    categoria: Annotated[str | None, Field(description="Categoria del catalogo per restringere la ricerca")] = None,
) -> dict[str, Any]:
    return _protetto(lambda: strumenti.cerca_prodotto(nome=nome, codice_a_barre=codice_a_barre, categoria=categoria))


@server.tool(
    description=(
        "Verifica gli allergeni indicati dall'utente su un prodotto del catalogo. Per ciascuno restituisce "
        "l'esito (presente, tracce, assente, non verificabile) e il campo del prodotto da cui deriva. "
        "'non verificabile' non significa assente. "
        "Errori: parametri_non_validi, prodotto_inesistente."
    )
)
def verifica_allergeni(
    codice_a_barre: Annotated[str, Field(description="Codice a barre del prodotto, come restituito da cerca_prodotto")],
    allergeni: Annotated[list[str], Field(description="Allergeni da verificare, come li ha scritti l'utente")],
) -> dict[str, Any]:
    return _protetto(lambda: strumenti.verifica_allergeni(codice_a_barre=codice_a_barre, allergeni=allergeni))


@server.tool(
    description=(
        "Confronta da 2 a 5 prodotti del catalogo: tabella con Nutri-Score e valori per 100 g, calcolata dal codice, "
        "e per ogni riga il prodotto migliore (null se mancano dati o per le proteine). "
        "Errori: parametri_non_validi, prodotto_inesistente (con i codici mancanti)."
    )
)
def confronta_prodotti(
    codici_a_barre: Annotated[list[str], Field(description="Da 2 a 5 codici a barre diversi")],
) -> dict[str, Any]:
    return _protetto(lambda: strumenti.confronta_prodotti(codici_a_barre=codici_a_barre))


def main() -> None:
    """Avvia il server in streamable HTTP su /mcp.

    stateless_http: ogni richiesta è indipendente, senza sessione da ricordare; se il container
    si riavvia, l'agente non resta con una sessione scaduta.
    json_response: risposte JSON semplici invece di uno stream SSE; questi strumenti non inviano
    aggiornamenti intermedi, e il JSON si legge facilmente anche con curl.
    """
    logging.basicConfig(level=logging.INFO)
    server.run(
        "streamable-http",
        host=os.environ.get("MCP_PRODOTTI_HOST", "127.0.0.1"),
        port=int(os.environ.get("MCP_PRODOTTI_PORT", "8001")),
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
    )


if __name__ == "__main__":
    main()
