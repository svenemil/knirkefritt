from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from knirkefritt_app.entur import kodeomraader
from knirkefritt_app.historikk import for_linjer, oppdater

TZ = ZoneInfo("Europe/Oslo")
R13 = "VYG:Line:R13"
KL = lambda k: datetime.fromisoformat(f"2026-12-11T{k}:00+01:00")  # noqa: E731


def sit(sid, tittel, versjon=1, tid="17:09", tekst=None, linje=R13):
    return {"id": sid, "version": versjon, "creationTime": "2026-12-11T17:09:00+01:00",
            "versionedAtTime": f"2026-12-11T{tid}:00+01:00",
            "summary": [{"value": tittel, "language": "no"}],
            "description": [{"value": tekst, "language": "no"}] if tekst else [],
            "affects": [{"serviceJourney": {"line": {"id": linje}}}]}


def test_ny_versjon_tas_vare_pa_og_tittelen_folger_siste():
    lager = oppdater({}, [sit("a", "Redusert hastighet: Skøyen")], KL("17:10"), {R13})
    lager = oppdater(lager, [sit("a", "Normal hastighet: Skøyen", 2, "19:04")], KL("19:05"), {R13})
    [h] = for_linjer(lager, {R13}, KL("19:36"))
    assert (h.tittel, h.til, h.antall) == ("Normal hastighet: Skøyen", None, 1)
    assert [v.tittel for v in h.versjoner] == ["Normal hastighet: Skøyen", "Redusert hastighet: Skøyen"]


def test_varsel_som_forsvinner_far_sluttid_og_ryddes_etter_24_timer():
    lager = oppdater({}, [sit("a", "Signalfeil Lysaker")], KL("17:10"), {R13})
    lager = oppdater(lager, [], KL("18:00"), {R13})
    [h] = for_linjer(lager, {R13}, KL("19:00"))
    assert h.til == KL("18:00")
    senere = KL("18:00") + timedelta(hours=25)
    assert oppdater(lager, [], senere, {R13})["varsler"] == {}


def test_andre_linjer_tas_ikke_med_og_like_titler_slas_sammen():
    sits = [sit("a", "Innstilt Skøyen–Stabekk"), sit("b", "Innstilt Skøyen–Stabekk", tid="17:30"),
            sit("c", "Innstilt Asker–Skøyen", linje="VYG:Line:L1")]
    lager = oppdater({}, sits, KL("17:40"), {R13})
    [h] = for_linjer(lager, {R13}, KL("17:45"))
    assert (h.tittel, h.antall, len(h.versjoner)) == ("Innstilt Skøyen–Stabekk", 2, 2)


def test_uendret_varsel_gir_ikke_ny_versjon():
    lager = oppdater({}, [sit("a", "Færre spor: Oslo S", tekst="Regn med forsinkelser")], KL("05:12"), {R13})
    lager = oppdater(lager, [sit("a", "Færre spor: Oslo S", tekst="Regn med forsinkelser")], KL("05:17"), {R13})
    assert len(lager["varsler"]["a"]["versjoner"]) == 1


def test_kodeomraader_for_vy_og_ruter():
    assert kodeomraader({R13, "RUT:Line:1"}) == ["NSB", "RUT", "VYG"]
