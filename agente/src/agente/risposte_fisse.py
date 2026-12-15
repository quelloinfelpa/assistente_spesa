"""Risposte fisse di POST /messaggio, attive solo con AGENTE_FINTO=1.

Servono all'interfaccia web per provare ogni caso del contratto 0011 senza LM Studio.
Se il messaggio contiene una delle parole chiave sotto, l'agente restituisce quel caso;
altrimenti la risposta d'esempio del contratto. Senza AGENTE_FINTO risponde il grafo vero.
`esegui_turno` fa lo stesso per POST /messaggio/flusso, con passi finti a un secondo l'uno dall'altro.
"""

import asyncio
from collections.abc import AsyncIterator

from agente.errori import modello_non_raggiungibile, tempo_scaduto
from agente.modelli import ChiamataStrumento, Fonte, Richiesta, Risposta
from agente.passi import AVVIO, LETTURA, REVISIONE, SCELTA, Passo, testo_strumento

AVVISO_ETICHETTA = "Verifica sempre l'etichetta: i dati Open Food Facts sono inseriti da volontari."

PAROLE_CHIAVE = {
    "#errore-modello": "HTTP 503 modello_non_raggiungibile",
    "#tempo-scaduto": "HTTP 504 tempo_scaduto",
    "#errore-interno": "HTTP 500 errore_interno",
    "#limite": "limite di iterazioni raggiunto (200, limite_raggiunto true)",
    "#mcp-giu": "server mcp_linee_guida non disponibile (200, strumento_non_disponibile)",
    "#vuoto": "cerca_prodotto senza risultati (200, esito vuoto)",
    "#citazione-scartata": "citazione del modello scartata dal codice (200, citazioni_scartate)",
}

_BARCODE = "8076809513388"

# Risultati degli strumenti dei prodotti presi dagli esempi di docs/contratti/prodotti.md.
_AVVISO_OFF = "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta."

_CHIAMATA_CERCA = ChiamataStrumento(
    nome="cerca_prodotto",
    argomenti={"nome": "biscotti frollini"},
    esito="ok",
    durata_ms=21,
    risultato={
        "esito": "ok",
        "dati": {
            "prodotti": [
                {
                    "codice_a_barre": _BARCODE,
                    "nome": "Biscotti frollini",
                    "marca": "Marca A",
                    "categoria": "biscotti",
                    "nutriscore": "d",
                    "valori_100g": {
                        "energia_kcal": 480,
                        "energia_kj": 2010,
                        "grassi_g": 22.0,
                        "zuccheri_g": None,
                        "sale_g": 0.6,
                        "proteine_g": 6.5,
                    },
                    "non_verificabili": ["zuccheri_g"],
                }
            ],
            "avviso": _AVVISO_OFF,
        },
    },
)

_CHIAMATA_ALLERGENI = ChiamataStrumento(
    nome="verifica_allergeni",
    argomenti={"codice_a_barre": _BARCODE, "allergeni": ["nocciole"]},
    esito="ok",
    durata_ms=38,
    risultato={
        "esito": "ok",
        "dati": {
            "prodotto": {"codice_a_barre": _BARCODE, "nome": "Biscotti frollini", "marca": "Marca A"},
            "risultati": [
                {
                    "allergene": "nocciole",
                    "categoria": "frutta a guscio",
                    "esito": "tracce",
                    "campo": "traces_tags",
                    "motivo": "en:nuts presente tra le tracce dichiarate",
                }
            ],
            "avviso": _AVVISO_OFF,
        },
    },
)

# Il formato dei risultati di cerca_linee_guida lo definisce docs/contratti/ricerca.md (non ancora scritto):
# come nell'esempio del contratto messaggi, qui resta un oggetto vuoto.
_CHIAMATA_LINEE_GUIDA = ChiamataStrumento(
    nome="cerca_linee_guida",
    argomenti={"query": "zuccheri semplici"},
    esito="ok",
    durata_ms=412,
    risultato={},
)

_FONTE = Fonte(
    numero=1,
    documento="Linee guida per una sana alimentazione (CREA, 2018)",
    direttiva="Zuccheri, dolci e bevande zuccherate: meno è meglio",
    sezione="Come comportarsi",
    pagina=187,
    url=(
        "https://www.crea.gov.it/documents/59764/0/LINEE-GUIDA+DEFINITIVO+%281%29.pdf/"
        "3c13ff3d-74dc-88d7-0985-4678aec18537#page=189"
    ),
    estratto="Limita il consumo di zuccheri semplici...",
)


def _esempio() -> Risposta:
    return Risposta(
        risposta=(
            "**Risposta di prova** (l'agente non è ancora collegato al modello).\n\n"
            "I **Biscotti frollini** (Marca A) contengono **tracce di nocciole** "
            "(campo `traces_tags`).\n\n"
            "| Per 100 g | Valore |\n|---|---|\n| Grassi | 22 g |\n| Zuccheri | non verificabile |\n| Sale | 0,6 g |\n\n"
            "Le linee guida consigliano di limitare gli zuccheri semplici [1].\n\n"
            f"{AVVISO_ETICHETTA}"
        ),
        fonti=[_FONTE],
        strumenti=[_CHIAMATA_CERCA, _CHIAMATA_ALLERGENI, _CHIAMATA_LINEE_GUIDA],
    )


def _limite() -> Risposta:
    return Risposta(
        risposta=(
            "**Risposta di prova.** Non sono riuscito a completare la richiesta entro il numero massimo "
            "di passaggi consentito. Ecco cosa ho trovato finora: i **Biscotti frollini** (Marca A) "
            "sono nel catalogo. Prova a riformulare la domanda in modo più specifico."
        ),
        strumenti=[_CHIAMATA_CERCA, _CHIAMATA_CERCA],
        limite_raggiunto=True,
    )


def _mcp_giu() -> Risposta:
    return Risposta(
        risposta=(
            "**Risposta di prova.** I **Biscotti frollini** (Marca A) contengono **tracce di nocciole**. "
            "Lo strumento di ricerca nelle linee guida **non è disponibile** in questo momento, "
            "quindi non posso riportare cosa dicono le linee guida.\n\n"
            f"{AVVISO_ETICHETTA}"
        ),
        strumenti=[
            _CHIAMATA_CERCA,
            _CHIAMATA_ALLERGENI,
            ChiamataStrumento(
                nome="cerca_linee_guida",
                argomenti={"query": "zuccheri semplici"},
                esito="errore",
                codice="strumento_non_disponibile",
                durata_ms=2003,
                risultato=None,
            ),
        ],
    )


def _vuoto() -> Risposta:
    return Risposta(
        risposta=(
            "**Risposta di prova.** Non ho trovato nessun prodotto chiamato \"Nutella\" nel catalogo locale. "
            "Il catalogo contiene un numero limitato di prodotti: prova con un altro nome o con il codice a barre."
        ),
        strumenti=[
            ChiamataStrumento(
                nome="cerca_prodotto",
                argomenti={"nome": "Nutella"},
                esito="vuoto",
                codice="nessun_prodotto",
                durata_ms=12,
                risultato={
                    "esito": "errore",
                    "errore": {
                        "codice": "nessun_prodotto",
                        "messaggio": "Nessun prodotto trovato per 'Nutella'",
                        "dettagli": {},
                    },
                },
            )
        ],
    )


def _citazione_scartata() -> Risposta:
    # Il modello avrebbe citato [4], che non corrisponde a nessun passaggio recuperato: il codice lo toglie.
    return _esempio().model_copy(update={"citazioni_scartate": [4]})


def rispondi(richiesta: Richiesta) -> Risposta:
    testo = richiesta.messaggio.lower()
    if "#errore-modello" in testo:
        raise modello_non_raggiungibile()
    if "#tempo-scaduto" in testo:
        raise tempo_scaduto()
    if "#errore-interno" in testo:
        raise RuntimeError("Errore simulato per provare la gestione di errore_interno")
    if "#limite" in testo:
        return _limite()
    if "#mcp-giu" in testo:
        return _mcp_giu()
    if "#vuoto" in testo:
        return _vuoto()
    if "#citazione-scartata" in testo:
        return _citazione_scartata()
    return _esempio()


# Attesa prima di ogni passo finto: abbastanza da vedere i passi comparire uno alla volta nell'interfaccia.
RITARDO_PASSI_FINTI = 1.0


async def esegui_turno(richiesta: Richiesta) -> AsyncIterator[Passo | Risposta]:
    """I passi di un turno plausibile per la risposta fissa, poi la risposta.

    La risposta si calcola prima del primo passo: un errore delle parole chiave arriva subito, senza passi.
    """
    risposta = rispondi(richiesta)
    passi = [AVVIO, LETTURA, SCELTA]
    passi += [Passo("strumento", testo_strumento(c.nome, c.argomenti)) for c in risposta.strumenti]
    passi.append(REVISIONE)
    for passo in passi:
        await asyncio.sleep(RITARDO_PASSI_FINTI)
        yield passo
    yield risposta
