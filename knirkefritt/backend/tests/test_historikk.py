from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from knirkefritt_app.entur import kodeomraader
from knirkefritt_app.historikk import Omraade, for_strekning, oppdater, treff

TZ = ZoneInfo("Europe/Oslo")
R13 = "VYG:Line:R13"
KL = lambda k: datetime.fromisoformat(f"2026-12-11T{k}:00+01:00")  # noqa: E731
BRA_OSL = Omraade(id="bra-osl", fra="BRA", til="OSL", linjer={R13}, stopp={"BRA", "SKO", "OSL"})
OMR = [BRA_OSL]


def sit(sid, tittel, versjon=1, tid="17:09", tekst=None, linje=R13):
    return {"id": sid, "version": versjon, "creationTime": "2026-12-11T17:09:00+01:00",
            "versionedAtTime": f"2026-12-11T{tid}:00+01:00",
            "summary": [{"value": tittel, "language": "no"}],
            "description": [{"value": tekst, "language": "no"}] if tekst else [],
            "affects": [{"line": {"id": linje}}]}


def tur(*stopp, start="10:05", linje="R13"):
    """Et tog som stopper på `stopp` med 3 minutter mellom hver."""
    h, m = map(int, start.split(":"))
    return {"line": {"id": f"VYG:Line:{linje}", "publicCode": linje},
            "passingTimes": [{"departure": {"time": f"{h + (m + 3 * i) // 60:02d}:{(m + 3 * i) % 60:02d}:00"},
                              "quay": {"stopPlace": {"id": s}}} for i, s in enumerate(stopp)]}


R13_DAL = tur("DRA", "BRA", "SKO", "OSL", "LLS", "DAL")  # Drammen 10:05, Brakerøya 10:08
R13_DRA = tur("DAL", "LLS", "OSL", "SKO", "BRA", "DRA")  # motsatt vei


def test_ny_versjon_tas_vare_pa_og_tittelen_folger_siste():
    lager = oppdater({}, [sit("a", "Redusert hastighet: Skøyen")], KL("17:10"), OMR)
    lager = oppdater(lager, [sit("a", "Normal hastighet: Skøyen", 2, "19:04")], KL("19:05"), OMR)
    [h] = for_strekning(lager, "bra-osl", {R13}, KL("19:36"))
    assert (h.tittel, h.til, h.antall) == ("Normal hastighet: Skøyen", None, 1)
    assert [v.tittel for v in h.versjoner] == ["Normal hastighet: Skøyen", "Redusert hastighet: Skøyen"]


def test_varsel_som_forsvinner_far_sluttid_og_ryddes_etter_24_timer():
    lager = oppdater({}, [sit("a", "Signalfeil Lysaker")], KL("17:10"), OMR)
    lager = oppdater(lager, [], KL("18:00"), OMR)
    [h] = for_strekning(lager, "bra-osl", {R13}, KL("19:00"))
    assert h.til == KL("18:00")
    senere = KL("18:00") + timedelta(hours=25)
    assert oppdater(lager, [], senere, OMR)["varsler"] == {}


def test_andre_linjer_tas_ikke_med_og_like_titler_slas_sammen():
    sits = [sit("a", "Innstilt Skøyen–Stabekk"), sit("b", "Innstilt Skøyen–Stabekk", tid="17:30"),
            sit("c", "Innstilt Asker–Skøyen", linje="VYG:Line:L1")]
    lager = oppdater({}, sits, KL("17:40"), OMR)
    [h] = for_strekning(lager, "bra-osl", {R13}, KL("17:45"))
    assert (h.tittel, h.antall, len(h.versjoner)) == ("Innstilt Skøyen–Stabekk", 2, 2)


def test_uendret_varsel_gir_ikke_ny_versjon():
    lager = oppdater({}, [sit("a", "Færre spor: Oslo S", tekst="Regn med forsinkelser")], KL("05:12"), OMR)
    lager = oppdater(lager, [sit("a", "Færre spor: Oslo S", tekst="Regn med forsinkelser")], KL("05:17"), OMR)
    assert len(lager["varsler"]["a"]["versjoner"]) == 1


def test_kodeomraader_for_vy_og_ruter():
    assert kodeomraader({R13, "RUT:Line:1"}) == ["NSB", "RUT", "VYG"]


def test_tog_far_linje_og_avgang_fra_din_stasjon():
    sit = {"affects": [{"serviceJourney": R13_DAL, "stopPlace": {"id": "DRA"}}]}
    assert treff(sit, BRA_OSL) == ["R13 10:08"]


def test_problem_etter_at_du_er_fremme_tas_ikke_med():
    """«Innstilt Hauerseter–Dal» angår ikke Brakerøya → Oslo S."""
    assert treff({"affects": [{"serviceJourney": R13_DAL, "stopPlace": {"id": "DAL"}}]}, BRA_OSL) is None
    assert treff({"affects": [{"serviceJourney": R13_DAL, "stopPlace": {"id": "OSL"}}]}, BRA_OSL) == ["R13 10:08"]


def test_tog_motsatt_vei_tas_ikke_med():
    assert treff({"affects": [{"serviceJourney": R13_DRA}]}, BRA_OSL) is None


def test_hele_linjen_bare_nar_stasjonen_er_pa_strekningen():
    assert treff({"affects": [{"line": {"id": R13}, "stopPlace": {"id": "SKO"}}]}, BRA_OSL) == []
    assert treff({"affects": [{"line": {"id": R13}, "stopPlace": {"id": "LLS"}}]}, BRA_OSL) is None
    assert treff({"affects": [{"line": {"id": "VYG:Line:L1"}}]}, BRA_OSL) is None


def test_avgangene_folger_med_til_tidslinjen():
    s = sit("a", "Forsinket") | {"affects": [{"serviceJourney": R13_DAL}, {"serviceJourney": tur(
        "DRA", "BRA", "OSL", start="10:35")}]}
    [h] = for_strekning(oppdater({}, [s], KL("10:40"), OMR), "bra-osl", set(), KL("10:45"))
    assert h.avganger == ["R13 10:08", "R13 10:38"]
    assert h.versjoner[0].avganger == ["R13 10:08", "R13 10:38"]


def test_eldre_oppforinger_uten_strekninger_bruker_linjene():
    lager = {"varsler": {"a": {"id": "a", "linjer": [R13], "opprettet": "2026-12-11T17:09:00+01:00",
                               "forsvant": None, "versjoner": [{"tid": "2026-12-11T17:09:00+01:00",
                                                                "tittel": "Signalfeil", "tekst": None}]}}}
    assert [h.tittel for h in for_strekning(lager, "bra-osl", {R13}, KL("18:00"))] == ["Signalfeil"]
