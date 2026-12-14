import asyncio
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from knirkefritt_app import fremover
from knirkefritt_app.innstillinger import STANDARD

TZ = ZoneInfo("Europe/Oslo")
FAERRE = {"id": "s1", "reportType": "general", "summary": [{"value": "Færre vogner", "language": "no"}],
          "description": [{"value": "5 vogner i stedet for 10 vogner.", "language": "no"}]}
ARBEID = {"id": "s2", "reportType": "general", "summary": [{"value": "Planlagt arbeid", "language": "no"}],
          "description": [{"value": "Buss for tog Drammen–Stokke.", "language": "no"}]}


def leg(dag: date, avgang: str, belegg="manySeatsAvailable", innstilt=False, sit=None):
    t = datetime.fromisoformat(f"{dag.isoformat()}T{avgang}:00+01:00")
    return {
        "mode": "rail", "line": {"publicCode": "R13", "id": "VYG:Line:R13"},
        "serviceJourney": {"id": f"sj-{dag}-{avgang}"},
        "fromEstimatedCall": {"aimedDepartureTime": t.isoformat(), "expectedDepartureTime": t.isoformat(),
                              "realtime": True, "cancellation": innstilt, "occupancyStatus": belegg,
                              "quay": {"publicCode": "2"}, "destinationDisplay": {"frontText": "Dal"}},
        "toEstimatedCall": {"aimedArrivalTime": (t + timedelta(minutes=33)).isoformat(),
                            "expectedArrivalTime": (t + timedelta(minutes=33)).isoformat(), "cancellation": innstilt},
        "situations": sit or [],
    }


def innst(dager=(0, 1, 2, 3, 4)):
    i = STANDARD.model_copy(deep=True)
    i.pendling.dager = list(dager)
    return i


def test_ukedagskveld_gir_bare_i_morgen():
    assert fremover.dager_fremover(innst(), datetime(2026, 12, 10, 21, tzinfo=TZ)) == [date(2026, 12, 11)]


def test_lordag_kveld_gir_sondag_og_mandag():
    assert fremover.dager_fremover(innst(), datetime(2026, 12, 12, 21, tzinfo=TZ)) == \
        [date(2026, 12, 13), date(2026, 12, 14)]


def test_dagnavn():
    assert fremover.dagnavn(date(2026, 12, 14)) == "Mandag 14. des."


def test_verst():
    assert fremover.verst([]) == ("ok", 0)
    assert fremover.verst(["ok", "ok"]) == ("ok", 0)
    assert fremover.verst(["ok", "knirk", "halvknirk", "knirk"]) == ("knirk", 2)
    assert fremover.verst(["innstilt", "knirk"]) == ("innstilt", 1)


class FalskEntur:
    """Avganger hver halvtime hele døgnet. `spesielle` gir egne avganger: {(dato, «HH:MM»): leg-kwargs}."""
    def __init__(self, spesielle=None):
        self.spesielle, self.kall = spesielle or {}, []

    async def direkte_reiser(self, fra, til, antall=12, tid=None, modus="rail", vindu=240):
        self.kall.append((fra, til, tid, vindu))
        d = tid.date()
        return [leg(d, f"{h:02d}:{m:02d}", **self.spesielle.get((d, f"{h:02d}:{m:02d}"), {}))
                for h in range(24) for m in (8, 38)]

    async def bussreiser(self, *a, **k):
        return []


def test_resten_av_dagen_og_i_morgen_med_alle_avgangene():
    naa = datetime(2026, 12, 14, 21, tzinfo=TZ)  # mandag kveld
    svar = asyncio.run(fremover.beregn(FalskEntur(), innst(), naa))
    i_dag, tirsdag = svar.dager
    assert (i_dag.navn, i_dag.i_dag) == ("Resten av dagen", True)
    # Begge retningene, morgen-strekningen først
    assert [t.navn for t in i_dag.turer] == ["Brakerøya → Oslo S", "Oslo S → Brakerøya"]
    # I dag: bare avganger som ikke har gått (21:08, 21:38, …, 23:38)
    assert [a.tid for a in i_dag.turer[0].avganger] == ["21:08", "21:38", "22:08", "22:38", "23:08", "23:38"]
    # I morgen: hele døgnet
    assert tirsdag.navn == "Tirsdag 15. des." and len(tirsdag.turer[0].avganger) == 48
    assert (tirsdag.merke, svar.varsel) == ("ok", False)


def test_merker_paa_retning_og_dag():
    t = date(2026, 12, 15)
    spesielle = {(t, "06:38"): {"sit": [FAERRE]},  # halvknirk
                 (t, "07:08"): {"innstilt": True},
                 (t, "07:38"): {"belegg": "standingAvailable"}}  # knirk
    svar = asyncio.run(fremover.beregn(FalskEntur(spesielle), innst(), datetime(2026, 12, 14, 21, tzinfo=TZ)))
    tirsdag = svar.dager[1]
    morgen = tirsdag.turer[0]
    assert (morgen.merke, morgen.antall) == ("innstilt", 1)
    assert (tirsdag.merke, tirsdag.antall) == ("innstilt", 2)  # begge retningene har samme falske avganger
    assert svar.varsel


def test_halvknirk_gir_merke_men_ikke_prikk():
    t = date(2026, 12, 15)
    svar = asyncio.run(fremover.beregn(FalskEntur({(t, "06:38"): {"sit": [FAERRE]}}), innst(),
                                       datetime(2026, 12, 14, 21, tzinfo=TZ)))
    assert (svar.dager[1].merke, svar.dager[1].turer[0].antall) == ("halvknirk", 1)
    assert not svar.varsel


def test_varsel_uten_rammet_avgang_gir_knirk():
    t = date(2026, 12, 15)
    svar = asyncio.run(fremover.beregn(FalskEntur({(t, "06:08"): {"sit": [ARBEID]}}), innst(),
                                       datetime(2026, 12, 14, 21, tzinfo=TZ)))
    tur = svar.dager[1].turer[0]
    assert [m.tittel for m in tur.meldinger] == ["Planlagt arbeid"] and tur.merke == "knirk"
    assert any(linje.endswith(": Planlagt arbeid") for linje in fremover.oppsummer(svar))


def test_sent_paa_kvelden_uten_flere_avganger_i_dag():
    svar = asyncio.run(fremover.beregn(FalskEntur(), innst(), datetime(2026, 12, 14, 23, 50, tzinfo=TZ)))
    assert [d.navn for d in svar.dager] == ["Tirsdag 15. des."]
