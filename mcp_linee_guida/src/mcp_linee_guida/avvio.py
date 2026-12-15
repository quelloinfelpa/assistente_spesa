"""Avvio automatico dell'indice (specifica §7, decisioni 0004 e 0013).

Il server MCP parte subito; in un thread a parte si prepara il motore:
1. carica il modello di embedding;
2. si collega a Qdrant, riprovando: per i primi `attesa_massima` secondi le chiamate ricevono
   `indice_non_pronto`, poi `errore_interno`; i tentativi continuano, e quando Qdrant torna si prosegue;
3. calcola l'impronta: se l'alias punta già a una collezione con quell'impronta, l'indice è pronto
   (nessuna reindicizzazione al riavvio); altrimenti estrazione, chunking, embedding e caricamento,
   con il log di avanzamento, e intanto `indice_non_pronto`;
4. da lì in poi le ricerche vanno a Qdrant tramite l'alias.

Reindicizzazione a mano, anche a server acceso (la collezione in uso risponde finché la nuova non è pronta):

    uv run mcp-linee-guida-indicizza --forza
"""

import argparse
import logging
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from mcp_linee_guida.configurazione import Impostazioni, carica_corpus
from mcp_linee_guida.frammenta import ContaToken, Frammento
from mcp_linee_guida.indice import Indice
from mcp_linee_guida.ricerca import Candidato

logger = logging.getLogger(__name__)

ATTESA_MASSIMA = 120.0  # secondi di tentativi verso Qdrant prima di rispondere errore_interno
INTERVALLO = 5.0  # secondi tra un tentativo e l'altro


class MotoreQdrant:
    """Il `Motore` del server: risponde secondo lo stato della preparazione."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._indice: Indice | None = None
        self._errore: str | None = None

    def pronto(self) -> bool:
        with self._lock:
            if self._errore is not None:
                # `ricerca` trasforma l'eccezione in errore_interno
                raise RuntimeError(self._errore)
            return self._indice is not None

    def cerca(self, query: str, direttiva: str | None, limite: int) -> list[Candidato]:
        with self._lock:
            indice = self._indice
        if indice is None:
            raise RuntimeError("indice non pronto")
        return indice.cerca(query, direttiva, limite)

    def segnala_errore(self, motivo: str | None) -> None:
        with self._lock:
            self._errore = motivo

    def attiva(self, indice: Indice) -> None:
        with self._lock:
            self._indice = indice
            self._errore = None


@dataclass
class Dipendenze:
    """Ciò che serve alla preparazione; nei test si sostituisce con oggetti finti."""

    crea_client: Callable[[str], object]
    carica_embedding: Callable[[], object]
    costruisci_frammenti: Callable[[ContaToken], Sequence[Frammento]]
    impronta: Callable[[], str]
    dimensioni: int
    orologio: Callable[[], float] = time.monotonic
    dormi: Callable[[float], None] = time.sleep
    fermo: threading.Event = field(default_factory=threading.Event)


def dipendenze_reali(impostazioni: Impostazioni) -> Dipendenze:
    from qdrant_client import QdrantClient

    from mcp_linee_guida import embedding, impronta
    from mcp_linee_guida.estrai import estrai
    from mcp_linee_guida.frammenta import frammenta

    corpus = carica_corpus()

    def costruisci(conta_token: ContaToken) -> list[Frammento]:
        logger.info("Estrazione del testo dai PDF in %s", impostazioni.cartella_pdf)
        blocchi = estrai(corpus, impostazioni.cartella_pdf)
        frammenti = frammenta(blocchi, corpus, conta_token, impostazioni.dimensione_frammento)
        logger.info("%d blocchi, %d frammenti", len(blocchi), len(frammenti))
        return frammenti

    return Dipendenze(
        crea_client=lambda url: QdrantClient(url=url, timeout=60),
        carica_embedding=embedding.Embedding.carica,
        costruisci_frammenti=costruisci,
        impronta=lambda: impronta.impronta(corpus, impostazioni.dimensione_frammento),
        dimensioni=embedding.DIMENSIONI,
    )


def prepara(
    motore: MotoreQdrant,
    qdrant_url: str,
    dip: Dipendenze,
    forza: bool = False,
    attesa_massima: float = ATTESA_MASSIMA,
    intervallo: float = INTERVALLO,
) -> None:
    inizio = dip.orologio()
    vettori = dip.carica_embedding()
    impronta = dip.impronta()
    tentativo = 0
    while not dip.fermo.is_set():
        tentativo += 1
        try:
            client = dip.crea_client(qdrant_url)
            indice = Indice(client, vettori, impronta, dip.dimensioni)  # type: ignore[arg-type]
            if forza or indice.serve_indicizzare():
                logger.info("Indicizzazione necessaria (impronta %s%s)", impronta[:12], ", forzata" if forza else "")
                motore.segnala_errore(None)
                frammenti = dip.costruisci_frammenti(vettori.conta_token)  # type: ignore[attr-defined]
                indice.indicizza(frammenti, _registra_avanzamento(dip.orologio))
            else:
                logger.info("Indice già pronto per l'impronta %s: nessuna reindicizzazione", impronta[:12])
            motore.attiva(indice)
            logger.info("Ricerca pronta (collezione %s)", indice.collezione_in_uso())
            return
        except Exception as eccezione:
            atteso = dip.orologio() - inizio
            logger.warning("Tentativo %d fallito dopo %.0f s: %s", tentativo, atteso, eccezione)
            if atteso >= attesa_massima:
                motore.segnala_errore(f"Qdrant non raggiungibile o indicizzazione fallita: {eccezione}")
            dip.dormi(intervallo)


def _registra_avanzamento(orologio: Callable[[], float]) -> Callable[[int, int], None]:
    inizio = orologio()
    ultimo = [-1]

    def avanzamento(fatti: int, totale: int) -> None:
        percentuale = fatti * 100 // totale
        if percentuale // 10 != ultimo[0] // 10 or fatti == totale:
            ultimo[0] = percentuale
            logger.info("Indicizzazione: %d/%d frammenti (%d%%, %.0f s)", fatti, totale, percentuale, orologio() - inizio)

    return avanzamento


def avvia_in_background(motore: MotoreQdrant, impostazioni: Impostazioni) -> threading.Thread:
    def esegui() -> None:
        try:
            prepara(motore, impostazioni.qdrant_url, dipendenze_reali(impostazioni))
        except Exception as eccezione:  # per esempio il modello non trovato: il server resta in piedi
            logger.exception("Preparazione dell'indice fallita")
            motore.segnala_errore(f"Preparazione dell'indice fallita: {eccezione}")

    thread = threading.Thread(target=esegui, name="indicizzazione", daemon=True)
    thread.start()
    return thread


def main() -> None:
    parser = argparse.ArgumentParser(description="Indicizza il corpus in Qdrant (solo se l'impronta è cambiata).")
    parser.add_argument("--forza", action="store_true", help="reindicizza anche se l'indice è aggiornato")
    argomenti = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    impostazioni = Impostazioni.da_ambiente()
    motore = MotoreQdrant()
    # da riga di comando non si aspetta all'infinito: un tentativo solo, poi si esce con errore
    dip = dipendenze_reali(impostazioni)
    dip.dormi = lambda _: dip.fermo.set()
    prepara(motore, impostazioni.qdrant_url, dip, forza=argomenti.forza, attesa_massima=0)
    try:
        pronto = motore.pronto()
    except RuntimeError:
        pronto = False
    if not pronto:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
