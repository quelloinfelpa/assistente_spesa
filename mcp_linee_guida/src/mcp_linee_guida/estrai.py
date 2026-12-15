"""Estrazione del testo dai PDF con sezione, pagina e direttiva (specifica §3.1).

Uscita: una sequenza ordinata di `Blocco` (paragrafo, voce di elenco o tabella). Il chunking
(`frammenta.py`) li raggruppa senza mai attraversare un cambio di sezione.

Le regole sono tipografiche (dimensione, grassetto e font delle righe, posizione nella pagina) e
specifiche dei due PDF del corpus; i valori sono stati misurati il 2026-12-01 e sono verificati dai
test marcati `pdf`. Controllo a vista:

    uv run python -m mcp_linee_guida.estrai --pagine lg:184 dossier:863
"""

import argparse
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from mcp_linee_guida.configurazione import Corpus, Documento, Impostazioni, Parte, carica_corpus
from mcp_linee_guida.direttive import DIRETTIVE

# --- costanti misurate sui PDF ---

MARGINE_ALTO = 0.075  # frazione dell'altezza: intestazioni ripetute (Dossier ~0,047; ~0,066 nelle pagine orizzontali)
MARGINE_BASSO = 0.93  # numero di pagina delle Linee guida (~0,948)
FONDO_NUMERO_PAGINA = 0.85  # sotto questa quota una riga di sole cifre è un numero di pagina (Dossier ~0,920)
MARGINE_LATERALE = 0.88  # frazione della larghezza: intestazione del capitolo nel margine destro del Dossier
DIMENSIONE_MINIMA = 8.5  # sotto: etichette di grafici
TRATTI_PER_TABELLE = 3  # tratti vettoriali nell'area del testo oltre i quali si cercano tabelle

# Caratteri con codifica rotta in alcuni titoli delle Linee guida: le cifre compaiono come
# U+03EC + cifra (es. "ϰ." per "4."), il punto come U+0358, il trattino come U+0372.
_GLIFI = {chr(0x3EC + n): str(n) for n in range(10)} | {"͘": ".", "Ͳ": "-"}
_TABELLA_GLIFI = str.maketrans(_GLIFI)

_DIDASCALIA_TABELLA = re.compile(r"^(tabella|tab\.)\s*\d", re.IGNORECASE)
_DIDASCALIA_FIGURA = re.compile(r"^(figura|fig\.|grafico)\s*\d", re.IGNORECASE)
_NUMERAZIONE = re.compile(r"^(\d+(?:\.\d+)*\.?)\s+(.*)$")
_VOCE_NUMERATA = re.compile(r"^\d{1,2}[.)]\s")
# Simboli di elenco scritti in uno span a sé con un font normale (il "o" è il sotto-elenco in Courier).
_SIMBOLI_IN_SPAN_PROPRIO = {"•", "-", "–", "—", "▪", "■", "□", "○", "◦", "●", "·", "»", "*", "o", "", ""}
_FONT_SIMBOLI = ("wingdings", "symbol")
# Sezioni che non si indicizzano (specifica §3.1, "Bibliografie escluse", più indici ed elenchi di servizio).
_SEZIONI_ESCLUSE = re.compile(
    r"^(sommario|indice|abbreviazioni|bibliografia|riferimenti bibliografici|sitografia|"
    r"banche dati consultate|keywords adoperate)\b",
    re.IGNORECASE,
)
_FINE_FRASE = (".", "!", "?", ":", ";", "…")


@dataclass(frozen=True)
class Blocco:
    documento: str  # id del documento in corpus.toml ("lg", "dossier")
    tipo: str  # "paragrafo", "voce_elenco" o "tabella"
    testo: str
    pagina: int  # pagina stampata in cui inizia
    pagina_pdf: int  # pagina del file (per l'url con #page=)
    direttiva: str | None
    percorso_sezione: tuple[str, ...]  # titoli dal livello più alto al più basso
    sezione: str  # ultimo elemento del percorso, o il titolo della direttiva se il percorso è vuoto


# --- righe e tabelle di una pagina ---


@dataclass
class Riga:
    testo: str
    x0: float
    y0: float
    y1: float
    dimensione: float  # del primo carattere non vuoto
    font: str
    grassetto: bool  # tutti gli span non vuoti in grassetto
    simbolo_iniziale: bool  # inizia con un simbolo di elenco in un font di simboli


@dataclass
class Tabella:
    testo: str
    y0: float


def correggi_glifi(testo: str) -> str:
    return testo.translate(_TABELLA_GLIFI)


def _in_grassetto(span: dict) -> bool:
    return bool(span["flags"] & 16) or "bold" in span["font"].lower()


def _righe_visive(pagina: pymupdf.Page) -> list[list[dict]]:
    """Span delle righe orizzontali, riunite per riga visiva (simbolo di elenco e testo sono righe diverse nel PDF)."""
    righe = []
    for blocco in pagina.get_text("dict")["blocks"]:
        for riga in blocco.get("lines", []):
            if tuple(round(v) for v in riga["dir"]) != (1, 0):
                continue
            span = [s for s in riga["spans"] if s["text"].strip()]
            if span:
                righe.append((riga["bbox"], span))
    righe.sort(key=lambda r: (r[0][1], r[0][0]))
    gruppi: list[list] = []
    for bbox, span in righe:
        centro = (bbox[1] + bbox[3]) / 2
        if gruppi:
            ultimo = gruppi[-1]
            c0 = (ultimo[0][1] + ultimo[0][3]) / 2
            altezza = min(bbox[3] - bbox[1], ultimo[0][3] - ultimo[0][1])
            if abs(centro - c0) < altezza / 2:
                ultimo[0] = (min(ultimo[0][0], bbox[0]), min(ultimo[0][1], bbox[1]),
                             max(ultimo[0][2], bbox[2]), max(ultimo[0][3], bbox[3]))
                ultimo[1].append((bbox[0], span))
                continue
        gruppi.append([bbox, [(bbox[0], span)]])
    return [[s for _, spans in sorted(g[1], key=lambda t: t[0]) for s in spans] for g in gruppi]


def _riga(span: list[dict]) -> Riga:
    testo = ""
    fine_precedente = None
    for s in span:
        t = correggi_glifi(s["text"])
        if fine_precedente is not None and s["bbox"][0] - fine_precedente > 1 and not testo.endswith(" "):
            testo += " "
        testo += t
        fine_precedente = s["bbox"][2]
    primo = span[0]
    simbolo = primo["font"].lower().startswith(_FONT_SIMBOLI) or (
        primo["text"].strip() in _SIMBOLI_IN_SPAN_PROPRIO and len(span) > 1
    )
    return Riga(
        testo=re.sub(r"\s+", " ", testo).strip(),
        x0=min(s["bbox"][0] for s in span),
        y0=min(s["bbox"][1] for s in span),
        y1=max(s["bbox"][3] for s in span),
        dimensione=primo["size"],
        font=primo["font"].split("+")[-1],
        grassetto=all(_in_grassetto(s) for s in span),
        simbolo_iniziale=simbolo,
    )


def _testo_verticale(pagina: pymupdf.Page) -> bool:
    """Vero per le pagine con la tabella o la figura girata di 90 gradi."""
    orizzontale = verticale = 0
    for blocco in pagina.get_text("dict")["blocks"]:
        for riga in blocco.get("lines", []):
            n = sum(len(s["text"]) for s in riga["spans"])
            if tuple(round(v) for v in riga["dir"]) == (1, 0):
                orizzontale += n
            else:
                verticale += n
    return verticale > orizzontale


def _tratti_nel_testo(pagina: pymupdf.Page) -> int:
    a, l = pagina.rect.height, pagina.rect.width
    return sum(
        len(d["items"])
        for d in pagina.get_drawings()
        if d["rect"].y0 > MARGINE_ALTO * a and d["rect"].y1 < MARGINE_BASSO * a and d["rect"].x1 < MARGINE_LATERALE * l
    )


def tabella_markdown(righe: list[list[str | None]]) -> str:
    """Tabella in Markdown semplice: celle su una riga, righe e colonne vuote tolte, prima riga come intestazione.

    Restituisce "" se resta una sola colonna: è un riquadro di testo (es. "COME COMPORTARSI"), non una tabella.
    """
    pulite = [[re.sub(r"\s+", " ", correggi_glifi(c or "")).strip() for c in r] for r in righe]
    pulite = [r for r in pulite if any(r)]
    if not pulite:
        return ""
    colonne = [i for i in range(max(len(r) for r in pulite)) if any(i < len(r) and r[i] for r in pulite)]
    if len(colonne) < 2:
        return ""
    pulite = [[r[i] if i < len(r) else "" for i in colonne] for r in pulite]
    linee = ["| " + " | ".join(pulite[0]) + " |", "|" + "---|" * len(colonne)]
    linee += ["| " + " | ".join(r) + " |" for r in pulite[1:]]
    return "\n".join(linee)


def _tabelle(pagina: pymupdf.Page) -> list[tuple[pymupdf.Rect, str]]:
    trovate = []
    for t in pagina.find_tables().tables:
        if t.row_count < 2 or t.col_count < 2:
            continue
        testo = tabella_markdown(t.extract())
        if testo:
            trovate.append((pymupdf.Rect(t.bbox), testo))
    return trovate


def elementi_pagina(pagina: pymupdf.Page) -> list[Riga | Tabella]:
    """Righe di testo e tabelle di una pagina, nell'ordine di lettura, senza intestazioni e numeri di pagina."""
    if _testo_verticale(pagina):
        # Tabella girata: si legge la pagina ruotata; del testo si tiene solo la didascalia
        # (il resto sono celle già nella tabella o etichette di grafici).
        didascalia = [
            correggi_glifi("".join(s["text"] for r in b.get("lines", []) for s in r["spans"]))
            for b in pagina.get_text("dict")["blocks"]
        ]
        didascalia = [re.sub(r"\s+", " ", d).strip() for d in didascalia if _DIDASCALIA_TABELLA.match(d.strip())]
        rotazione = pagina.rotation
        pagina.set_rotation((rotazione + 90) % 360)
        try:
            tabelle = _tabelle(pagina)
        finally:
            pagina.set_rotation(rotazione)
        elementi: list[Riga | Tabella] = []
        for i, (_, testo) in enumerate(tabelle):
            prefisso = didascalia[0] + "\n\n" if i == 0 and didascalia else ""
            elementi.append(Tabella(prefisso + testo, float(i)))
        return elementi

    a, l = pagina.rect.height, pagina.rect.width
    tabelle = _tabelle(pagina) if _tratti_nel_testo(pagina) >= TRATTI_PER_TABELLE else []
    elementi = [Tabella(testo, r.y0) for r, testo in tabelle]
    for span in _righe_visive(pagina):
        riga = _riga(span)
        if not riga.testo:
            continue
        if riga.y0 < MARGINE_ALTO * a or riga.y0 > MARGINE_BASSO * a or riga.x0 > MARGINE_LATERALE * l:
            continue
        if riga.testo.isdigit() and riga.y0 > FONDO_NUMERO_PAGINA * a:
            continue
        if max(s["size"] for s in span) < DIMENSIONE_MINIMA:
            continue
        cx, cy = (riga.x0 + span[-1]["bbox"][2]) / 2, (riga.y0 + riga.y1) / 2
        if any(r.x0 - 2 <= cx <= r.x1 + 2 and r.y0 - 2 <= cy <= r.y1 + 2 for r, _ in tabelle):
            continue  # cella di una tabella già estratta
        elementi.append(riga)
    elementi.sort(key=lambda e: e.y0)
    return elementi


# --- titoli ---


def normalizza_titolo(testo: str) -> str:
    """Forma di `sezione` (specifica §3.1): maiuscolo → solo iniziale maiuscola, numerazione conservata."""
    testo = re.sub(r"\s+", " ", correggi_glifi(testo)).strip()
    m = _NUMERAZIONE.match(testo)
    numero, resto = (m.group(1), m.group(2)) if m else ("", testo)
    lettere = [c for c in resto if c.isalpha()]
    if lettere and all(c.isupper() for c in lettere):
        resto = resto.lower()
        resto = resto[:1].upper() + resto[1:]
    return f"{numero} {resto}".strip()


def _numerazione(titolo: str) -> str | None:
    m = _NUMERAZIONE.match(titolo)
    return m.group(1) if m else None


def _profondita(numerazione: str | None) -> int:
    return len([p for p in (numerazione or "").split(".") if p])


def _puo_essere_titolo(riga: Riga) -> bool:
    t = riga.testo
    return (
        riga.grassetto
        and len(t) <= 160
        and (t[0].isupper() or t[0].isdigit())
        and not (t.endswith(".") and _NUMERAZIONE.match(t) is None)
        and not _DIDASCALIA_TABELLA.match(t)
        and not _DIDASCALIA_FIGURA.match(t)
    )


def _lettere(testo: str) -> str:
    return re.sub(r"[^A-Z]", "", correggi_glifi(testo).upper().replace("À", "A").replace("È", "E").replace("Ù", "U"))


def direttiva_dal_titolo(titolo: str) -> str:
    """Identificatore della direttiva dal titolo stampato ("6. ZUCCHERI, DOLCI..."), confrontando le lettere."""
    m = _NUMERAZIONE.match(correggi_glifi(titolo).strip())
    lettere = _lettere(m.group(2) if m else titolo)
    for id_, d in DIRETTIVE.items():
        attese = _lettere(d.titolo)
        n = min(len(attese), len(lettere))
        if n >= 10 and attese[:n] == lettere[:n]:
            return id_
    raise ValueError(f"Titolo di direttiva non riconosciuto: {titolo!r}")


@dataclass
class _Titolo:
    livello: int
    testo: str  # normalizzato


def _titolo_linee_guida(riga: Riga, numerati_nella_direttiva: bool) -> tuple[str, _Titolo | None]:
    """("gruppo" | "direttiva" | "sezione" | "", titolo)."""
    if riga.grassetto and riga.dimensione >= 30:
        return "gruppo", _Titolo(0, normalizza_titolo(riga.testo))
    if riga.grassetto and 13 <= riga.dimensione < 16:
        return "direttiva", _Titolo(0, normalizza_titolo(riga.testo))
    # "COME COMPORTARSI" apre l'elenco di consigli di ogni direttiva; nella 12 non è in grassetto.
    come_comportarsi = riga.testo.strip().upper() == "COME COMPORTARSI"
    if 10.6 <= riga.dimensione <= 11.5 and (_puo_essere_titolo(riga) or come_comportarsi):
        titolo = normalizza_titolo(riga.testo)
        if _numerazione(titolo):
            return "sezione", _Titolo(1, titolo)
        return "sezione", _Titolo(2 if numerati_nella_direttiva else 1, titolo)
    return "", None


def _titolo_dossier(riga: Riga) -> _Titolo | None:
    if riga.font.startswith("DIN") and not riga.font.startswith("DIN-Bold"):
        if 19 <= riga.dimensione <= 21:
            return _Titolo(1, normalizza_titolo(riga.testo))
        if 14.5 <= riga.dimensione < 16:
            return _Titolo(2, normalizza_titolo(riga.testo))
    if 11.5 <= riga.dimensione <= 12.5 and _puo_essere_titolo(riga):
        titolo = normalizza_titolo(riga.testo)
        return _Titolo(3 + max(0, _profondita(_numerazione(titolo)) - 3), titolo)
    return None


# --- ricomposizione ---


def unisci_righe(prima: str, dopo: str) -> str:
    """Unisce due righe dello stesso paragrafo, riunendo le parole divise a fine riga."""
    if prima.endswith("­"):
        return prima[:-1] + dopo
    if prima.endswith("-") and len(prima) > 1 and prima[-2].isalpha() and dopo[:1].islower():
        return prima[:-1] + dopo
    if prima.endswith(("-", "/")):
        return prima + dopo
    return f"{prima} {dopo}"


def _e_pagina_di_bibliografia(righe: list[Riga]) -> bool:
    """Ultima difesa per le bibliografie senza titolo: la maggior parte delle righe sono riferimenti."""
    if len(righe) < 8:
        return False
    riferimenti = sum(
        1 for r in righe
        if re.match(r"^\d{1,3}\.\s", r.testo) or re.search(r"et al\.|\((19|20)\d{2}\)|\b(19|20)\d{2}\s*[;:]", r.testo)
    )
    return riferimenti / len(righe) >= 0.6


@dataclass
class _Paragrafo:
    tipo: str
    testo: str
    pagina_pdf: int
    x0: float
    y1: float
    dimensione: float
    didascalia: bool = False
    figura: bool = False


@dataclass
class _Stato:
    documento: Documento
    direttiva: str | None = None
    titolo_direttiva: str = ""
    percorso: list[_Titolo] = field(default_factory=list)
    numerati: bool = False  # nella direttiva corrente ci sono titoli numerati (Linee guida)
    escluso_fino_a: int | None = None  # livello del titolo di una sezione esclusa
    attivo: bool = True  # falso prima di `inizio_dal_titolo` e dopo `fine_al_titolo`
    corrente: _Paragrafo | None = None
    blocchi: list[Blocco] = field(default_factory=list)
    _ultimo: tuple[Riga, str] | None = None  # ultimo titolo letto, per i titoli su più righe

    def percorso_testi(self) -> tuple[str, ...]:
        return tuple(t.testo for t in self.percorso)

    def chiudi(self) -> None:
        p, self.corrente = self.corrente, None
        if p is None or p.figura:
            return
        testo = p.testo.strip()
        if not testo or testo.isdigit() or self.escluso_fino_a is not None or not self.attivo:
            return
        percorso = self.percorso_testi()
        if not percorso and self.documento.id != "lg":
            return  # nel Dossier il testo prima del primo titolo è la copertina del capitolo
        sezione = percorso[-1] if percorso else self.titolo_direttiva
        if not sezione:
            return
        self.blocchi.append(Blocco(
            documento=self.documento.id,
            tipo=p.tipo,
            testo=testo,
            pagina=self.documento.pagina_stampata(p.pagina_pdf),
            pagina_pdf=p.pagina_pdf,
            direttiva=self.direttiva,
            percorso_sezione=percorso,
            sezione=sezione,
        ))

    def titolo(self, titolo: _Titolo) -> None:
        self.chiudi()
        if self.escluso_fino_a is not None and titolo.livello <= self.escluso_fino_a:
            self.escluso_fino_a = None
        self.percorso = [t for t in self.percorso if t.livello < titolo.livello] + [titolo]
        if self.escluso_fino_a is None and _SEZIONI_ESCLUSE.match(titolo.testo):
            self.escluso_fino_a = titolo.livello


def _nuovo_paragrafo(stato: _Stato, riga: Riga, pagina_pdf: int) -> bool:
    p = stato.corrente
    if p is None or p.pagina_pdf != pagina_pdf and p.testo.rstrip().endswith(_FINE_FRASE):
        return True
    if riga.simbolo_iniziale or riga.testo.startswith(("• ", "– ", "- ")):
        return True
    if _VOCE_NUMERATA.match(riga.testo) and p.testo.rstrip().endswith(_FINE_FRASE):
        return True
    if p.pagina_pdf != pagina_pdf:
        return False  # paragrafo che continua nella pagina successiva
    if riga.y0 - p.y1 > 0.6 * riga.dimensione:
        return True
    if abs(riga.dimensione - p.dimensione) > 1.5:
        return True
    if p.tipo != "voce_elenco" and riga.x0 > p.x0 + 8:
        return True  # rientro della prima riga (Dossier)
    if p.tipo == "voce_elenco" and riga.x0 < p.x0 - 8 and p.testo.rstrip().endswith(_FINE_FRASE):
        return True  # fine dell'elenco
    return False


def _aggiungi_riga(stato: _Stato, riga: Riga, pagina_pdf: int) -> None:
    if _nuovo_paragrafo(stato, riga, pagina_pdf):
        stato.chiudi()
        testo = riga.testo
        elenco = riga.simbolo_iniziale or testo.startswith(("• ", "– ", "- ")) or bool(_VOCE_NUMERATA.match(testo))
        if riga.simbolo_iniziale or testo.startswith(("• ", "– ", "- ")):
            testo = testo[1:].strip() if not riga.simbolo_iniziale else re.sub(r"^\S\s*", "", testo)
        stato.corrente = _Paragrafo(
            tipo="voce_elenco" if elenco else "paragrafo",
            testo=testo,
            pagina_pdf=pagina_pdf,
            x0=riga.x0,
            y1=riga.y1,
            dimensione=riga.dimensione,
            didascalia=bool(_DIDASCALIA_TABELLA.match(testo)),
            figura=bool(_DIDASCALIA_FIGURA.match(testo)),
        )
        return
    p = stato.corrente
    p.testo = unisci_righe(p.testo, riga.testo)
    p.y1 = riga.y1
    if p.pagina_pdf == pagina_pdf and p.tipo == "paragrafo":
        p.x0 = min(p.x0, riga.x0)


def _aggiungi_tabella(stato: _Stato, tabella: Tabella, pagina_pdf: int) -> None:
    p = stato.corrente
    testo = tabella.testo
    if p is not None and p.didascalia and p.pagina_pdf == pagina_pdf:
        testo = p.testo + "\n\n" + testo  # la didascalia resta con la sua tabella (specifica §3.3, regola 6)
        stato.corrente = None
    else:
        stato.chiudi()
    stato.corrente = _Paragrafo("tabella", testo, pagina_pdf, 0, tabella.y0, 0)
    stato.chiudi()


def _pagine(documento: Documento, corpus: Corpus, n_pagine: int) -> Iterator[tuple[int, Parte | None]]:
    """Pagine del file da estrarre, con la parte del Dossier a cui appartengono."""
    parti = [p for p in corpus.parti if p.documento == documento.id]
    if parti:
        for parte in parti:
            for n in range(parte.pagina_inizio, parte.pagina_fine + 1):
                yield documento.pagina_pdf(n), parte
        return
    inizio = documento.pagina_pdf(documento.pagina_inizio) if documento.pagina_inizio else 1
    fine = documento.pagina_pdf(documento.pagina_fine) if documento.pagina_fine else n_pagine
    for n in range(inizio, fine + 1):
        yield n, None


def estrai_documento(documento: Documento, corpus: Corpus, percorso_pdf: Path) -> list[Blocco]:
    stato = _Stato(documento)
    parte_corrente: Parte | None = None
    with pymupdf.open(percorso_pdf) as pdf:
        for pagina_pdf, parte in _pagine(documento, corpus, len(pdf)):
            if parte is not parte_corrente:
                stato.chiudi()
                parte_corrente = parte
                stato.percorso, stato.escluso_fino_a = [], None
                stato.direttiva = parte.direttiva
                stato.titolo_direttiva = DIRETTIVE[parte.direttiva].titolo
                stato.attivo = parte.inizio_dal_titolo is None
            elementi = elementi_pagina(pdf[pagina_pdf - 1])
            stato._ultimo = None
            righe = [e for e in elementi if isinstance(e, Riga)]
            # Pagina di riferimenti senza titolo proprio: se ne leggono solo i titoli, per non perdere
            # l'inizio o la fine di una sezione.
            solo_titoli = _e_pagina_di_bibliografia(righe)
            if solo_titoli:
                stato.chiudi()
            for elemento in elementi:
                if isinstance(elemento, Tabella):
                    if not solo_titoli:
                        _aggiungi_tabella(stato, elemento, pagina_pdf)
                    continue
                _elabora_riga(stato, elemento, pagina_pdf, parte, solo_titoli)
    stato.chiudi()
    return stato.blocchi


def _elabora_riga(stato: _Stato, riga: Riga, pagina_pdf: int, parte: Parte | None, solo_titoli: bool = False) -> None:
    # Seconda riga di un titolo che inizia in minuscolo ("... micronutrienti / e sostanze bioattive"):
    # stesso stile del titolo appena letto e nessuno stacco.
    if stato._ultimo is not None:
        precedente, genere_precedente = stato._ultimo
        stesso_stile = precedente.font == riga.font and precedente.grassetto == riga.grassetto
        if stesso_stile and riga.testo[:1].islower() and _ultimo_titolo_riga(stato, riga, genere_precedente):
            return
    if stato.documento.id == "lg":
        genere, titolo = _titolo_linee_guida(riga, stato.numerati)
        if genere == "gruppo":
            stato.chiudi()
            stato.direttiva, stato.titolo_direttiva, stato.percorso, stato.numerati = None, titolo.testo, [], False
            stato.escluso_fino_a = None
            return
        if genere == "direttiva":
            if _ultimo_titolo_riga(stato, riga, "direttiva"):
                return
            stato.chiudi()
            stato.direttiva = direttiva_dal_titolo(titolo.testo)
            stato.titolo_direttiva = titolo.testo
            stato.percorso, stato.numerati, stato.escluso_fino_a = [], False, None
            stato._ultimo = (riga, "direttiva")
            return
        if genere == "sezione":
            if _ultimo_titolo_riga(stato, riga, "sezione"):
                return
            if titolo.livello == 1 and _numerazione(titolo.testo):
                stato.numerati = True
            stato.titolo(titolo)
            stato._ultimo = (riga, "sezione")
            return
    else:
        titolo = _titolo_dossier(riga)
        if titolo is not None:
            if _ultimo_titolo_riga(stato, riga, "sezione", titolo.livello):
                return
            numero = _numerazione(titolo.testo)
            if parte is not None and parte.fine_al_titolo and numero == parte.fine_al_titolo:
                stato.chiudi()
                stato.attivo = False
            elif parte is not None and parte.inizio_dal_titolo and numero == parte.inizio_dal_titolo:
                stato.chiudi()
                stato.attivo = True
            stato.titolo(titolo)
            stato._ultimo = (riga, "sezione")
            return
    stato._ultimo = None
    if not solo_titoli:
        _aggiungi_riga(stato, riga, pagina_pdf)


def _ultimo_titolo_riga(stato: _Stato, riga: Riga, genere: str, livello: int | None = None) -> bool:
    """Titolo su più righe: la riga si aggiunge al titolo precedente se ha lo stesso stile e segue senza stacco."""
    ultimo = stato._ultimo
    if not ultimo:
        return False
    precedente, genere_precedente = ultimo
    if genere_precedente != genere or abs(precedente.dimensione - riga.dimensione) > 0.5:
        return False
    # Nel Dossier le righe di un titolo si sovrappongono di qualche punto: stacco anche negativo.
    if not (-0.5 * riga.dimensione <= riga.y0 - precedente.y1 < 0.6 * riga.dimensione):
        return False
    if _NUMERAZIONE.match(normalizza_titolo(riga.testo)):
        return False
    unito = normalizza_titolo(unisci_righe(precedente.testo, riga.testo))
    if genere == "direttiva":
        stato.titolo_direttiva = unito
        stato.direttiva = direttiva_dal_titolo(unito)
    else:
        ultimo_titolo = stato.percorso[-1]
        stato.percorso[-1] = _Titolo(ultimo_titolo.livello, unito)
        if stato.escluso_fino_a is None and _SEZIONI_ESCLUSE.match(unito):
            stato.escluso_fino_a = ultimo_titolo.livello
    precedente.testo = unisci_righe(precedente.testo, riga.testo)
    precedente.y1 = riga.y1
    return True


def estrai(corpus: Corpus, cartella_pdf: Path) -> list[Blocco]:
    """Tutti i blocchi del corpus, documento per documento."""
    blocchi = []
    for documento in corpus.documenti:
        blocchi += estrai_documento(documento, corpus, cartella_pdf / documento.file)
    return blocchi


def main() -> None:
    parser = argparse.ArgumentParser(description="Stampa i blocchi estratti da alcune pagine, per il confronto con il PDF.")
    parser.add_argument("--pagine", nargs="+", required=True, help="documento:pagina_pdf, es. lg:184 dossier:863")
    argomenti = parser.parse_args()
    richieste: dict[str, set[int]] = {}
    for voce in argomenti.pagine:
        doc, numero = voce.split(":")
        richieste.setdefault(doc, set()).add(int(numero))
    corpus = carica_corpus()
    cartella = Impostazioni.da_ambiente().cartella_pdf
    for doc_id, pagine in richieste.items():
        documento = corpus.documento(doc_id)
        for b in estrai_documento(documento, corpus, cartella / documento.file):
            if b.pagina_pdf in pagine:
                print(f"--- {b.documento} p.{b.pagina} (pdf {b.pagina_pdf}) {b.tipo} | {b.direttiva} | {' › '.join(b.percorso_sezione) or '(' + b.sezione + ')'}")
                print(b.testo)
                print()


if __name__ == "__main__":
    main()
