"""Fremover: alle avgangene i begge pendlerretningene, resten av dagen og dagene som kommer.

Dagene er resten av i dag og hver dag fra i morgen til og med neste pendlerdag. Mandag kveld:
resten av dagen og tirsdag. Lørdag kveld: resten av dagen, søndag og mandag.

Hver dag og hver retning har et merke med den dårligste statusen (ok, halvknirk, knirk, innstilt)
og hvor mange avganger som har den, så du ser uten å åpne om noe er galt.

Rutetider, planlagt arbeid, buss for tog, kort tog og beleggsprognose ligger ofte i Entur
kvelden før. Akutte avvik kommer først samme dag, så dette er en prognose.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from .entur import EnturFeil, EnturKlient
from .innstillinger import Innstillinger, Strekning
from .status import (
    KORT_TOG_TITLER,
    Avgang,
    Melding,
    halvknirk,
    nyttige_bussreiser,
    rekkefolge,
    samle_meldinger,
    marker_usikre,
    til_avgang,
    til_bussreise,
    trangt,
    uten_felles_hendelser,
)

log = logging.getLogger(__name__)
TZ = ZoneInfo("Europe/Oslo")

UKEDAGER = ("Mandag", "Tirsdag", "Onsdag", "Torsdag", "Fredag", "Lørdag", "Søndag")
MAANEDER = ("jan.", "feb.", "mars", "apr.", "mai", "juni", "juli", "aug.", "sep.", "okt.", "nov.", "des.")


Merke = Literal["ok", "halvknirk", "knirk", "innstilt"]  # fra best til verst
RANG = {"ok": 0, "halvknirk": 1, "knirk": 2, "innstilt": 3}


class Tur(BaseModel):
    """Én retning (pendlerstrekning) én dag, med alle avgangene."""
    strekning: str
    navn: str  # «Brakerøya → Oslo S»
    transport: str = "rail"
    avganger: list[Avgang] = []
    meldinger: list[Melding] = []  # varsler, uten kort tog (det står på avgangen)
    merke: Merke = "ok"  # den dårligste statusen i retningen
    antall: int = 0  # hvor mange avganger som har den statusen


class Dag(BaseModel):
    dato: date
    navn: str  # «Tirsdag 15. des.» eller «Resten av dagen»
    pendlerdag: bool
    i_dag: bool = False  # bare avgangene som ikke har gått
    turer: list[Tur]
    merke: Merke = "ok"
    antall: int = 0
    varsel: bool = False


class FremoverSvar(BaseModel):
    dager: list[Dag]
    varsel: bool  # prikk på fanen
    oppdatert: datetime


def dagnavn(d: date) -> str:
    return f"{UKEDAGER[d.weekday()]} {d.day}. {MAANEDER[d.month - 1]}"


def dager_fremover(innst: Innstillinger, naa: datetime) -> list[date]:
    """Fra i morgen til og med neste pendlerdag (høyst en uke). Uten pendlerdager: bare i morgen."""
    i_morgen = naa.date() + timedelta(days=1)
    if not innst.pendling.vinduer or not innst.pendling.dager:
        return [i_morgen]
    dager = []
    for n in range(7):
        d = i_morgen + timedelta(days=n)
        dager.append(d)
        if d.weekday() in innst.pendling.dager:
            break
    return dager


def merke_for(a: Avgang) -> Merke:
    """Innstilt, knirk (avvik, buss for tog, ståplass, kort tog uten mye plass, forsinket), halvknirk
    (kort tog med mye plass) eller ok."""
    if a.innstilt:
        return "innstilt"
    if trangt(a) or a.status == "knirk":
        return "knirk"
    return "halvknirk" if halvknirk(a) else "ok"


def verst(merker: list[Merke]) -> tuple[Merke, int]:
    """Den dårligste statusen og hvor mange som har den. Eksempel: [ok, knirk, knirk] → (knirk, 2)."""
    if not merker:
        return "ok", 0
    v = max(merker, key=RANG.__getitem__)
    return v, (merker.count(v) if v != "ok" else 0)


def uten_kort_tog(meldinger: list[Melding]) -> list[Melding]:
    return [m for m in meldinger if m.tittel.strip().lower() not in KORT_TOG_TITLER]


async def _tur(entur: EnturKlient, innst: Innstillinger, s: Strekning, start: datetime, slutt: datetime,
               naa: datetime) -> Tur:
    minutter = max(30, int((slutt - start).total_seconds() // 60))
    terskel = innst.terskel_forsinkelse_min
    mine = sorted({t for v in innst.pendling.vinduer if v.strekning == s.id for t in v.mine_avganger})
    legs = await entur.direkte_reiser(s.fra, s.til, antall=100, tid=start, modus=s.transport, vindu=minutter)
    tog = marker_usikre([til_avgang(leg, terskel, mine, s.gangtid_min, s.gangtid_rask_min) for leg in legs])
    busser: list[Avgang] = []
    if s.transport == "rail":
        try:
            reiser = await entur.bussreiser(s.fra, s.til, antall=40, tid=start, vindu=minutter)
        except EnturFeil as e:
            log.warning("Buss for tog fremover: %s", e)
            reiser = []
        busser = nyttige_bussreiser([til_bussreise(r, terskel, mine, s.gangtid_min, s.gangtid_rask_min)
                                     for r in reiser], tog)
    alle = sorted((a for a in uten_felles_hendelser(tog + busser)
                   if a.planlagt_avgang < slutt and a.forventet_avgang >= naa), key=rekkefolge)
    meldinger = uten_kort_tog(samle_meldinger(alle))
    merke, antall = verst([merke_for(a) for a in alle])
    if meldinger and RANG[merke] < RANG["knirk"]:
        merke, antall = "knirk", 0  # et varsel uten at en bestemt avgang er rammet
    return Tur(strekning=s.id, navn=f"{s.fra_navn} → {s.til_navn}", transport=s.transport,
               avganger=alle, meldinger=meldinger, merke=merke, antall=antall)


def pendlerstrekninger(innst: Innstillinger) -> list[Strekning]:
    """Strekningene i pendlerprofilen, i rekkefølgen vinduene starter (morgen før ettermiddag)."""
    ider = dict.fromkeys(v.strekning for v in sorted(innst.pendling.vinduer, key=lambda v: v.fra))
    return [s for i in ider if (s := innst.strekning(i))]


async def beregn(entur: EnturKlient, innst: Innstillinger, naa: datetime) -> FremoverSvar:
    """Resten av dagen, og hver dag til og med neste pendlerdag: alle avgangene i begge retninger."""
    strekninger = pendlerstrekninger(innst)
    i_dag = naa.date()
    dager = [i_dag] + dager_fremover(innst, naa)
    def grenser(d: date) -> tuple[datetime, datetime]:
        slutt = datetime.combine(d + timedelta(days=1), time(0), TZ)
        return (naa if d == i_dag else datetime.combine(d, time(0), TZ)), slutt
    oppgaver = [(d, s) for d in dager for s in strekninger]
    turer = await asyncio.gather(*(_tur(entur, innst, s, *grenser(d), naa) for d, s in oppgaver))
    ut = []
    for d in dager:
        mine = [t for (dd, _), t in zip(oppgaver, turer) if dd == d]
        if d == i_dag and not any(t.avganger for t in mine):
            continue  # ingen avganger igjen i dag
        rangert = sorted(mine, key=lambda t: RANG[t.merke])
        merke = rangert[-1].merke if rangert else "ok"
        antall = sum(t.antall for t in mine if t.merke == merke)
        ut.append(Dag(dato=d, navn="Resten av dagen" if d == i_dag else dagnavn(d),
                      pendlerdag=d == i_dag or d.weekday() in innst.pendling.dager, i_dag=d == i_dag,
                      turer=mine, merke=merke, antall=antall, varsel=RANG[merke] >= RANG["knirk"]))
    return FremoverSvar(dager=ut, varsel=any(d.varsel for d in ut), oppdatert=naa)


def _hva(a: Avgang) -> str | None:
    if a.innstilt:
        return "innstilt"
    if a.buss_for_tog:
        return "buss for tog"
    if a.avvik:
        return a.avvik
    if a.belegg in ("staaplass", "fullt"):
        return "ståplass" if a.belegg == "staaplass" else "fullt"
    if trangt(a):
        return f"kort tog ({a.vogner} vogner)" if a.vogner else "kort tog"
    return None


def oppsummer(svar: FremoverSvar) -> list[str]:
    """Én linje per varsel, til Home Assistant.

    Eksempel: ["Mandag 14. des. · Brakerøya → Oslo S: Planlagt arbeid Drammen–Stokke",
               "Mandag 14. des. · Brakerøya → Oslo S: 07:08 innstilt"]
    """
    linjer = []
    for d in svar.dager:
        for t in d.turer:
            hode = f"{d.navn} · {t.navn}"
            linjer += [f"{hode}: {m.tittel}" for m in t.meldinger]
            vist = {m.tittel for m in t.meldinger}
            linjer += [f"{hode}: {a.tid} {h}" for a in t.avganger if (h := _hva(a)) and h not in vist]
    return linjer
