import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from knirkefritt_app import statistikk
from knirkefritt_app.innstillinger import STANDARD
from knirkefritt_app.status import til_avgang

TZ = ZoneInfo("Europe/Oslo")
FAERRE = {"id": "s1", "reportType": "general", "summary": [{"value": "Færre vogner", "language": "no"}],
          "description": [{"value": "5 vogner i stedet for 10 vogner.", "language": "no"}]}


def leg(dato: str, avgang: str, ankomst: str, forsinket_ank: int = 0, innstilt=False, belegg=None, sit=None,
        sanntid=True):
    p_ank = datetime.fromisoformat(f"{dato}T{ankomst}:00+01:00")
    return {
        "mode": "rail", "line": {"publicCode": "R13", "id": "VYG:Line:R13"},
        "serviceJourney": {"id": f"sj-{dato}-{avgang}"},
        "fromEstimatedCall": {"aimedDepartureTime": f"{dato}T{avgang}:00+01:00",
                              "expectedDepartureTime": f"{dato}T{avgang}:00+01:00",
                              "realtime": sanntid, "cancellation": innstilt, "occupancyStatus": belegg,
                              "quay": {"publicCode": "2"}, "destinationDisplay": {"frontText": "Dal"}},
        "toEstimatedCall": {"aimedArrivalTime": p_ank.isoformat(),
                            "expectedArrivalTime": (p_ank + timedelta(minutes=forsinket_ank)).isoformat(),
                            "cancellation": innstilt},
        "situations": sit or [],
    }


def a(*args, **kw):
    return til_avgang(leg(*args, **kw), 3, [])


def db():
    return statistikk.koble(":memory:")


ETTERPAA = datetime(2026, 12, 20, 12, tzinfo=TZ)


def test_registrer_beholder_kort_tog_og_belegg_etter_avgang():
    con = db()
    statistikk.registrer(con, "x", [a("2026-12-14", "08:08", "08:41", belegg="manySeatsAvailable", sit=[FAERRE])],
                         datetime(2026, 12, 14, 7, 50, tzinfo=TZ))
    # Etter avgang: Entur har ikke lenger belegg eller varselet, men faktisk ankomst
    statistikk.registrer(con, "x", [a("2026-12-14", "08:08", "08:41", forsinket_ank=4)],
                         datetime(2026, 12, 14, 9, tzinfo=TZ))
    [r] = con.execute("SELECT * FROM avgang").fetchall()
    assert (r["kort_tog"], r["belegg"], r["forsinkelse_ankomst"]) == (1, "mye_plass", 4)


def test_oppsummering_og_per_avgang():
    con = db()
    for dag, (f1, f2) in enumerate([(0, 0), (1, 5), (0, 0), (4, 0)], start=14):
        d = f"2026-12-{dag}"
        statistikk.registrer(con, "x", [a(d, "08:08", "08:41", f1), a(d, "08:38", "09:11", f2)], ETTERPAA)
    statistikk.registrer(con, "x", [a("2026-12-18", "08:08", "08:41", innstilt=True),
                                    a("2026-12-18", "08:38", "09:11", sit=[FAERRE])], ETTERPAA)
    dager, o, per = statistikk.beregn(con, "x", 3, ["08:08", "08:38"], ETTERPAA)
    assert dager == 5
    # 10 avganger: i rute er alle uten forsinkelse >= 3 og ikke innstilt → 7
    assert (o.avganger, o.i_rute_prosent, o.innstilt, o.kort_tog) == (10, 70, 1, 1)
    assert o.knirkefrie_avganger == 6  # kort tog er i rute, men ikke knirkefritt
    assert (o.fast_avgang, o.knirkefrie_dager, o.dager_med_fast) == ("08:08", 3, 5)
    p08 = per[0]
    assert (p08.tid, p08.dager, p08.i_rute_prosent, p08.median_forsinkelse, p08.innstilt, p08.min_avgang) == \
        ("08:08", 5, 60, 0, 1, True)


def test_periode_tar_de_siste_dagene_med_data():
    con = db()
    for dag in range(1, 11):
        statistikk.registrer(con, "x", [a(f"2026-12-{dag:02d}", "08:08", "08:41")], ETTERPAA)
    assert statistikk.beregn(con, "x", 3, [], ETTERPAA, periode=3)[0] == 3


def test_avganger_som_ikke_er_fremme_telles_ikke():
    con = db()
    statistikk.registrer(con, "x", [a("2026-12-14", "08:08", "08:41")], datetime(2026, 12, 14, 8, tzinfo=TZ))
    assert statistikk.beregn(con, "x", 3, [], datetime(2026, 12, 14, 8, 30, tzinfo=TZ))[1].avganger == 0
    assert statistikk.beregn(con, "x", 3, [], datetime(2026, 12, 14, 8, 50, tzinfo=TZ))[1].avganger == 1


class FalskEntur:
    def __init__(self):
        self.kall = []

    async def direkte_reiser(self, fra, til, antall=12, tid=None, modus="rail", vindu=240):
        self.kall.append((fra, tid))
        d = tid.date().isoformat()
        return [leg(d, "06:08", "06:41"), leg(d, "12:19", "12:51")]


def test_samle_bare_i_pendlervinduene():
    con, entur, innst = db(), FalskEntur(), STANDARD.model_copy(deep=True)
    # Mandag 08:00: morgenvinduet (05–11) pågår, ettermiddag (11–23:59) har ikke startet
    n = asyncio.run(statistikk.samle(entur, innst, datetime(2026, 12, 14, 8, tzinfo=TZ), con))
    assert n == 1 and len(entur.kall) == 1  # bare 06:08 er i morgenvinduet
    # Søndag: ingenting
    assert asyncio.run(statistikk.samle(entur, innst, datetime(2026, 12, 13, 8, tzinfo=TZ), con)) == 0


def test_rutetid_om_kvelden_overskriver_ikke_sanntid():
    """Utpå dagen svarer Entur med rutetider for morgenens tog. Forsinkelsen skal stå."""
    con = db()
    statistikk.registrer(con, "x", [a("2026-12-16", "07:08", "07:41", forsinket_ank=6)],
                         datetime(2026, 12, 16, 8, tzinfo=TZ))
    statistikk.registrer(con, "x", [a("2026-12-16", "07:08", "07:41", sanntid=False)],
                         datetime(2026, 12, 16, 22, tzinfo=TZ))
    [r] = con.execute("SELECT * FROM avgang").fetchall()
    assert (r["forsinkelse_ankomst"], r["sanntid"]) == (6, 1)
    _, o, [s] = statistikk.beregn(con, "x", 3, [], ETTERPAA)
    assert (o.i_rute_prosent, s.i_rute_prosent) == (0, 0)


def test_ny_sanntid_oppdaterer_fortsatt():
    con = db()
    statistikk.registrer(con, "x", [a("2026-12-16", "07:08", "07:41", forsinket_ank=2)],
                         datetime(2026, 12, 16, 7, 30, tzinfo=TZ))
    statistikk.registrer(con, "x", [a("2026-12-16", "07:08", "07:41", forsinket_ank=5)],
                         datetime(2026, 12, 16, 7, 50, tzinfo=TZ))
    [r] = con.execute("SELECT * FROM avgang").fetchall()
    assert r["forsinkelse_ankomst"] == 5


def test_avganger_uten_sanntid_telles_ikke():
    con = db()
    statistikk.registrer(con, "x", [a("2026-12-16", "07:08", "07:41", sanntid=False),
                                    a("2026-12-16", "07:38", "08:11", forsinket_ank=1)], ETTERPAA)
    _, o, per = statistikk.beregn(con, "x", 3, [], ETTERPAA)
    assert o.avganger == 1 and [p.tid for p in per] == ["07:38"]


def test_data_fra_foer_0_7_3_slettes(tmp_path):
    import sqlite3
    fil = tmp_path / "statistikk.db"
    gammel = sqlite3.connect(fil)
    gammel.execute(statistikk.SKJEMA.replace(
        "    sanntid INTEGER,               -- 1 = sanntid fra Entur, 0 = bare rutetid\n", ""))
    gammel.execute("INSERT INTO avgang VALUES ('x','2026-12-15','08:08','R13','2026-12-15T08:08:00+01:00',"
                   "'2026-12-15T08:08:00+01:00','2026-12-15T08:41:00+01:00','2026-12-15T08:45:00+01:00',"
                   "0,4,0,NULL,0,NULL,'2026-12-15T09:00:00+01:00')")
    gammel.commit(); gammel.close()
    con = statistikk.koble(fil)
    assert con.execute("SELECT COUNT(*) FROM avgang").fetchone()[0] == 0
    statistikk.registrer(con, "x", [a("2026-12-17", "08:08", "08:41", forsinket_ank=4)], ETTERPAA)
    _, o, _ = statistikk.beregn(con, "x", 3, [], ETTERPAA)
    assert o.avganger == 1 and o.i_rute_prosent == 0
    assert statistikk.koble(fil).execute("SELECT COUNT(*) FROM avgang").fetchone()[0] == 1  # bare én gang


def test_historikk_per_dag_med_status_og_hull():
    con = db()
    statistikk.registrer(con, "x", [a("2026-12-14", "08:08", "08:41"), a("2026-12-14", "08:38", "09:11")], ETTERPAA)
    statistikk.registrer(con, "x", [a("2026-12-15", "08:38", "09:11", 6)], ETTERPAA)
    statistikk.registrer(con, "x", [a("2026-12-16", "08:08", "08:41", 1, sit=[FAERRE]),
                                    a("2026-12-16", "08:38", "09:11", innstilt=True)], ETTERPAA)
    _, _, per = statistikk.beregn(con, "x", 3, [], ETTERPAA)
    h = {p.tid: p for p in per}
    assert [(d.dato[-2:], d.status, d.forsinkelse) for d in h["08:08"].historikk] == [
        ("14", "knirkefri", 0), ("15", None, None), ("16", "knirk", 1)]
    assert [d.status for d in h["08:38"].historikk] == ["knirkefri", "forsinket", "innstilt"]
    assert h["08:38"].historikk[1].ankomst == "09:17" and h["08:38"].verst == 6
