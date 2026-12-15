"""Chunking (specifica §3.3) con blocchi costruiti a mano e un contatore di parole al posto del tokenizer."""

import pytest

from mcp_linee_guida.configurazione import carica_corpus
from mcp_linee_guida.direttive import DIRETTIVE, DOCUMENTO_DOSSIER, DOCUMENTO_LINEE_GUIDA
from mcp_linee_guida.estrai import Blocco
from mcp_linee_guida.frammenta import MINIMO, conta_parole, frammenta, frasi

CORPUS = carica_corpus()
SEZ_A = ("1. Quali e quanti zuccheri?",)
SEZ_B = ("2. Zucchero e salute",)


def blocco(testo, tipo="paragrafo", percorso=SEZ_A, pagina=90, documento="lg", direttiva="zuccheri"):
    return Blocco(
        documento=documento,
        tipo=tipo,
        testo=testo,
        pagina=pagina,
        pagina_pdf=pagina + (1 if documento == "lg" else 0),
        direttiva=direttiva,
        percorso_sezione=percorso,
        sezione=percorso[-1] if percorso else "x",
    )


def parole(n, parola="zucchero"):
    """Frase di n parole, con l'iniziale maiuscola e il punto finale."""
    return " ".join([parola.capitalize()] + [parola] * (n - 2)) + " fine."


def tagli(blocchi, dimensione=100, massimo=130):
    return frammenta(blocchi, CORPUS, conta_parole, dimensione, massimo)


def test_frasi():
    assert frasi("Prima frase. Seconda frase! Terza (Rossi et al., 2005) qui. «Quarta».") == [
        "Prima frase.", "Seconda frase!", "Terza (Rossi et al., 2005) qui.", "«Quarta»."
    ]


def test_mai_due_sezioni_nello_stesso_frammento():
    blocchi = [blocco(parole(40)), blocco(parole(40), percorso=SEZ_B), blocco(parole(40))]
    risultato = tagli(blocchi)
    assert [f.percorso_sezione for f in risultato] == [SEZ_A, SEZ_B, SEZ_A]


def test_paragrafi_raggruppati_fino_alla_dimensione():
    risultato = tagli([blocco(parole(45)) for _ in range(5)])
    assert all(conta_parole(f.testo) <= 130 for f in risultato)
    assert len(risultato) >= 3
    assert conta_parole(risultato[0].testo) == 90  # due paragrafi da 45


def test_paragrafo_oltre_il_massimo_diviso_tra_frasi():
    lungo = " ".join(parole(20, f"p{i}") for i in range(15))  # 300 parole, 15 frasi
    risultato = tagli([blocco(lungo)])
    assert len(risultato) >= 3
    for f in risultato:
        assert conta_parole(f.testo) <= 130
        assert f.testo.endswith("fine.")  # tagli solo a fine frase


def test_sovrapposizione_con_paragrafo_breve():
    breve = parole(12, "breve")  # entro il 15% di 100
    risultato = tagli([blocco(parole(80)), blocco(breve), blocco(parole(80, "altro"))])
    assert risultato[0].testo.endswith(breve)
    assert risultato[1].testo.startswith(breve)


def test_sovrapposizione_con_ultime_frasi_di_un_paragrafo_lungo():
    finale = parole(10, "coda")
    lungo = parole(30, "testa") + " " + parole(30, "mezzo") + " " + finale
    risultato = tagli([blocco(parole(20)), blocco(lungo), blocco(parole(80, "dopo"))])
    assert risultato[1].testo.startswith(finale)
    assert not risultato[1].testo.startswith("Mezzo")


def test_sovrapposizione_omessa_se_supera_il_massimo():
    finale = parole(12, "coda")
    risultato = tagli([blocco(parole(90)), blocco(finale), blocco(parole(125, "grande"))])
    assert all(conta_parole(f.testo) <= 130 for f in risultato)
    assert risultato[-1].testo.startswith("Grande")


def test_voci_di_elenco_insieme_con_la_frase_introduttiva():
    introduzione = "Ecco cosa fare:"
    blocchi = [blocco(parole(70))] + [blocco(introduzione)] + [blocco(parole(12, f"v{i}"), "voce_elenco") for i in range(6)]
    risultato = tagli(blocchi)
    elenco = next(f for f in risultato if f.tipo == "elenco")
    assert elenco.testo.startswith(introduzione)
    assert elenco.testo.count("\n- ") == 6 and "- V0" in elenco.testo  # tutte e sei le voci insieme
    assert introduzione not in risultato[0].testo


def test_introduzione_resta_se_con_la_prima_voce_supererebbe_il_massimo():
    blocchi = [blocco(parole(60)), blocco("Ecco cosa fare:"), blocco(parole(128, "lunga"), "voce_elenco")]
    assert all(conta_parole(f.testo) <= 130 for f in tagli(blocchi))


def test_tabella_da_sola_con_didascalia():
    tabella = "Tabella 1 - Porzioni\n\n| Alimento | Porzione |\n|---|---|\n| pane | 50 g |"
    risultato = tagli([blocco(parole(40)), blocco(tabella, "tabella"), blocco(parole(40))])
    assert [f.tipo for f in risultato] == ["testo", "tabella", "testo"]
    assert risultato[1].testo == tabella


def test_tabella_troppo_grande_divisa_per_righe_con_intestazione():
    righe = "\n".join(f"| alimento{i} | {i} g di questo e di quello |" for i in range(60))
    tabella = f"Tabella 2 - Lunga\n\n| Alimento | Porzione |\n|---|---|\n{righe}"
    risultato = [f for f in tagli([blocco(tabella, "tabella")]) if f.tipo == "tabella"]
    assert len(risultato) > 1
    for f in risultato:
        assert f.testo.startswith("Tabella 2 - Lunga\n\n| Alimento | Porzione |\n|---|---|")
        assert conta_parole(f.testo) <= 130


def test_frammento_troppo_corto_unito_al_precedente():
    risultato = tagli([blocco(parole(95)), blocco(parole(10, "corto"))])
    assert len(risultato) == 1
    assert "corto" in risultato[0].testo


def test_frammento_corto_da_solo_se_unico_nella_sezione():
    risultato = tagli([blocco(parole(95)), blocco(parole(10, "corto"), percorso=SEZ_B)])
    assert len(risultato) == 2
    assert conta_parole(risultato[1].testo) < MINIMO


def test_id_pagine_ordine_e_tipo():
    blocchi = [blocco(parole(80), pagina=90), blocco(parole(80), pagina=91), blocco(parole(15, "v"), "voce_elenco", pagina=91)]
    a, b = tagli(blocchi), tagli(blocchi)
    assert [f.id for f in a] == [f.id for f in b]  # stabile tra due esecuzioni
    assert a[0].id == "lg-p0090-01"
    assert [f.ordine for f in a] == list(range(len(a)))
    assert a[0].pagina == 90 and a[0].pagina_fine == 90
    assert a[-1].pagina_fine == 91
    assert len({f.id for f in a}) == len(a)


def test_campi_del_contratto_e_url():
    [f] = tagli([blocco(parole(40), pagina=90)])
    assert f.documento == DOCUMENTO_LINEE_GUIDA
    assert f.titolo_direttiva == DIRETTIVE["zuccheri"].titolo
    assert f.sezione == "1. Quali e quanti zuccheri?"
    assert f.url == CORPUS.documento("lg").indirizzi[0] + "#page=91"
    assert set(f.payload()) == {
        "id", "testo", "documento", "direttiva", "titolo_direttiva", "sezione", "percorso_sezione",
        "pagina", "pagina_fine", "url", "tipo", "ordine",
    }


def test_testo_per_l_embedding_separato_dal_testo():
    [f] = tagli([blocco(parole(40))])
    assert f.testo_embedding == f"title: {DIRETTIVE['zuccheri'].titolo} › 1. Quali e quanti zuccheri? | text: {f.testo}"
    assert not f.testo.startswith("title:")


def test_senza_direttiva_il_titolo_e_il_documento():
    [f] = tagli([blocco(parole(40), percorso=("Presentazione",), direttiva=None)])
    assert f.testo_embedding.startswith(f"title: {DOCUMENTO_LINEE_GUIDA} › Presentazione | text: ")
    assert f.titolo_direttiva is None


def test_dossier():
    [f] = tagli([blocco(parole(40), documento="dossier", pagina=863, percorso=("1.2.3 Zuccheri Liberi",))])
    assert f.id == "dossier-p0863-01"
    assert f.documento == DOCUMENTO_DOSSIER
    assert f.url.endswith("#page=863")


@pytest.mark.parametrize("dimensione", [250, 400])
def test_massimo_predefinito(dimensione):
    risultato = frammenta([blocco(" ".join(parole(25, f"f{i}") for i in range(40)))], CORPUS, conta_parole, dimensione)
    assert max(conta_parole(f.testo) for f in risultato) <= round(dimensione * 1.25)
