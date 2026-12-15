"""Controlli sui file della pagina: accessibilità, testi fissi, nessuna risorsa esterna.

Il comportamento della pagina si prova con jsdom (tests/js/app.test.mjs e vista.test.mjs); qui si
controllano le regole che non devono mai saltare, leggendo i file.
"""

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

STATICO = Path(__file__).resolve().parent.parent / "frontend" / "statico"
FILE_NOSTRI = sorted(f for f in STATICO.iterdir() if f.is_file())
AVVISO = "Dati Open Food Facts inseriti da volontari: verificare sempre l'etichetta."


def leggi(nome: str) -> str:
    return (STATICO / nome).read_text(encoding="utf-8")


class Pagina(HTMLParser):
    """Gli elementi di index.html: (nome, attributi, testo)."""

    SENZA_CHIUSURA = {"meta", "link", "input", "br", "img"}

    def __init__(self):
        super().__init__()
        self.elementi, self._aperti = [], []

    def handle_starttag(self, tag, attrs):
        elemento = [tag, dict(attrs), ""]
        self.elementi.append(elemento)
        if tag not in self.SENZA_CHIUSURA:
            self._aperti.append(elemento)

    def handle_endtag(self, tag):
        assert self._aperti and self._aperti.pop()[0] == tag, f"</{tag}> fuori posto"

    def handle_data(self, data):
        for elemento in self._aperti:
            elemento[2] += data


@pytest.fixture
def pagina():
    p = Pagina()
    p.feed(leggi("index.html"))
    return p.elementi


def con_id(pagina, nome):
    trovati = [e for e in pagina if e[1].get("id") == nome]
    assert len(trovati) == 1, f"id {nome}: {len(trovati)}"
    return trovati[0]


def test_lingua_e_schermi_stretti(pagina):
    assert [e[1].get("lang") for e in pagina if e[0] == "html"] == ["it"]
    assert any(e[1].get("name") == "viewport" and "width=device-width" in e[1]["content"] for e in pagina)


def test_stile_e_modulo_in_file_propri(pagina):
    assert [e[1] for e in pagina if e[0] == "script"] == [{"type": "module", "src": "app.js"}]
    assert "stile.css" in [e[1]["href"] for e in pagina if e[0] == "link"]


def test_nessuno_stile_o_evento_scritto_nell_html(pagina):
    # La Content-Security-Policy li bloccherebbe: la pagina resterebbe rotta senza un errore nei test.
    for tag, attributi, _ in pagina:
        assert tag != "style"
        assert not [a for a in attributi if a == "style" or a.startswith("on")], (tag, attributi)


def test_collegamenti_a_file_che_esistono(pagina):
    for _, attributi, _ in pagina:
        for nome in ("href", "src"):
            if attributi.get(nome):
                assert (STATICO / attributi[nome]).is_file(), attributi[nome]


def test_moduli_importati_esistono():
    for f in FILE_NOSTRI:
        if f.suffix == ".js":
            for nome in re.findall(r'from "(\./[^"]+)"', f.read_text(encoding="utf-8")):
                assert (STATICO / nome).is_file(), f"{f.name}: {nome}"


def test_testo_dell_avviso(pagina):
    # Lo stesso testo del contratto dei prodotti (docs/contratti/prodotti.md).
    assert con_id(pagina, "avviso-etichetta")[2].strip() == AVVISO


def test_messaggi_annunciati_ai_lettori_di_schermo(pagina):
    assert con_id(pagina, "messaggi")[1]["aria-live"] == "polite"
    assert con_id(pagina, "avviso")[1]["role"] == "alert"
    assert con_id(pagina, "avviso-elenco")[1]["role"] == "alert"
    assert [e for e in pagina if e[1].get("role") == "status" and "elaborazione in corso" in e[2].lower()]


def test_attesa_annuncia_alcuni_minuti(pagina):
    # Issue #55: con il modello su CPU una risposta richiede da 2 a 10 minuti.
    assert [e for e in pagina if e[1].get("role") == "status"
            and "elaborazione in corso: può richiedere alcuni minuti" in e[2].lower()]


def test_ogni_comando_ha_un_etichetta(pagina):
    etichettati = {e[1].get("for") for e in pagina if e[0] == "label"}
    comandi = [e for e in pagina if e[0] in ("button", "textarea", "input")]
    assert len(comandi) >= 8
    for tag, attributi, testo in comandi:
        nome = attributi.get("aria-label") or (tag == "button" and testo.strip()) or attributi.get("id") in etichettati
        assert nome, (tag, attributi)


def test_ogni_pulsante_dichiara_il_tipo(pagina):
    # Senza tipo un pulsante dentro un modulo lo invia.
    assert [e for e in pagina if e[0] == "button" and e[1].get("type") not in ("button", "submit")] == []


def test_zone_della_pagina(pagina):
    nomi = [e[0] for e in pagina]
    assert nomi.count("main") == 1 and nomi.count("h1") == 1
    assert con_id(pagina, "elenco")[0] == "ul"
    assert [e for e in pagina if e[0] == "nav" and e[1].get("aria-label")]


def test_casella_senza_maxlength(pagina):
    # maxlength conta un'emoji due volte e taglia il testo incollato in silenzio: decide domandaValida.
    assert "maxlength" not in con_id(pagina, "domanda")[1]


@pytest.mark.parametrize("percorso", FILE_NOSTRI, ids=lambda f: f.name)
def test_nessun_indirizzo_esterno(percorso):
    testo = percorso.read_text(encoding="utf-8")
    # Ammesso solo il nome dello spazio dei nomi di SVG: non è un indirizzo da scaricare.
    testo = testo.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert re.findall(r"https?://\w[^\s\"')]*|@import|url\(\s*[\"']?(?:data:|//)|[\"']//\w", testo) == []


@pytest.mark.parametrize("nome", ["app.js", "api.js", "logica.js", "markdown.js"])
def test_html_inserito_solo_in_vista(nome):
    # markdown.js legge innerHTML del frammento ripulito: conta solo chi ci scrive.
    assert re.findall(r"(?:innerHTML|outerHTML)\s*\+?=|insertAdjacentHTML|document\.write", leggi(nome)) == []


def test_vista_inserisce_html_una_volta_sola():
    # L'unico punto: la risposta dell'assistente, già ripulita da rendiMarkdown.
    assert re.findall(r"(?:innerHTML|outerHTML|insertAdjacentHTML|document\.write)", leggi("vista.js")) == ["innerHTML"]


def test_le_chiamate_passano_da_api_js():
    for nome in ("app.js", "vista.js"):
        assert "fetch(" not in leggi(nome)


# ---------------- Colori ----------------

def colori() -> dict[str, str]:
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-f]{6});", leggi("stile.css")))


def contrasto(a: str, b: str) -> float:
    def luminanza(colore):
        canali = [int(colore[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, v = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canali)
        return 0.2126 * r + 0.7152 * g + 0.0722 * v
    chiaro, scuro = sorted((luminanza(a), luminanza(b)), reverse=True)
    return (chiaro + 0.05) / (scuro + 0.05)


@pytest.mark.parametrize("testo, sfondo, minimo", [
    ("inchiostro", "carta", 4.5), ("inchiostro", "scaffale", 4.5), ("inchiostro", "ripiano", 4.5),
    ("tenue", "carta", 4.5), ("tenue", "scaffale", 4.5), ("tenue", "ripiano", 4.5),
    ("carta", "melanzana", 4.5), ("carta", "melanzana-scura", 4.5),
    ("melanzana", "carta", 4.5), ("melanzana", "scaffale", 4.5),
    ("inchiostro", "limone", 4.5), ("pomodoro", "carta", 4.5), ("pomodoro", "pomodoro-chiaro", 4.5),
    ("inchiostro", "pomodoro-chiaro", 4.5),
    # Bordi dei comandi e contorno del fuoco: elementi non testuali.
    ("bordo", "carta", 3), ("bordo", "scaffale", 3), ("melanzana", "ripiano", 3),
])
def test_contrasto_aa(testo, sfondo, minimo):
    c = colori()
    assert contrasto(c[testo], c[sfondo]) >= minimo


def test_fuoco_visibile_e_movimento_ridotto():
    css = leggi("stile.css")
    assert ":focus-visible" in css
    assert "prefers-reduced-motion" in css
    assert not re.search(r"outline:\s*(none|0)\b", css)


def test_i_puntini_dell_attesa_saltellano():
    # Durante l'attesa i tre puntini si muovono (salgono e scendono uno dopo l'altro), non solo sfumano;
    # con il movimento ridotto chiesto dal sistema restano fermi.
    css = leggi("stile.css")
    fotogrammi = re.search(r"@keyframes puntino\s*\{(.*?)\}\s*\n", css, re.S).group(1)
    assert "translateY(-" in fotogrammi
    ridotto = css[css.index("prefers-reduced-motion"):]
    assert re.search(r"\.puntini i\s*\{[^}]*animation:\s*none", ridotto)
