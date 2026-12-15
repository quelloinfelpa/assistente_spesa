"""Fixture comuni: l'archivio in memoria sempre, quello su PostgreSQL solo con PROVE_POSTGRES=1."""

import os

import pytest

from backend.archivio import ArchivioPostgres, connetti
from backend.configurazione import ParametriDatabase
from finti import ArchivioMemoria

# Il database di compose.prove.yml, scritto qui e mai letto da .env: le prove svuotano le tabelle.
DATABASE_PROVE = ParametriDatabase(utente="prove", password="prove", database="prove", host="127.0.0.1", porta=5434)

DUE_ARCHIVI = ["memoria", pytest.param("postgres", marks=pytest.mark.postgres)]


def _postgres_vuoto(scadenza_turno: int) -> ArchivioPostgres:
    if os.environ.get("PROVE_POSTGRES") != "1":
        pytest.skip("impostare PROVE_POSTGRES=1 con compose.prove.yml acceso")
    conn = connetti(DATABASE_PROVE)
    try:
        conn.cursor().execute("DROP TABLE IF EXISTS messaggi, chat")
        conn.commit()
    finally:
        conn.close()
    archivio = ArchivioPostgres(DATABASE_PROVE, scadenza_turno)
    archivio.prepara()
    return archivio


def _archivio(tipo: str, scadenza_turno: int):
    return ArchivioMemoria(scadenza_turno) if tipo == "memoria" else _postgres_vuoto(scadenza_turno)


@pytest.fixture(params=DUE_ARCHIVI)
def archivio(request):
    return _archivio(request.param, 180)


@pytest.fixture(params=DUE_ARCHIVI)
def archivio_scadenza_zero(request):
    """Ogni turno è scaduto appena comincia."""
    return _archivio(request.param, 0)


@pytest.fixture
def archivio_postgres():
    return _postgres_vuoto(180)
