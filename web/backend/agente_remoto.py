"""Client HTTP dell'agente: l'unico modulo che conosce docs/contratti/messaggi.md.

Chiama POST /messaggio/flusso (decisione 0015): legge le righe NDJSON man mano che arrivano, passa il testo
di ogni riga "passo" a chi chiama e restituisce la riga "risposta" (lo stesso corpo di POST /messaggio).
Controlla la risposta PRIMA di consegnarla al resto del back-end: ciò che esce da qui si può salvare.
Ogni guasto diventa un ErroreAgente con lo stato HTTP e il messaggio da mostrare nella conversazione.
"""

import json
import math
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass

import httpx

NON_RAGGIUNGIBILE = "L'assistente non è raggiungibile. Riprovare tra poco."
FUORI_TEMPO = "L'assistente non ha risposto in tempo. Riprovare."
INTERROTTA = "La comunicazione con l'assistente si è interrotta. Riprovare."
NON_CONFORME = "L'assistente ha dato una risposta non valida. Riprovare."

ESITI = ("ok", "vuoto", "errore")

# Oltre circa 250 livelli Pydantic non riesce a scrivere la risposta: la chat salvata diventerebbe illeggibile.
ANNIDAMENTO_MASSIMO = 100


class ErroreAgente(Exception):
    """L'agente non ha dato una risposta utilizzabile; stato = codice HTTP verso la pagina."""

    def __init__(self, stato: int, messaggio: str):
        super().__init__(messaggio)
        self.stato = stato


@dataclass(frozen=True)
class RispostaAgente:
    risposta: str
    fonti: list[dict]
    strumenti: list[dict]
    limite_raggiunto: bool
    # Citazioni che l'agente ha tolto dal testo perché non corrispondevano a un passaggio recuperato.
    # Non si salvano e la pagina non le mostra: il back-end le scrive solo nel log (Issue #55).
    citazioni_scartate: tuple[int, ...] = ()


class _NonConforme(ValueError):
    pass


def _esige(condizione: bool) -> None:
    if not condizione:
        raise _NonConforme


# ---------------- Lettura del JSON ----------------


def _costante_vietata(nome: str):
    raise _NonConforme(nome)


def _salvabile(valore, livelli: int = ANNIDAMENTO_MASSIMO) -> bool:
    """Falso se PostgreSQL lo rifiuta (NUL, mezza emoji, numeri non finiti) o se è annidato all'eccesso."""
    if livelli == 0:
        return False
    if isinstance(valore, str):
        return "\x00" not in valore and not any("\ud800" <= c <= "\udfff" for c in valore)
    if isinstance(valore, float):
        return math.isfinite(valore)  # "1e999" è JSON valido ma diventa infinito
    if isinstance(valore, list):
        return all(_salvabile(v, livelli - 1) for v in valore)
    if isinstance(valore, dict):
        return all(_salvabile(k) and _salvabile(v, livelli - 1) for k, v in valore.items())
    return True


def _leggi(contenuto: bytes):
    """Il JSON della risposta, o None se non è JSON standard e salvabile."""
    try:
        dati = json.loads(contenuto, parse_constant=_costante_vietata)
        return dati if _salvabile(dati) else None
    except (ValueError, RecursionError):  # RecursionError: JSON annidato all'eccesso
        return None


# ---------------- Controllo del contratto ----------------


def _intero(valore, minimo: int) -> bool:
    # In Python True è anche un intero: va escluso a parte.
    return isinstance(valore, int) and not isinstance(valore, bool) and valore >= minimo


def _testo_o_niente(valore) -> bool:
    return valore is None or isinstance(valore, str)


def _fonte(f) -> dict:
    _esige(isinstance(f, dict))
    pagina = f.get("pagina")
    _esige(_intero(f.get("numero"), 1))
    _esige(isinstance(f.get("documento"), str) and isinstance(f.get("sezione"), str))
    _esige(pagina is None or (isinstance(pagina, int) and not isinstance(pagina, bool)))
    _esige(all(_testo_o_niente(f.get(campo)) for campo in ("direttiva", "url", "estratto")))
    return {campo: f.get(campo)
            for campo in ("numero", "documento", "direttiva", "sezione", "pagina", "url", "estratto")}


def _strumento(s) -> dict:
    _esige(isinstance(s, dict))
    _esige(isinstance(s.get("nome"), str) and isinstance(s.get("argomenti"), dict))
    _esige(s.get("esito") in ESITI and _testo_o_niente(s.get("codice")))
    _esige(_intero(s.get("durata_ms"), 0))
    return {campo: s.get(campo) for campo in ("nome", "argomenti", "esito", "codice", "durata_ms", "risultato")}


def _elenco(valore, controllo) -> list[dict]:
    _esige(isinstance(valore, list))
    return [controllo(v) for v in valore]


def _scartate(valore) -> tuple[int, ...]:
    # Campo solo informativo: ciò che non è un elenco di interi si ignora invece di rifiutare la risposta.
    if not isinstance(valore, list):
        return ()
    return tuple(n for n in valore if isinstance(n, int) and not isinstance(n, bool))


def _traduci(dati) -> RispostaAgente:
    _esige(isinstance(dati, dict))
    risposta = dati.get("risposta")
    _esige(isinstance(risposta, str) and risposta.strip() != "")
    limite = dati.get("limite_raggiunto")
    _esige(limite is None or isinstance(limite, bool))
    return RispostaAgente(risposta, _elenco(dati.get("fonti"), _fonte), _elenco(dati.get("strumenti"), _strumento),
                          bool(limite), _scartate(dati.get("citazioni_scartate")))


def _errore_http(stato: int, dati) -> ErroreAgente:
    # Conta lo stato HTTP, non il codice: così un codice nuovo dell'agente non richiede modifiche qui.
    errore = dati.get("errore") if isinstance(dati, dict) else None
    messaggio = errore.get("messaggio") if isinstance(errore, dict) else None
    if not isinstance(messaggio, str) or not messaggio.strip():
        messaggio = f"L'assistente ha risposto con un errore (codice {stato}). Riprovare."
    return ErroreAgente(stato if stato in (503, 504) else 502, messaggio.strip())


# ---------------- Flusso NDJSON ----------------


def _riga(contenuto: bytes, al_passo: Callable[[str], None]) -> RispostaAgente | None:
    """Una riga del flusso: la risposta finale, None se il turno continua; ErroreAgente se è finito male."""
    if not contenuto:
        return None
    dati = _leggi(contenuto)
    if not isinstance(dati, dict):
        raise ErroreAgente(502, NON_CONFORME)
    tipo = dati.get("tipo")
    if tipo == "passo":
        # Il passo è solo informativo: se è malformato si ignora invece di perdere il turno.
        testo = dati.get("testo")
        if isinstance(testo, str) and testo.strip():
            al_passo(testo.strip())
        return None
    if tipo == "risposta":
        try:
            return _traduci(dati.get("risposta"))
        except _NonConforme:
            raise ErroreAgente(502, NON_CONFORME) from None
    if tipo == "errore":
        stato = dati.get("stato")
        raise _errore_http(stato if _intero(stato, 0) else 500, dati)
    return None  # tipo sconosciuto: un'aggiunta futura del contratto non deve rompere il turno


def _righe(pezzi: Iterator[bytes]) -> Iterator[bytes]:
    """Divide i byte in righe da sé: iter_lines() di httpx sostituirebbe l'UTF-8 non valido con "�"."""
    resto = b""
    for pezzo in pezzi:
        resto += pezzo
        *complete, resto = resto.split(b"\n")
        for riga in complete:
            yield riga.strip()
    if resto.strip():
        yield resto.strip()


# ---------------- Chiamata ----------------


class AgenteRemoto:
    def __init__(self, url: str, timeout: int, client: httpx.Client | None = None,
                 orologio: Callable[[], float] = time.monotonic):
        # trust_env=False: un proxy aziendale configurato sul PC non deve intercettare la rete interna.
        # Il timeout di httpx vale tra una riga e l'altra; quello totale del turno lo controlla invia().
        self.client = client or httpx.Client(base_url=url.rstrip("/"), timeout=httpx.Timeout(timeout, connect=5),
                                             trust_env=False)
        self.timeout = timeout
        self.orologio = orologio

    def invia(self, messaggio: str, cronologia: list[dict],
              al_passo: Callable[[str], None] = lambda _testo: None) -> RispostaAgente:
        """Chiama POST /messaggio/flusso: passa ogni passo ad al_passo e restituisce la risposta finale.

        La lettura gira in un thread di lavoro e chi chiama aspetta al massimo `timeout` secondi in tutto:
        il timeout di httpx conta solo il silenzio tra due righe, e un agente che tace dopo un passo farebbe
        aspettare il doppio, oltre l'attesa del proxy del front-end. Dopo la scadenza la lettura rimasta
        indietro non passa più nulla ad al_passo e si chiude alla prima riga che riceve.
        """
        finito = threading.Event()

        def passo_se_in_tempo(testo: str) -> None:
            if not finito.is_set():
                al_passo(testo)

        lettore = ThreadPoolExecutor(max_workers=1, thread_name_prefix="flusso-agente")
        try:
            futuro = lettore.submit(self._leggi_flusso, messaggio, cronologia, passo_se_in_tempo, finito)
            return futuro.result(timeout=self.timeout)
        except FuturesTimeoutError:
            raise ErroreAgente(504, FUORI_TEMPO) from None
        finally:
            finito.set()
            lettore.shutdown(wait=False)

    def _leggi_flusso(self, messaggio: str, cronologia: list[dict], al_passo: Callable[[str], None],
                      finito: threading.Event) -> RispostaAgente:
        inizio = self.orologio()
        try:
            with self.client.stream("POST", "/messaggio/flusso",
                                    json={"messaggio": messaggio, "cronologia": cronologia}) as r:
                if r.status_code != 200:
                    r.read()
                    raise _errore_http(r.status_code, _leggi(r.content))
                for riga in _righe(r.iter_bytes()):
                    if finito.is_set():  # chi chiama ha già smesso di aspettare
                        raise ErroreAgente(504, FUORI_TEMPO)
                    esito = _riga(riga, al_passo)
                    if esito is not None:
                        return esito
                    # Tra due righe possono passare minuti: il limite totale deve scattare prima
                    # che il proxy del front-end smetta di aspettare.
                    if self.orologio() - inizio > self.timeout:
                        raise ErroreAgente(504, FUORI_TEMPO)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise ErroreAgente(503, NON_RAGGIUNGIBILE) from None
        except httpx.TimeoutException:
            raise ErroreAgente(504, FUORI_TEMPO) from None
        except httpx.HTTPError:
            raise ErroreAgente(502, INTERROTTA) from None
        raise ErroreAgente(502, INTERROTTA)  # flusso finito senza riga "risposta" né "errore"
