"""Esegue i test JavaScript della pagina con Node e controlla le librerie copiate in vendor/.

Node non serve al prodotto, solo a questi test: se manca vengono saltati con il motivo.
"""

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

CARTELLA_JS = Path(__file__).resolve().parent / "js"
VENDOR = Path(__file__).resolve().parent.parent / "frontend" / "statico" / "vendor"
CON_JSDOM = ["markdown.test.mjs", "vista.test.mjs", "app.test.mjs"]
PROVE = ["logica.test.mjs", "api.test.mjs", *CON_JSDOM]


@pytest.mark.parametrize("nome", PROVE)
def test_javascript(nome):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node non installato: test JavaScript saltati")
    if nome in CON_JSDOM and not (CARTELLA_JS / "node_modules" / "jsdom").is_dir():
        pytest.skip("jsdom non installato: eseguire npm ci in web/tests/js")
    esito = subprocess.run([node, "--test", nome], cwd=CARTELLA_JS, env={**os.environ, "TZ": "UTC"},
                           capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert esito.returncode == 0, esito.stdout + esito.stderr


def test_ogni_file_di_prova_javascript_viene_eseguito():
    assert {f.name for f in CARTELLA_JS.glob("*.test.mjs")} == set(PROVE)


def test_librerie_copiate_senza_modifiche():
    attese = dict(re.findall(r"^\| `([^`]+)` \|.*`([0-9a-f]{64})` \|$",
                             (VENDOR / "LEGGIMI.md").read_text(encoding="utf-8"), re.M))
    # Git su Windows può cambiare i fine riga: l'impronta si calcola su quelli originali.
    trovate = {f.name: hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
               for f in VENDOR.iterdir() if f.name != "LEGGIMI.md"}
    assert trovate == attese
