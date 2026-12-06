from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from knirkefritt_app.innstillinger import STANDARD, Tilstand
from knirkefritt_app.profil import aktiv_strekning, neste_vindusgrense, velg_strekning

TZ = ZoneInfo("Europe/Oslo")


def t(dag: int, klokke: str) -> datetime:
    """dag 7 = mandag 7. desember 2026."""
    h, m = map(int, klokke.split(":"))
    return datetime(2026, 12, dag, h, m, tzinfo=TZ)


@pytest.mark.parametrize("tid, strekning, modus, vindu", [
    (t(8, "07:50"), "brakeroya-oslo", "auto", "morgen"),        # tirsdag morgen
    (t(8, "15:30"), "oslo-brakeroya", "auto", "ettermiddag"),   # tirsdag ettermiddag
    (t(8, "04:30"), "brakeroya-oslo", "auto", "morgen"),        # før første vindu: neste vindu
    (t(12, "12:00"), "brakeroya-oslo", "siste", None),          # lørdag: sist valgte (standard: første)
])
def test_aktiv_strekning(tid, strekning, modus, vindu):
    aktiv = aktiv_strekning(STANDARD, Tilstand(), tid)
    assert (aktiv.strekning_id, aktiv.modus, aktiv.vindu) == (strekning, modus, vindu)


def test_manuelt_valg_varer_til_neste_vindu():
    tilstand = velg_strekning(STANDARD, Tilstand(), "brakeroya-oslo", t(8, "15:30"))
    assert tilstand.overstyring.gyldig_til == t(8, "23:59")

    aktiv = aktiv_strekning(STANDARD, tilstand, t(8, "16:00"))
    assert (aktiv.strekning_id, aktiv.modus) == ("brakeroya-oslo", "manuell")

    # Neste morgen er det auto igjen
    aktiv = aktiv_strekning(STANDARD, tilstand, t(9, "07:50"))
    assert aktiv.modus == "auto"


def test_manuelt_valg_i_helgen_varer_til_mandag():
    assert neste_vindusgrense(STANDARD, t(12, "12:00")) == t(14, "05:00")


def test_helg_husker_siste_valgte():
    tilstand = velg_strekning(STANDARD, Tilstand(), "oslo-brakeroya", t(11, "16:00"))
    aktiv = aktiv_strekning(STANDARD, tilstand, t(12, "12:00"))  # lørdag, overstyring utløpt
    assert (aktiv.strekning_id, aktiv.modus) == ("oslo-brakeroya", "siste")


def test_auto_fjerner_overstyring():
    tilstand = velg_strekning(STANDARD, Tilstand(), "oslo-brakeroya", t(8, "07:50"))
    tilstand = velg_strekning(STANDARD, tilstand, None, t(8, "07:51"))
    assert aktiv_strekning(STANDARD, tilstand, t(8, "07:52")).modus == "auto"


def test_rask_gangtid_kan_ikke_vaere_tregere_enn_vanlig():
    from knirkefritt_app.innstillinger import Strekning
    s = Strekning(id="x", fra="a", fra_navn="A", til="b", til_navn="B", gangtid_min=10, gangtid_rask_min=15)
    assert s.gangtid_rask_min == 10
    assert Strekning(id="x", fra="a", fra_navn="A", til="b", til_navn="B", gangtid_min=12).gangtid_rask_min == 12


def test_valg_husker_retning_per_par():
    tilstand = velg_strekning(STANDARD, Tilstand(), "oslo-brakeroya", t(8, "15:30"))
    par = STANDARD.strekning("oslo-brakeroya").par
    assert tilstand.sist_brukt == {par: "oslo-brakeroya"}
