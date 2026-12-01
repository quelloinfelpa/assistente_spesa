"""Motore provvisorio dello scheletro: passaggi fissi, ma nel formato del contratto."""

from mcp_linee_guida.direttive import DIRETTIVE, DOCUMENTO_DOSSIER, DOCUMENTO_LINEE_GUIDA
from mcp_linee_guida.motore_fisso import PASSAGGI, MotoreFisso
from mcp_linee_guida.ricerca import CAMPI_PASSAGGIO

CAMPI_SENZA_PUNTEGGIO = set(CAMPI_PASSAGGIO) - {"punteggio"}


def test_passaggi_minimi_per_l_integrazione():
    assert len(PASSAGGI) >= 3
    assert any(p["direttiva"] == "zuccheri" for p in PASSAGGI)
    assert any(p["direttiva"] == "sale" for p in PASSAGGI)
    assert any(p["documento"] == DOCUMENTO_DOSSIER for p in PASSAGGI)


def test_passaggi_nel_formato_del_contratto_e_dichiarati_finti():
    for p in PASSAGGI:
        assert set(p) == CAMPI_SENZA_PUNTEGGIO
        assert p["testo"].startswith("[PASSAGGIO DI PROVA]")
        assert p["documento"] in {DOCUMENTO_LINEE_GUIDA, DOCUMENTO_DOSSIER}
        assert p["titolo_direttiva"] == DIRETTIVE[p["direttiva"]].titolo
        assert isinstance(p["pagina"], int)
        assert "#page=" in p["url"]
    assert len({p["id"] for p in PASSAGGI}) == len(PASSAGGI)


def test_sempre_pronto():
    assert MotoreFisso().pronto()


def test_filtro_per_direttiva():
    candidati = MotoreFisso().cerca("zuccheri", "sale", 10)
    assert candidati
    assert {c.passaggio["direttiva"] for c in candidati} == {"sale"}


def test_ordine_decrescente_e_limite():
    candidati = MotoreFisso().cerca("zuccheri", None, 2)
    assert len(candidati) == 2
    assert candidati[0].punteggio >= candidati[1].punteggio
    assert candidati[0].passaggio["direttiva"] == "zuccheri"


def test_punteggio_deterministico():
    assert MotoreFisso().cerca("sale al giorno", None, 5) == MotoreFisso().cerca("sale al giorno", None, 5)


def test_tiramisu_ha_punteggi_bassi():
    # Serve a provare `nessun_risultato` in integrazione con le soglie provvisorie del server (0,3).
    assert all(c.punteggio < 0.3 for c in MotoreFisso().cerca("ricetta del tiramisù", None, 10))
