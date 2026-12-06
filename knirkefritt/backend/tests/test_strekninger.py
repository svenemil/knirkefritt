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
