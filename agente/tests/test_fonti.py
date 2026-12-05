"""Numerazione dei passaggi e verifica delle citazioni (specifica del grafo, punti 3 e 5; consegna 1.1.5)."""

from agente.fonti import LUNGHEZZA_ESTRATTO, applica_citazioni, numera_passaggi
from agente.modelli import Fonte
from agente.registro import Registro

DOCUMENTO = "Linee guida per una sana alimentazione (CREA, 2018)"


def passaggio(id, testo="Limita il consumo di zuccheri semplici.", **altri):
    p = {
        "id": id,
        "testo": testo,
        "documento": DOCUMENTO,
        "direttiva": "zuccheri",
        "titolo_direttiva": "Zuccheri, dolci e bevande zuccherate: meno è meglio",
        "sezione": "Come comportarsi",
        "pagina": 187,
        "punteggio": 0.71,
        "url": "https://esempio.it/lg.pdf#page=189",
    }
    p.update(altri)
    return p


def risultato(*passaggi):
    return {"esito": "ok", "dati": {"direttiva": None, "passaggi": list(passaggi)}}


def registro_con(*passaggi):
    registro = Registro()
    numera_passaggi(registro, risultato(*passaggi))
    return registro


def test_numera_da_1_e_riusa_il_numero_per_lo_stesso_id():
    registro = Registro()

    primo = numera_passaggi(registro, risultato(passaggio("A"), passaggio("B")))
    secondo = numera_passaggi(registro, risultato(passaggio("B"), passaggio("C")))

    assert [p["numero"] for p in primo["dati"]["passaggi"]] == [1, 2]
    assert [p["numero"] for p in secondo["dati"]["passaggi"]] == [2, 3]
    assert registro.numeri_per_id == {"A": 1, "B": 2, "C": 3}
    assert sorted(registro.passaggi) == [1, 2, 3]


def test_numera_non_modifica_il_risultato_originale():
    originale = risultato(passaggio("A"))

    numera_passaggi(Registro(), originale)

    assert "numero" not in originale["dati"]["passaggi"][0]


def test_citazione_valida_diventa_fonte_con_i_campi_del_passaggio():
    registro = registro_con(passaggio("A"))

    testo, fonti, scartate = applica_citazioni("Meno zuccheri [1].", registro)

    assert testo == "Meno zuccheri [1]."
    assert scartate == []
    assert fonti == [Fonte(
        numero=1,
        documento=DOCUMENTO,
        direttiva="Zuccheri, dolci e bevande zuccherate: meno è meglio",
        sezione="Come comportarsi",
        pagina=187,
        url="https://esempio.it/lg.pdf#page=189",
        estratto="Limita il consumo di zuccheri semplici.",
    )]


def test_citazione_inesistente_tolta_e_scartata():
    testo, fonti, scartate = applica_citazioni("Limita gli zuccheri [9].", registro_con(passaggio("A")))

    assert testo == "Limita gli zuccheri."
    assert fonti == []
    assert scartate == [9]


def test_citazione_multipla_tiene_solo_i_numeri_validi():
    registro = registro_con(passaggio("A"), passaggio("B"))

    testo, fonti, scartate = applica_citazioni("Testo [1, 9, 2].", registro)

    assert testo == "Testo [1, 2]."
    assert [f.numero for f in fonti] == [1, 2]
    assert scartate == [9]


def test_stesso_passaggio_citato_piu_volte_compare_una_volta():
    registro = registro_con(passaggio("A"), passaggio("B"))

    testo, fonti, scartate = applica_citazioni("Prima [1]. Poi [2, 1]. Ancora [7] e [7].", registro)

    assert testo == "Prima [1]. Poi [2, 1]. Ancora e."
    assert [f.numero for f in fonti] == [1, 2]
    assert scartate == [7]


def test_estratto_tagliato_a_parola_intera_con_puntini():
    lungo = " ".join(["zuccheri"] * 40)  # 359 caratteri
    registro = registro_con(passaggio("A", testo=lungo))

    _, fonti, _ = applica_citazioni("[1]", registro)

    estratto = fonti[0].estratto
    assert estratto.endswith("…")
    corpo = estratto[:-1]
    assert len(corpo) <= LUNGHEZZA_ESTRATTO
    assert lungo.startswith(corpo)
    assert lungo[len(corpo)] == " "  # il taglio cade tra due parole


def test_estratto_corto_resta_intero():
    _, fonti, _ = applica_citazioni("[1]", registro_con(passaggio("A", testo="Bevi acqua.")))

    assert fonti[0].estratto == "Bevi acqua."


def test_direttiva_null_resta_null():
    registro = registro_con(passaggio("A", direttiva=None, titolo_direttiva=None, url=None))

    _, fonti, _ = applica_citazioni("[1]", registro)

    assert fonti[0].direttiva is None
    assert fonti[0].url is None


def test_testo_senza_citazioni_invariato():
    testo = "Nessuna fonte qui, solo [testo] tra parentesi."

    assert applica_citazioni(testo, registro_con(passaggio("A"))) == (testo, [], [])


# Citazioni solo con numeri di 1-3 cifre (correzione dopo le prove del 2/12 con LM Studio: il modello
# aveva scritto il codice a barre tra parentesi quadre, finito per errore in citazioni_scartate).


def test_codice_a_barre_tra_parentesi_resta_nel_testo_e_non_e_scartato():
    testo = "Biscotti frollini [8076809513388]: frutta a guscio non verificabile."

    assert applica_citazioni(testo, registro_con(passaggio("A"))) == (testo, [], [])


def test_numero_di_quattro_cifre_non_e_una_citazione():
    testo = "Vedi il lotto [1234]."

    assert applica_citazioni(testo, registro_con(passaggio("A"))) == (testo, [], [])


def test_citazione_di_due_cifre_valida():
    registro = registro_con(*[passaggio(f"P{i}") for i in range(12)])

    testo, fonti, scartate = applica_citazioni("Meno zuccheri [12].", registro)

    assert testo == "Meno zuccheri [12]."
    assert [f.numero for f in fonti] == [12]
    assert scartate == []


def test_citazione_di_tre_cifre_inesistente_scartata():
    testo, fonti, scartate = applica_citazioni("Limita gli zuccheri [999].", registro_con(passaggio("A")))

    assert testo == "Limita gli zuccheri."
    assert fonti == []
    assert scartate == [999]


def test_caso_misto_codice_a_barre_citazioni_valide_e_non_valide():
    registro = registro_con(passaggio("A"), passaggio("B"), passaggio("C"))

    testo, fonti, scartate = applica_citazioni(
        "Il prodotto [8076809513388] ha molti zuccheri [1]. Le linee guida [2, 3] consigliano meno [999].",
        registro,
    )

    assert testo == "Il prodotto [8076809513388] ha molti zuccheri [1]. Le linee guida [2, 3] consigliano meno."
    assert [f.numero for f in fonti] == [1, 2, 3]
    assert scartate == [999]
