import asyncio
from datetime import date, datetime
from zoneinfo import ZoneInfo

from knirkefritt_app import fremover
from knirkefritt_app.innstillinger import STANDARD

from test_status import leg

TZ = ZoneInfo("Europe/Oslo")
FAERRE = {"id": "s1", "reportType": "general", "summary": [{"value": "Færre vogner", "language": "no"}],
          "description": [{"value": "5 vogner i stedet for 10 vogner.", "language": "no"}]}
ARBEID = {"id": "s2", "reportType": "general", "summary": [{"value": "Planlagt arbeid", "language": "no"}],
          "description": [{"value": "Buss for tog Drammen–Stokke.", "language": "no"}]}


def innst(dager=(0, 1, 2, 3, 4)):
    i = STANDARD.model_copy(deep=True)
    i.pendling.dager = list(dager)
    return i


def test_ukedagskveld_gir_bare_i_morgen():
    torsdag = datetime(2026, 12, 10, 21, tzinfo=TZ)
    assert fremover.dager_fremover(innst(), torsdag) == [date(2026, 12, 11)]


def test_lordag_kveld_gir_sondag_og_mandag():
    lordag = datetime(2026, 12, 12, 21, tzinfo=TZ)
    assert fremover.dager_fremover(innst(), lordag) == [date(2026, 12, 13), date(2026, 12, 14)]


def test_fredag_kveld_gir_helgen_og_mandag():
    fredag = datetime(2026, 12, 11, 21, tzinfo=TZ)
    assert len(fremover.dager_fremover(innst(), fredag)) == 3


def test_dagnavn():
    assert fremover.dagnavn(date(2026, 12, 14)) == "Mandag 14. des."


class FalskEntur:
    def __init__(self, legs):
        self.legs, self.kall = legs, []

    async def direkte_reiser(self, fra, til, antall=12, tid=None, modus="rail", vindu=240):
        self.kall.append((fra, til, tid, vindu))
        return self.legs

    async def bussreiser(self, *a, **k):
        return []


def test_beregn_lordag_kveld():
    legs = [leg("06:08", belegg="manySeatsAvailable"),
            leg("06:38", belegg="manySeatsAvailable", situasjoner=[FAERRE])]
    entur = FalskEntur(legs)
    svar = asyncio.run(fremover.beregn(entur, innst(), datetime(2026, 12, 12, 21, tzinfo=TZ)))
    sondag, mandag = svar.dager
    assert not sondag.pendlerdag and all(t.avganger == [] for t in sondag.turer)
    assert mandag.pendlerdag and mandag.navn == "Mandag 14. des."
    tur = mandag.turer[0]
    assert [a.tid for a in tur.avganger] == ["06:08", "06:38"] and tur.avganger[1].kort_tog
    # Kort tog med mye plass er halvknirk: ingen prikk, og varselet står på avgangen, ikke som panel
    assert tur.meldinger == [] and not svar.varsel
    # Søket dekker hele pendlervinduet
    assert all(v >= 30 for *_, v in entur.kall)


def test_varsel_gir_prikk_og_oppsummering():
    legs = [leg("06:08", belegg="manySeatsAvailable", situasjoner=[ARBEID]),
            leg("06:38", innstilt=True)]
    svar = asyncio.run(fremover.beregn(FalskEntur(legs), innst(), datetime(2026, 12, 10, 21, tzinfo=TZ)))
    assert svar.varsel
    linjer = fremover.oppsummer(svar)
    assert any(l.endswith(": Planlagt arbeid") for l in linjer)
    assert any(l.endswith(": 06:38 innstilt") for l in linjer)


def test_resten_av_dagen():
    i = innst()
    mandag_morgen = datetime(2026, 12, 14, 7, 15, tzinfo=TZ)  # i morgenvinduet (05–11)
    assert [v.navn for v in fremover.vinduer_resten_av_dagen(i, mandag_morgen)] == ["ettermiddag"]
    assert fremover.vinduer_resten_av_dagen(i, datetime(2026, 12, 14, 12, tzinfo=TZ)) == []
    assert fremover.vinduer_resten_av_dagen(i, datetime(2026, 12, 13, 4, tzinfo=TZ)) == []  # søndag


def test_beregn_mandag_morgen_gir_i_dag_og_tirsdag():
    entur = FalskEntur([leg("06:08", belegg="manySeatsAvailable")])
    svar = asyncio.run(fremover.beregn(entur, innst(), datetime(2026, 12, 14, 7, 15, tzinfo=TZ)))
    i_dag, tirsdag = svar.dager
    assert i_dag.i_dag and i_dag.navn == "I dag" and [t.vindu for t in i_dag.turer] == ["ettermiddag"]
    assert tirsdag.navn == "Tirsdag 15. des." and len(tirsdag.turer) == 2


def test_beregn_kveld_gir_ikke_i_dag():
    svar = asyncio.run(fremover.beregn(FalskEntur([]), innst(), datetime(2026, 12, 14, 23, 59, 30, tzinfo=TZ)))
    assert [d.navn for d in svar.dager] == ["Tirsdag 15. des."]
