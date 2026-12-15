"""Numerazione dei passaggi e verifica delle citazioni (specifica del grafo, punti 3 e 5; consegna 1.1.5)."""

from agente.fonti import LUNGHEZZA_ESTRATTO, applica_citazioni, numera_passaggi, togli_citazioni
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


# Nomi di strumenti e codici di esito tra parentesi quadre (correzione dopo le prove del 2/12 e del
# 5/12 con LM Studio: il modello aveva scritto [nessun_risultato] e [verifica_allergeni] come se
# fossero citazioni). Vengono tolti dal testo ma non finiscono in citazioni_scartate.


def test_nome_di_strumento_tra_parentesi_tolto_dal_testo():
    testo = "La frutta a guscio risulta presente [verifica_allergeni]."

    assert applica_citazioni(testo, registro_con(passaggio("A"))) == (
        "La frutta a guscio risulta presente.", [], [],
    )


def test_codice_di_esito_tra_parentesi_tolto_dal_testo():
    testo = "I documenti non contengono passaggi pertinenti [nessun_risultato]."

    assert applica_citazioni(testo, Registro()) == (
        "I documenti non contengono passaggi pertinenti.", [], [],
    )


def test_tutti_i_nomi_di_strumenti_e_i_codici_dei_contratti_tolti():
    nomi = [
        "cerca_linee_guida", "cerca_prodotto", "verifica_allergeni", "confronta_prodotti",
        "nessun_prodotto", "nessun_risultato", "troppe_corrispondenze", "parametri_non_validi",
        "prodotto_inesistente", "direttiva_inesistente", "indice_non_pronto", "errore_interno",
        "strumento_non_disponibile", "richiesta_non_valida", "modello_non_raggiungibile", "tempo_scaduto",
    ]
    for nome in nomi:
        assert applica_citazioni(f"Testo [{nome}].", Registro()) == ("Testo.", [], []), nome


# 5/12, caso 10 ("Gli Oreo contengono latte?"): il modello ha scritto "[tracce]" come se fosse una
# citazione. Gli esiti di verifica_allergeni (prodotti.md) si tolgono come i codici di esito.


def test_esiti_degli_allergeni_tra_parentesi_tolti():
    for esito in ["presente", "tracce", "assente", "non verificabile"]:
        assert applica_citazioni(f"Latte: può contenere tracce [{esito}].", Registro()) == (
            "Latte: può contenere tracce.", [], [],
        ), esito


def test_elenco_di_nomi_e_nome_tra_apici_inversi_tolti():
    testo = "Ho cercato [cerca_prodotto, verifica_allergeni] e [`nessun_prodotto`]."

    assert applica_citazioni(testo, Registro()) == ("Ho cercato e.", [], [])


def test_altre_parole_tra_parentesi_restano():
    testo = "Vedi [nota], [verifica allergeni], [cerca_ricette] e [Verifica_Allergeni]."

    assert applica_citazioni(testo, Registro()) == (testo, [], [])


def test_nomi_tolti_insieme_a_citazioni_valide_e_codici_a_barre():
    registro = registro_con(passaggio("A"))

    testo, fonti, scartate = applica_citazioni(
        "Il prodotto [8076809573252] contiene frutta a guscio [verifica_allergeni]. "
        "Meno zuccheri [1] [cerca_linee_guida]; altro [5].",
        registro,
    )

    assert testo == "Il prodotto [8076809573252] contiene frutta a guscio. Meno zuccheri [1]; altro."
    assert [f.numero for f in fonti] == [1]
    assert scartate == [5]


# --- Citazioni tolte dalle risposte vecchie della cronologia -----------------------------------

def test_togli_citazioni_toglie_numeri_singoli_ed_elenchi_con_lo_spazio_prima():
    assert togli_citazioni("Meno zuccheri [1] e meno sale [2, 3].") == "Meno zuccheri e meno sale."


def test_togli_citazioni_lascia_i_codici_a_barre():
    testo = "Il prodotto [8076809513388] contiene latte."

    assert togli_citazioni(testo) == testo
