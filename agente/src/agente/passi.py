"""Passi del turno mostrati all'interfaccia durante l'elaborazione (docs/agente/specifica-avanzamento.md, punto 4).

Ogni passo annuncia ciò che sta per succedere, ricavato dal nodo del grafo appena finito e dallo stato.
I testi sono costanti scritte qui: il modello non scrive nessun passo, quindi un passo non può contenere
informazioni inventate. L'unico dato variabile è il nome (o codice) del prodotto che il modello ha
passato a `cerca_prodotto`, che dice cosa l'agente sta cercando, non un dato verificato.
"""

from dataclasses import dataclass
from typing import Any

from agente.config import Impostazioni
from agente.nodi import instrada_dopo_agente


@dataclass(frozen=True)
class Passo:
    fase: str  # codice stabile, usabile dall'interfaccia (contratto messaggi.md)
    testo: str  # frase in italiano da mostrare; può cambiare


AVVIO = Passo("avvio", "Collego gli strumenti")
LETTURA = Passo("lettura", "Leggo la domanda")
RIFIUTO = Passo("rifiuto", "La richiesta è fuori ambito: preparo la risposta")
SCELTA = Passo("ragionamento", "Scelgo come rispondere")
RISULTATI = Passo("ragionamento", "Leggo i risultati e preparo la risposta")
REVISIONE = Passo("revisione", "Controllo la risposta")
CORREZIONE = Passo("correzione", "Correggo la risposta")
LIMITE = Passo("limite", "Raggiunto il limite di iterazioni")

SERVER_NON_DISPONIBILE = {
    "mcp_prodotti": "Strumenti dei prodotti non disponibili: proseguo senza",
    "mcp_linee_guida": "Linee guida non disponibili: proseguo senza",
}

TESTI_STRUMENTI = {
    "verifica_allergeni": "Verifico gli allergeni",
    "confronta_prodotti": "Confronto tra i prodotti disponibili",
    "cerca_linee_guida": "Cerco nelle linee guida",
}

# Oltre questa lunghezza l'argomento mostrato si taglia: il passo sta su una riga della pagina.
LUNGHEZZA_ARGOMENTO = 60


def _argomento(valore: Any) -> str:
    """Testo su una riga e tagliato, oppure "" se il valore non è un testo o un numero."""
    if isinstance(valore, bool) or not isinstance(valore, (str, int, float)):
        return ""
    testo = " ".join(str(valore).split())
    if len(testo) > LUNGHEZZA_ARGOMENTO:
        testo = testo[: LUNGHEZZA_ARGOMENTO - 1] + "…"
    return testo


def testo_strumento(nome: str, argomenti: dict[str, Any]) -> str:
    if nome == "cerca_prodotto":
        cercato = _argomento(argomenti.get("nome")) or _argomento(argomenti.get("codice_a_barre"))
        return f"Cerco il prodotto «{cercato}»" if cercato else "Cerco il prodotto"
    if nome in TESTI_STRUMENTI:
        return TESTI_STRUMENTI[nome]
    return f"Uso lo strumento «{_argomento(nome)}»"


def passi_avvio_server(server_non_disponibili: list[str]) -> list[Passo]:
    return [
        Passo("avvio", SERVER_NON_DISPONIBILE.get(server, f"Servizio «{server}» non disponibile: proseguo senza"))
        for server in server_non_disponibili
    ]


def passi_dopo(nodo: str, stato: dict[str, Any], impostazioni: Impostazioni) -> list[Passo]:
    """Passi da annunciare quando `nodo` è appena finito; `stato` è lo stato completo dopo il nodo."""
    if nodo == "router":
        return [RIFIUTO] if stato.get("ambito") == "fuori_ambito" else [SCELTA]
    if nodo == "agente":
        # La stessa funzione del grafo: il passo annunciato è sempre il percorso che il grafo prende.
        prossimo = instrada_dopo_agente(impostazioni)(stato)
        if prossimo == "strumenti":
            return [Passo("strumento", testo_strumento(c["name"], c.get("args") or {})) for c in stato["messaggi"][-1].tool_calls]
        return [LIMITE] if prossimo == "limite" else [REVISIONE]
    if nodo == "strumenti":
        return [RISULTATI]
    if nodo == "revisore" and stato.get("motivo_revisione"):
        return [CORREZIONE]
    # riassunto (segue il router, già coperto da LETTURA), rifiuto, limite, revisore che approva:
    # dopo di loro arriva la risposta.
    return []
