import pytest

from knirkefritt_app.forhandsvis import oppsummer
from knirkefritt_app.innstillinger import (
    STANDARD, Innstillinger, NyStrekning, Stasjon, kort_navn, legg_til, ny_id, slett,
)

ASKER = Stasjon(id="NSR:StopPlace:59616", navn="Asker stasjon", gangtid_min=10, gangtid_rask_min=7)
LUFTHAVN = Stasjon(id="NSR:StopPlace:58211", navn="Oslo lufthavn", gangtid_min=5)


def test_kort_navn_og_id():
    assert kort_navn("Asker stasjon") == "Asker"
    assert kort_navn("Oslo lufthavn") == "Oslo lufthavn"
    assert ny_id(STANDARD, "Brakerøya", "Oslo S") == "brakeroya-oslo-s"
    assert ny_id(STANDARD, "Lillestrøm", "Ål") == "lillestrom-al"


def test_legg_til_begge_retninger_med_gangtid_per_stasjon():
    innst, ny = legg_til(STANDARD, NyStrekning(fra=ASKER, til=LUFTHAVN))
    assert ny == "asker-oslo-lufthavn"
    fram, tilbake = innst.strekning("asker-oslo-lufthavn"), innst.strekning("oslo-lufthavn-asker")
    assert (fram.fra_navn, fram.gangtid_min, fram.gangtid_rask_min, fram.favoritt) == ("Asker", 10, 7, True)
    assert (tilbake.fra_navn, tilbake.gangtid_min, tilbake.gangtid_rask_min) == ("Oslo lufthavn", 5, 5)
    assert len(innst.strekninger) == 4
    assert len(STANDARD.strekninger) == 2  # originalen er uendret


def test_legg_til_bare_en_retning_og_ikke_favoritt():
    innst, _ = legg_til(STANDARD, NyStrekning(fra=ASKER, til=LUFTHAVN, begge_retninger=False, favoritt=False))
    assert [s.id for s in innst.strekninger][-1] == "asker-oslo-lufthavn"
    assert len(innst.strekninger) == 3
    assert innst.strekning("asker-oslo-lufthavn").favoritt is False


def test_kan_ikke_legge_til_samme_to_ganger_eller_samme_stasjon():
    innst, _ = legg_til(STANDARD, NyStrekning(fra=ASKER, til=LUFTHAVN))
    with pytest.raises(ValueError, match="finnes allerede"):
        legg_til(innst, NyStrekning(fra=ASKER, til=LUFTHAVN))
    with pytest.raises(ValueError, match="forskjellige"):
        legg_til(STANDARD, NyStrekning(fra=ASKER, til=ASKER))


def test_slett_begge_retninger_men_ikke_de_pendlerprofilen_bruker():
    innst, _ = legg_til(STANDARD, NyStrekning(fra=ASKER, til=LUFTHAVN))
    etter = slett(innst, "asker-oslo-lufthavn")
    assert [s.id for s in etter.strekninger] == ["brakeroya-oslo", "oslo-brakeroya"]
    with pytest.raises(ValueError, match="pendlerprofilen"):
        slett(innst, "brakeroya-oslo")


def test_eldre_innstillinger_uten_favoritt_faar_pendlingsstrekninger_som_favoritt():
    data = STANDARD.model_dump(mode="json")
    for s in data["strekninger"]:
        s.pop("favoritt")
    data["strekninger"].append({"id": "x", "fra": "a", "fra_navn": "A", "til": "b", "til_navn": "B"})
    innst = Innstillinger.model_validate(data)
    assert [s.favoritt for s in innst.strekninger] == [True, True, False]


def test_favoritt_gjelder_hele_paret():
    data = STANDARD.model_dump(mode="json")
    data["strekninger"][0]["favoritt"] = False
    data["strekninger"][1]["favoritt"] = None
    assert [s.favoritt for s in Innstillinger.model_validate(data).strekninger] == [False, False]


def _leg(avgang: str, ankomst: str, linje: str) -> dict:
    return {"line": {"publicCode": linje},
            "fromEstimatedCall": {"aimedDepartureTime": f"2026-12-08T{avgang}:00+01:00"},
            "toEstimatedCall": {"aimedArrivalTime": f"2026-12-08T{ankomst}:00+01:00"}}


def test_forhandsvisning():
    legs = [_leg("08:04", "08:39", "R11"), _leg("08:19", "08:54", "L12"), _leg("08:34", "09:09", "R11")]
    assert oppsummer(legs) == {"direkte": True, "linjer": ["L12", "R11"], "intervall_min": 15,
                               "reisetid_min": 35, "neste": ["08:04", "08:19", "08:34"]}
    assert oppsummer([])["direkte"] is False


# ---------- andre transportmidler ----------

JBT = Stasjon(id="NSR:StopPlace:58366", navn="Jernbanetorget", gangtid_min=4)
MAJ = Stasjon(id="NSR:StopPlace:58381", navn="Majorstuen", gangtid_min=3)


def test_eldre_strekninger_er_tog():
    assert all(s.transport == "rail" for s in STANDARD.strekninger)
    assert STANDARD.ofte_min == 10


def test_samme_holdeplasser_med_bane_og_trikk_blir_to_par():
    innst, bane = legg_til(STANDARD, NyStrekning(fra=JBT, til=MAJ, transport="metro"))
    innst, trikk = legg_til(innst, NyStrekning(fra=JBT, til=MAJ, transport="tram", favoritt=False))
    b, t = innst.strekning(bane), innst.strekning(trikk)
    assert (b.transport, t.transport) == ("metro", "tram")
    assert b.par != t.par and b.par.endswith("|metro")
    assert b.favoritt and not t.favoritt          # favoritt per par, ikke per holdeplass
    with pytest.raises(ValueError, match="med bane finnes allerede"):
        legg_til(innst, NyStrekning(fra=JBT, til=MAJ, transport="metro"))


def test_forhandsvisning_per_transportmiddel():
    from knirkefritt_app.forhandsvis import oppsummer_per_modus
    bane = [{**_leg(t, "08:30", "4"), "mode": "metro"} for t in ("08:00", "08:03", "08:06")]
    tog = [{**_leg("08:08", "08:41", "R13"), "mode": "rail"}]
    svar = oppsummer_per_modus(tog + bane)
    assert [(t["transport"], t["intervall_min"]) for t in svar["transporter"]] == [("metro", 3), ("rail", None)]
    assert oppsummer_per_modus([]) == {"direkte": False, "transporter": []}


def test_neste_hverdagsmorgen_hopper_over_helg():
    from datetime import datetime
    from knirkefritt_app.main import TZ, _dagnavn, _neste_hverdagsmorgener

    soendag = datetime(2026, 12, 6, 22, 30, tzinfo=TZ)
    mandag, uka_etter = _neste_hverdagsmorgener(soendag)
    assert (mandag.isoformat(), uka_etter.day) == ("2026-12-07T07:00:00+01:00", 14)
    assert _dagnavn(mandag) == "man. 7. des."
    fredag = datetime(2026, 12, 11, 8, tzinfo=TZ)
    assert _neste_hverdagsmorgener(fredag)[0].day == 14


def test_buss_for_tog_gir_neste_tog():
    import asyncio
    from datetime import datetime
    from knirkefritt_app.innstillinger import Strekning
    from knirkefritt_app.main import TZ, _buss_for_tog_dom

    class Entur:
        async def direkte_reiser(self, fra, til, antall, tid, modus):
            if tid.day < 9:  # tog igjen fra onsdag
                return []
            return [{"fromEstimatedCall": {"aimedDepartureTime": "2026-12-09T05:35:00+01:00"}}]

    s = Strekning(id="sande-oslo-s", fra="A", fra_navn="Sande", til="B", til_navn="Oslo S")
    dom = asyncio.run(_buss_for_tog_dom(Entur(), s, datetime(2026, 12, 6, 22, 30, tzinfo=TZ)))
    assert (dom.status, dom.tittel, dom.undertekst) == ("knirk", "Buss for tog", "neste vanlige tog ons. 05:35")


def test_horisont_folger_pendlervinduet():
    from datetime import datetime, time
    from knirkefritt_app.innstillinger import Innstillinger, Pendling, Strekning, Tidsvindu
    from knirkefritt_app.main import TZ, _horisont

    s = Strekning(id="a-b", fra="A", fra_navn="A", til="B", til_navn="B")
    innst = Innstillinger(strekninger=[s], pendling=Pendling(vinduer=[
        Tidsvindu(navn="morgen", strekning="a-b", fra=time(5), til=time(11))]))
    mandag = lambda k: datetime(2026, 12, 7, k, 30, tzinfo=TZ)  # noqa: E731
    assert _horisont(innst, s, mandag(5)).hour == 8   # 3 timer frem
    assert _horisont(innst, s, mandag(10)).hour == 11  # vinduet slutter
    annen = Strekning(id="annen", fra="A", fra_navn="A", til="B", til_navn="B")
    assert _horisont(innst, annen, mandag(10)) == mandag(13)
