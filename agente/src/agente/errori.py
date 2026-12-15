"""Errori dell'agente che diventano una risposta HTTP con corpo {"errore": {"codice", "messaggio"}} (contratto 0011)."""


class ErroreAgente(Exception):
    """Errore previsto dal contratto: codice HTTP, codice stabile e messaggio in italiano per l'utente."""

    def __init__(self, stato_http: int, codice: str, messaggio: str) -> None:
        super().__init__(messaggio)
        self.stato_http = stato_http
        self.codice = codice
        self.messaggio = messaggio


def modello_non_raggiungibile() -> ErroreAgente:
    return ErroreAgente(
        503,
        "modello_non_raggiungibile",
        "Il modello linguistico non risponde: verificare che LM Studio sia avviato.",
    )


def tempo_scaduto() -> ErroreAgente:
    return ErroreAgente(
        504,
        "tempo_scaduto",
        "La risposta sta richiedendo troppo tempo: riprovare, magari con una domanda più semplice.",
    )


MESSAGGIO_ERRORE_INTERNO = "Errore interno dell'agente: riprovare più tardi."
