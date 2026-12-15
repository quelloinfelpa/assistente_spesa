"""Estrazione del testo (specifica §3.1).

I test marcati `pdf` leggono i PDF veri in dati/ (scaricati con `uv run mcp-linee-guida-scarica`) e sono
saltati se mancano. L'estrazione completa dura qualche minuto (rilevamento delle tabelle): si fa una
volta sola per sessione. Per i soli test veloci: `uv run pytest -m "not pdf"`.
"""

import pytest

from mcp_linee_guida.configurazione import Impostazioni, carica_corpus
from mcp_linee_guida.direttive import DIRETTIVE
from mcp_linee_guida.estrai import (
    correggi_glifi,
    direttiva_dal_titolo,
    estrai_documento,
    normalizza_titolo,
    tabella_markdown,
    unisci_righe,
)

# --- funzioni pure, senza PDF ---


@pytest.mark.parametrize(
    ("grezzo", "atteso"),
    [
        ("COME COMPORTARSI ", "Come comportarsi"),
        ("1.3  ZUCCHERI E SALUTE", "1.3 Zuccheri e salute"),
        ("4.\tPORZIONI STANDARD E FREQUENZE DI CONSUMO", "4. Porzioni standard e frequenze di consumo"),
        ("1.2.2 Zuccheri Totali ", "1.2.2 Zuccheri Totali"),  # non tutto maiuscolo: com'è scritto
        ("Ripartizione giornaliera dei pasti", "Ripartizione giornaliera dei pasti"),
        ("ϭ͘  Bilancio idrico", "1. Bilancio idrico"),
    ],
)
def test_normalizza_titolo(grezzo, atteso):
    assert normalizza_titolo(grezzo) == atteso


def test_correggi_glifi():
    assert correggi_glifi("ϰ. BEVI") == "4. BEVI"
    assert correggi_glifi("Tabella 4.2 Ͳ Contenuto") == "Tabella 4.2 - Contenuto"
    assert correggi_glifi("acido α-linolenico, 2 μg") == "acido α-linolenico, 2 μg"  # il greco vero resta


@pytest.mark.parametrize(
    ("titolo", "atteso"),
    [
        ("6. ZUCCHERI, DOLCI E BEVANDE ZUCCHERATE: MENO È MEGLIO", "zuccheri"),
        ("ϰ. BEVI OGNI GIORNO ACQUA IN ABBONDANZA", "acqua"),
        ("10. CONSIGLI SPECIALI PER…", "consigli_speciali"),
        ("11. ATTENTI ALLE DIETE E ALL’USO DEGLI INTEGRATORI SENZA BASI SCIENTIFICHE", "diete_integratori"),
    ],
)
def test_direttiva_dal_titolo(titolo, atteso):
    assert direttiva_dal_titolo(titolo) == atteso


def test_direttiva_sconosciuta():
    with pytest.raises(ValueError):
        direttiva_dal_titolo("14. MANGIA LE STELLE")


@pytest.mark.parametrize(
    ("prima", "dopo", "atteso"),
    [
        ("la popolazione sana e so-", "no strumenti", "la popolazione sana e sono strumenti"),
        ("nel lie­", "vito", "nel lievito"),
        ("psico-", "Fisico", "psico-Fisico"),
        ("fine riga", "inizio", "fine riga inizio"),
    ],
)
def test_unisci_righe(prima, dopo, atteso):
    assert unisci_righe(prima, dopo) == atteso


def test_tabella_markdown_toglie_righe_e_colonne_vuote():
    righe = [["Alimento", None, "Porzione"], [None, None, None], ["pane", "", "50 g"], ["latte\nintero", None, "125 ml"]]
    assert tabella_markdown(righe) == "| Alimento | Porzione |\n|---|---|\n| pane | 50 g |\n| latte intero | 125 ml |"


# --- pagine reali (valori verificati sui PDF il 2026-12-01) ---

CORPUS = carica_corpus()
CARTELLA = Impostazioni.da_ambiente().cartella_pdf


def _presente(doc_id: str) -> bool:
    return (CARTELLA / CORPUS.documento(doc_id).file).exists()


@pytest.fixture(scope="session")
def blocchi_lg():
    if not _presente("lg"):
        pytest.skip("PDF delle Linee guida non scaricato (uv run mcp-linee-guida-scarica)")
    documento = CORPUS.documento("lg")
    return estrai_documento(documento, CORPUS, CARTELLA / documento.file)


@pytest.fixture(scope="session")
def blocchi_dossier():
    if not _presente("dossier"):
        pytest.skip("PDF del Dossier non scaricato (uv run mcp-linee-guida-scarica)")
    documento = CORPUS.documento("dossier")
    return estrai_documento(documento, CORPUS, CARTELLA / documento.file)


def della_pagina(blocchi, pagina_pdf):
    return [b for b in blocchi if b.pagina_pdf == pagina_pdf]


@pytest.mark.pdf
def test_lg_tutte_le_direttive(blocchi_lg):
    assert {b.direttiva for b in blocchi_lg} - {None} == set(DIRETTIVE)


@pytest.mark.pdf
def test_lg_parti_introduttive_senza_direttiva(blocchi_lg):
    primo = blocchi_lg[0]
    assert primo.pagina == 11
    assert primo.direttiva is None
    assert primo.sezione == "Presentazione"


@pytest.mark.pdf
def test_lg_pagina_146(blocchi_lg):
    blocchi = della_pagina(blocchi_lg, 146)
    assert blocchi and all(b.direttiva == "consigli_speciali" for b in blocchi)
    assert all(b.pagina == 145 for b in blocchi)
    assert any("Come comportarsi" in b.percorso_sezione for b in blocchi)
    # il testo prima del primo titolo di sezione ha come sezione il titolo della direttiva
    assert blocchi[0].sezione == "10. Consigli speciali per…"


@pytest.mark.pdf
def test_lg_pagina_184_elenco(blocchi_lg):
    blocchi = della_pagina(blocchi_lg, 184)
    voci = [b for b in blocchi if b.tipo == "voce_elenco"]
    assert len(voci) == 9
    assert all(b.direttiva == "diete_integratori" and b.sezione == "Come comportarsi" for b in blocchi)
    assert voci[0].testo.startswith("Affidati sempre a personale qualificato")
    assert "consultando anche il tuo medico" in voci[0].testo  # righe riunite senza il simbolo dell'elenco


@pytest.mark.pdf
@pytest.mark.parametrize("pagina", [52, 204])
def test_lg_come_comportarsi_in_riquadro_o_senza_grassetto(blocchi_lg, pagina):
    # pagina 52: riquadro letto come tabella a una colonna; pagina 204: titolo non in grassetto
    assert any(b.sezione == "Come comportarsi" and b.tipo == "voce_elenco" for b in della_pagina(blocchi_lg, pagina))


@pytest.mark.pdf
def test_lg_pagina_140_tabella_non_diventa_titoli(blocchi_lg):
    blocchi = della_pagina(blocchi_lg, 140)
    assert any(b.tipo == "tabella" and "Dolci e snack" in b.testo and b.testo.startswith("Tabella 9.3") for b in blocchi)
    titoli = {t for b in blocchi_lg for t in b.percorso_sezione}
    assert not {"Dolci e snack", "Bevande alcoliche", "Occasionale"} & titoli


@pytest.mark.pdf
def test_lg_elenco_allergeni_con_trattino(blocchi_lg):
    voci = [b for b in della_pagina(blocchi_lg, 210) if b.tipo == "voce_elenco"]
    assert len(voci) >= 9
    assert voci[-1].testo == "Lupini e prodotti contenenti lupini"
    assert all(b.sezione == "Gestione e comunicazione degli allergeni" for b in voci)


@pytest.mark.pdf
def test_dossier_titolo_con_seconda_riga_minuscola(blocchi_dossier):
    blocchi = della_pagina(blocchi_dossier, 677)
    assert blocchi[-1].sezione.endswith("micronutrienti e sostanze bioattive apportate")
    assert all(b.tipo == "paragrafo" for b in blocchi)  # "(Glycine max" non è una voce di elenco


@pytest.mark.pdf
@pytest.mark.parametrize("pagina", [868, 869, 870])
def test_dossier_intestazione_delle_pagine_orizzontali(blocchi_dossier, pagina):
    assert not any("CAPITOLO 7" in b.testo or b.testo == "ZUCCHERI ED EDULCORANTI NATURALI E SINTETICI"
                   for b in della_pagina(blocchi_dossier, pagina))


@pytest.mark.pdf
def test_dossier_pagina_863(blocchi_dossier):
    blocchi = della_pagina(blocchi_dossier, 863)
    sezioni = {b.sezione for b in blocchi}
    assert {"1.2.2 Zuccheri Totali", "1.2.3 Zuccheri Liberi"} <= sezioni
    assert all(b.direttiva == "zuccheri" and b.pagina == 863 for b in blocchi)
    assert not any("CAPITOLO 7" in b.testo or b.testo.strip() == "863" for b in blocchi)


@pytest.mark.pdf
def test_dossier_pagina_864_livelli(blocchi_dossier):
    blocco = next(b for b in della_pagina(blocchi_dossier, 864) if b.sezione == "1.3 Zuccheri e salute")
    # 1.3 non sta sotto 1.2.x: è allo stesso livello di 1.2, dentro il titolo di capitolo
    assert blocco.percorso_sezione == ("1. Carboidrati e zuccheri: definizioni", "1.3 Zuccheri e salute")


@pytest.mark.pdf
def test_dossier_titolo_su_due_righe(blocchi_dossier):
    blocco = della_pagina(blocchi_dossier, 1117)[0]
    assert blocco.percorso_sezione[0] == "4. Porzioni standard e frequenze di consumo"


@pytest.mark.pdf
@pytest.mark.parametrize("pagina", [1415, 1445])
def test_dossier_parti_limitate_a_una_sezione(blocchi_dossier, pagina):
    # 1415: fine della §6 del cap. 12, prima del titolo "7."; 1445: inizio della §9.
    assert della_pagina(blocchi_dossier, pagina) == []


@pytest.mark.pdf
def test_dossier_paragrafo_7(blocchi_dossier):
    blocchi = della_pagina(blocchi_dossier, 1416)
    assert blocchi and blocchi[0].percorso_sezione[0] == "7. Allergie e intolleranze alimentari"


@pytest.mark.pdf
@pytest.mark.parametrize("pagina", [706, 930, 978])
def test_dossier_bibliografie_escluse(blocchi_dossier, pagina):
    assert della_pagina(blocchi_dossier, pagina) == []


@pytest.mark.pdf
def test_dossier_niente_sommari_e_bibliografie(blocchi_dossier):
    assert not any(t.lower().startswith(("sommario", "bibliografia", "sitografia")) for b in blocchi_dossier for t in b.percorso_sezione)


@pytest.mark.pdf
def test_dossier_tabella_porzioni(blocchi_dossier):
    tabelle = [b for b in blocchi_dossier if b.tipo == "tabella" and b.pagina_pdf == 1124]
    assert tabelle and "Porzione standard" in tabelle[0].testo


@pytest.mark.pdf
def test_dossier_direttiva_della_parte(blocchi_dossier):
    for b in blocchi_dossier:
        parte = CORPUS.parte_della_pagina(b.pagina)
        assert parte is not None and b.direttiva == parte.direttiva, (b.pagina, b.direttiva)


@pytest.mark.pdf
def test_nessun_blocco_vuoto(blocchi_lg, blocchi_dossier):
    for b in blocchi_lg + blocchi_dossier:
        assert b.testo.strip() and b.sezione
        assert b.tipo in {"paragrafo", "voce_elenco", "tabella"}
