"""Ogni container ha solo la sua cartella: i componenti parlano via HTTP e non si importano tra loro."""

import ast
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
VIETATI = {
    "backend": {"frontend", "agente_finto", "agente"},
    "frontend": {"backend", "agente_finto", "agente"},
    "agente_finto": {"backend", "frontend", "agente"},
}


def pacchetti_importati(sorgente: str) -> set[str]:
    nomi = []
    for nodo in ast.walk(ast.parse(sorgente)):
        if isinstance(nodo, ast.Import):
            nomi += [alias.name for alias in nodo.names]
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            nomi.append(nodo.module)
    return {nome.split(".")[0] for nome in nomi}


def test_il_controllo_riconosce_le_importazioni():
    assert pacchetti_importati("import a.b\nfrom c.d import e\ndef f():\n    import g") == {"a", "c", "g"}


@pytest.mark.parametrize("componente", VIETATI)
def test_nessuno_importa_gli_altri(componente):
    for file in sorted((RADICE / componente).rglob("*.py")):
        vietati = pacchetti_importati(file.read_text(encoding="utf-8")) & VIETATI[componente]
        assert vietati == set(), f"{file.relative_to(RADICE)} importa {vietati}"


def test_i_file_del_backend_ci_sono():
    nomi = {f.name for f in (RADICE / "backend").glob("*.py")}
    assert nomi >= {"__main__.py", "app.py", "archivio.py", "agente_remoto.py", "configurazione.py"}


def test_i_file_del_frontend_ci_sono():
    nomi = {f.name for f in (RADICE / "frontend").glob("*.py")}
    assert nomi >= {"__main__.py", "app.py", "configurazione.py", "contratto.py"}
