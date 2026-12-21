"""Statistikk: lagrer hvordan pendleravgangene faktisk gikk, og regner ut punktlighet.

Entur har bare faktiske tider for i dag, så Knirkefritt samler selv: hvert 10. minutt fra et
pendlervindu starter til to timer etter at det slutter, hentes avgangene i vinduet og lagres i
SQLite (statistikk.db i datamappen). Faktiske tider erstatter de forventede når toget har gått.

Belegg, kort tog og avvik kan forsvinne fra Entur etter avgang, så de beholdes fra tidligere
observasjoner samme dag.

Utpå dagen slutter Entur å sende sanntid for avgangene tidligere samme dag, og svarer med
rutetidene i stedet. Slike svar får aldri overskrive en avgang som er lagret med sanntid, og
avganger som aldri fikk sanntid, telles ikke med i statistikken.

Definisjoner:
- I rute: ikke innstilt, og ankomsten er forsinket mindre enn terskelen (samme regel som Nå).
- Knirkefri avgang: i rute, uten avvik, uten ståplass/fullt og ikke kort tog.
- Knirkefri dag: din første faste avgang (⭐ «mine avganger») den dagen var knirkefri.
"""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timedelta
from statistics import median
from zoneinfo import ZoneInfo

from typing import Literal

from pydantic import BaseModel

from .entur import EnturKlient
from .innstillinger import DATA_DIR, Innstillinger
from .status import Avgang, til_avgang

log = logging.getLogger(__name__)
TZ = ZoneInfo("Europe/Oslo")
FIL = "statistikk.db"
ETTER_VINDU = timedelta(hours=2)  # samle så lenge etter vinduet, så de siste togene er fremme
FERDIG_ETTER = timedelta(minutes=5)  # en avgang telles når toget har vært fremme så lenge
TA_VARE_PAA = timedelta(days=366)

SKJEMA = """
CREATE TABLE IF NOT EXISTS avgang (
    strekning TEXT NOT NULL,
    dato TEXT NOT NULL,            -- 2026-12-14
    tid TEXT NOT NULL,             -- planlagt avgang, 08:08
    linje TEXT,
    planlagt_avgang TEXT NOT NULL,
    forventet_avgang TEXT NOT NULL,
    planlagt_ankomst TEXT NOT NULL,
    forventet_ankomst TEXT NOT NULL,
    forsinkelse_avgang INTEGER NOT NULL,
    forsinkelse_ankomst INTEGER NOT NULL,
    innstilt INTEGER NOT NULL,
    belegg TEXT,
    kort_tog INTEGER NOT NULL,
    avvik TEXT,
    oppdatert TEXT NOT NULL,
    sanntid INTEGER,               -- 1 = sanntid fra Entur, 0 = bare rutetid
    PRIMARY KEY (strekning, dato, tid)
)
"""

LAGRE = """
INSERT INTO avgang VALUES (:strekning, :dato, :tid, :linje, :planlagt_avgang, :forventet_avgang,
    :planlagt_ankomst, :forventet_ankomst, :forsinkelse_avgang, :forsinkelse_ankomst, :innstilt,
    :belegg, :kort_tog, :avvik, :oppdatert, :sanntid)
ON CONFLICT (strekning, dato, tid) DO UPDATE SET
    linje = COALESCE(excluded.linje, avgang.linje),
    -- rutetid (uten sanntid) skal aldri erstatte det vi har sett i sanntid
    forventet_avgang = CASE WHEN {ny} THEN excluded.forventet_avgang ELSE avgang.forventet_avgang END,
    forventet_ankomst = CASE WHEN {ny} THEN excluded.forventet_ankomst ELSE avgang.forventet_ankomst END,
    forsinkelse_avgang = CASE WHEN {ny} THEN excluded.forsinkelse_avgang ELSE avgang.forsinkelse_avgang END,
    forsinkelse_ankomst = CASE WHEN {ny} THEN excluded.forsinkelse_ankomst ELSE avgang.forsinkelse_ankomst END,
    innstilt = CASE WHEN {ny} THEN excluded.innstilt ELSE avgang.innstilt END,
    sanntid = MAX(excluded.sanntid, COALESCE(avgang.sanntid, 0)),
    belegg = COALESCE(excluded.belegg, avgang.belegg),
    kort_tog = MAX(excluded.kort_tog, avgang.kort_tog),
    avvik = COALESCE(avgang.avvik, excluded.avvik),
    oppdatert = excluded.oppdatert
""".replace("{ny}", "(excluded.sanntid = 1 OR COALESCE(avgang.sanntid, 0) = 0)")


def koble(fil=None) -> sqlite3.Connection:
    fil = fil or DATA_DIR / FIL
    if fil != ":memory:":
        fil.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(fil)
    con.row_factory = sqlite3.Row
    con.execute(SKJEMA)
    kolonner = {r["name"] for r in con.execute("PRAGMA table_info(avgang)")}
    if "sanntid" not in kolonner:
        # Databaser fra 0.7.0–0.7.2: forsinkelsene kan være overskrevet med rutetider, så de slettes
        with con:
            con.execute("DELETE FROM avgang")
            con.execute("ALTER TABLE avgang ADD COLUMN sanntid INTEGER")
        log.info("Slettet statistikk fra før 0.7.3")
    return con


def _minutter(fra: datetime, til: datetime) -> int:
    return max(0, int((til.replace(second=0, microsecond=0) - fra.replace(second=0, microsecond=0))
                      .total_seconds() // 60))


def registrer(con: sqlite3.Connection, strekning: str, avganger: list[Avgang], naa: datetime) -> int:
    """Lagrer (eller oppdaterer) avgangene. Gir antall rader."""
    rader = [{
        "strekning": strekning,
        "dato": a.planlagt_avgang.astimezone(TZ).date().isoformat(),
        "tid": a.planlagt_avgang.astimezone(TZ).strftime("%H:%M"),
        "linje": a.linje,
        "planlagt_avgang": a.planlagt_avgang.isoformat(),
        "forventet_avgang": a.forventet_avgang.isoformat(),
        "planlagt_ankomst": a.planlagt_ankomst.isoformat(),
        "forventet_ankomst": a.forventet_ankomst.isoformat(),
        "forsinkelse_avgang": _minutter(a.planlagt_avgang, a.forventet_avgang),
        "forsinkelse_ankomst": _minutter(a.planlagt_ankomst, a.forventet_ankomst),
        "innstilt": int(a.innstilt),
        "belegg": a.belegg,
        "kort_tog": int(a.kort_tog),
        "avvik": a.avvik,
        "oppdatert": naa.isoformat(),
        "sanntid": int(a.sanntid),
    } for a in avganger if not a.buss_for_tog]
    with con:
        con.executemany(LAGRE, rader)
        con.execute("DELETE FROM avgang WHERE dato < ?", ((naa - TA_VARE_PAA).date().isoformat(),))
    return len(rader)


async def samle(entur: EnturKlient, innst: Innstillinger, naa: datetime, con: sqlite3.Connection) -> int:
    """Én runde: henter avgangene i pendlervinduene som pågår (eller nettopp er over) og lagrer dem."""
    if naa.weekday() not in innst.pendling.dager:
        return 0
    antall = 0
    for v in innst.pendling.vinduer:
        s = innst.strekning(v.strekning)
        if s is None:
            continue
        start = datetime.combine(naa.date(), v.fra, TZ)
        slutt = datetime.combine(naa.date(), v.til, TZ)
        if not start <= naa <= slutt + ETTER_VINDU:
            continue
        minutter = max(30, int((slutt - start).total_seconds() // 60))
        legs = await entur.direkte_reiser(s.fra, s.til, antall=60, tid=start, modus=s.transport, vindu=minutter)
        avganger = [til_avgang(leg, innst.terskel_forsinkelse_min, v.mine_avganger) for leg in legs]
        antall += registrer(con, s.id, [a for a in avganger if start <= a.planlagt_avgang < slutt], naa)
    return antall


# ---------- utregning ----------

class Oppsummering(BaseModel):
    i_rute_prosent: int | None
    innstilt: int
    kort_tog: int
    knirkefrie_avganger: int
    avganger: int
    knirkefrie_dager: int | None = None  # None når du ikke har faste avganger på strekningen
    dager_med_fast: int | None = None
    fast_avgang: str | None = None  # din første faste avgang, «08:08»


class Dag(BaseModel):
    """Hvordan én avgang gikk én dag. Eksempel: 2026-12-16, +6 min, «forsinket», fremme 08:47."""
    dato: str
    status: Literal["knirkefri", "knirk", "forsinket", "innstilt"] | None  # None: ingen data den dagen
    forsinkelse: int | None = None  # ved ankomst
    ankomst: str | None = None  # forventet/faktisk ankomst, «08:47»
    kort_tog: bool = False
    belegg: str | None = None
    avvik: str | None = None


class AvgangStat(BaseModel):
    tid: str
    linje: str | None
    dager: int
    i_rute_prosent: int
    median_forsinkelse: int | None  # ved ankomst, uten innstilte
    innstilt: int
    kort_tog: int
    min_avgang: bool
    verst: int | None = None  # største forsinkelse ved ankomst, uten innstilte
    historikk: list[Dag] = []  # én per dag i perioden, eldst først


class StatistikkSvar(BaseModel):
    strekning: str
    navn: str
    strekninger: list[dict]  # [{"id": ..., "navn": ...}] i pendlerprofilen
    periode: int  # antall pendlerdager som er bedt om
    dager: int  # antall dager med data i perioden
    terskel: int
    oppsummering: Oppsummering
    avganger: list[AvgangStat]


def _ferdig(r: sqlite3.Row, naa: datetime) -> bool:
    """Har avgangen gått (og toget vært fremme en stund)? Innstilte telles når de skulle gått."""
    if r["innstilt"]:
        return datetime.fromisoformat(r["planlagt_avgang"]) <= naa
    return datetime.fromisoformat(r["forventet_ankomst"]) + FERDIG_ETTER <= naa


def i_rute(r, terskel: int) -> bool:
    return not r["innstilt"] and r["forsinkelse_ankomst"] < terskel


def knirkefri(r, terskel: int) -> bool:
    return (i_rute(r, terskel) and not r["avvik"] and not r["kort_tog"]
            and r["belegg"] not in ("staaplass", "fullt"))


def dagstatus(r, terskel: int) -> str:
    """Fargen på dagens stolpe: innstilt, forsinket (over terskelen), knirk (kort tog, avvik,
    ståplass) eller knirkefri."""
    if r["innstilt"]:
        return "innstilt"
    if not i_rute(r, terskel):
        return "forsinket"
    return "knirkefri" if knirkefri(r, terskel) else "knirk"


def _dag(dato: str, r, terskel: int) -> Dag:
    if r is None:
        return Dag(dato=dato, status=None)
    return Dag(dato=dato, status=dagstatus(r, terskel),
               forsinkelse=None if r["innstilt"] else r["forsinkelse_ankomst"],
               ankomst=None if r["innstilt"] else datetime.fromisoformat(r["forventet_ankomst"]).astimezone(TZ)
               .strftime("%H:%M"),
               kort_tog=bool(r["kort_tog"]), belegg=r["belegg"], avvik=r["avvik"])


def _prosent(del_: int, hele: int) -> int | None:
    return round(100 * del_ / hele) if hele else None


def beregn(con: sqlite3.Connection, strekning: str, terskel: int, mine: list[str],
           naa: datetime, periode: int = 20) -> tuple[int, Oppsummering, list[AvgangStat]]:
    """Gir (dager med data, oppsummering, per avgang) for de siste `periode` dagene med data."""
    # sanntid 0: Entur ga aldri sanntid for avgangen, så vi vet ikke hvordan den gikk
    rader = [r for r in con.execute("SELECT * FROM avgang WHERE strekning = ? AND sanntid = 1 "
                                    "ORDER BY dato, tid", (strekning,))
             if _ferdig(r, naa)]
    datoer = sorted({r["dato"] for r in rader})[-periode:]
    rader = [r for r in rader if r["dato"] in set(datoer)]

    fast = min(mine) if mine else None
    faste = [r for r in rader if r["tid"] == fast] if fast else []
    oppsummering = Oppsummering(
        i_rute_prosent=_prosent(sum(i_rute(r, terskel) for r in rader), len(rader)),
        innstilt=sum(r["innstilt"] for r in rader),
        kort_tog=sum(r["kort_tog"] for r in rader),
        knirkefrie_avganger=sum(knirkefri(r, terskel) for r in rader),
        avganger=len(rader),
        knirkefrie_dager=sum(knirkefri(r, terskel) for r in faste) if fast else None,
        dager_med_fast=len(faste) if fast else None,
        fast_avgang=fast,
    )

    per_tid: dict[str, list] = {}
    for r in rader:
        per_tid.setdefault(r["tid"], []).append(r)
    avganger = []
    for tid, rr in sorted(per_tid.items()):
        kjorte = [r["forsinkelse_ankomst"] for r in rr if not r["innstilt"]]
        per_dato = {r["dato"]: r for r in rr}
        avganger.append(AvgangStat(
            tid=tid,
            linje=next((r["linje"] for r in reversed(rr) if r["linje"]), None),
            dager=len(rr),
            i_rute_prosent=_prosent(sum(i_rute(r, terskel) for r in rr), len(rr)),
            median_forsinkelse=round(median(kjorte)) if kjorte else None,
            innstilt=sum(r["innstilt"] for r in rr),
            kort_tog=sum(r["kort_tog"] for r in rr),
            min_avgang=tid in mine,
            verst=max(kjorte) if kjorte else None,
            historikk=[_dag(d, per_dato.get(d), terskel) for d in datoer],
        ))
    return len(datoer), oppsummering, avganger


def svar(con: sqlite3.Connection, innst: Innstillinger, strekning_id: str | None, naa: datetime,
         periode: int = 20) -> StatistikkSvar:
    ider = list(dict.fromkeys(v.strekning for v in innst.pendling.vinduer if innst.strekning(v.strekning)))
    if strekning_id not in ider:
        strekning_id = ider[0] if ider else strekning_id
    s = innst.strekning(strekning_id) if strekning_id else None
    if s is None:
        raise ValueError("Ingen pendlerstrekning")
    mine = sorted({t for v in innst.pendling.vinduer if v.strekning == s.id for t in v.mine_avganger})
    dager, oppsummering, avganger = beregn(con, s.id, innst.terskel_forsinkelse_min, mine, naa, periode)
    return StatistikkSvar(
        strekning=s.id, navn=f"{s.fra_navn} → {s.til_navn}",
        strekninger=[{"id": i, "navn": f"{x.fra_navn} → {x.til_navn}"} for i in ider if (x := innst.strekning(i))],
        periode=periode, dager=dager, terskel=innst.terskel_forsinkelse_min,
        oppsummering=oppsummering, avganger=avganger)
