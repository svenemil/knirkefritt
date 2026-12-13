"""Fremover: pendlerturene som Nå-fanen ikke viser ennå.

Først pendlervinduene i dag som ikke har startet (vinduet du er i, hører til Nå-fanen), så
dagene fra i morgen til og med neste pendlerdag.

Eksempel mandag 07:15: i dag 14:00–18:00, og tirsdag. Eksempel lørdag kveld: søndag (ingen pendling, bare varsler) og mandag (avgangene i hvert
pendlervindu). En vanlig ukedagskveld: bare i morgen.

Rutetider, planlagt arbeid, buss for tog, kort tog og beleggsprognose ligger ofte i Entur
kvelden før. Akutte avvik kommer først samme dag, så dette er en prognose.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from .entur import EnturFeil, EnturKlient
from .innstillinger import Innstillinger, Tidsvindu
from .status import (
    KORT_TOG_TITLER,
    Avgang,
    Melding,
    nyttige_bussreiser,
    rekkefolge,
    samle_meldinger,
    til_avgang,
    til_bussreise,
    trangt,
    uten_felles_hendelser,
)

log = logging.getLogger(__name__)
TZ = ZoneInfo("Europe/Oslo")

UKEDAGER = ("Mandag", "Tirsdag", "Onsdag", "Torsdag", "Fredag", "Lørdag", "Søndag")
MAANEDER = ("jan.", "feb.", "mars", "apr.", "mai", "juni", "juli", "aug.", "sep.", "okt.", "nov.", "des.")


class Tur(BaseModel):
    strekning: str
    navn: str  # «Brakerøya → Oslo S»
    vindu: str  # navnet på pendlervinduet
    fra: str  # «05:00»
    til: str  # «11:00»
    transport: str = "rail"
    avganger: list[Avgang] = []  # tom på dager uten pendling
    meldinger: list[Melding] = []  # varsler, uten kort tog (det står på avgangen)
    varsel: bool = False


class Dag(BaseModel):
    dato: date
    navn: str  # «Mandag 14. des.» eller «I dag»
    pendlerdag: bool
    i_dag: bool = False  # bare vinduene som ikke har startet
    turer: list[Tur]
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


def er_varsel(avganger: list[Avgang], meldinger: list[Melding]) -> bool:
    """Prikk på fanen: et varsel, et avvik, buss for tog, en innstilt avgang, ståplass eller kort tog
    uten mye plass. Halvknirk (kort tog med mye plass) gir ikke prikk alene."""
    return bool(meldinger) or any(a.innstilt or trangt(a) for a in avganger)


def uten_kort_tog(meldinger: list[Melding]) -> list[Melding]:
    return [m for m in meldinger if m.tittel.strip().lower() not in KORT_TOG_TITLER]


async def _tur(entur: EnturKlient, innst: Innstillinger, v: Tidsvindu, dag: date, pendlerdag: bool) -> Tur | None:
    s = innst.strekning(v.strekning)
    if s is None:
        return None
    start = datetime.combine(dag, v.fra, TZ)
    slutt = datetime.combine(dag, v.til, TZ)
    minutter = max(30, int((slutt - start).total_seconds() // 60))
    tur = Tur(strekning=s.id, navn=f"{s.fra_navn} → {s.til_navn}", vindu=v.navn,
              fra=v.fra.strftime("%H:%M"), til=v.til.strftime("%H:%M"), transport=s.transport)
    terskel, mine = innst.terskel_forsinkelse_min, v.mine_avganger
    legs = await entur.direkte_reiser(s.fra, s.til, antall=40, tid=start, modus=s.transport, vindu=minutter)
    tog = [til_avgang(leg, terskel, mine, s.gangtid_min, s.gangtid_rask_min) for leg in legs]
    busser: list[Avgang] = []
    if s.transport == "rail":
        try:
            reiser = await entur.bussreiser(s.fra, s.til, antall=20, tid=start, vindu=minutter)
        except EnturFeil as e:
            log.warning("Buss for tog fremover: %s", e)
            reiser = []
        busser = nyttige_bussreiser([til_bussreise(r, terskel, mine, s.gangtid_min, s.gangtid_rask_min)
                                     for r in reiser], tog)
    alle = sorted((a for a in uten_felles_hendelser(tog + busser) if a.planlagt_avgang < slutt), key=rekkefolge)
    meldinger = uten_kort_tog(samle_meldinger(alle))
    tur.meldinger = meldinger
    tur.varsel = er_varsel(alle, meldinger)
    if pendlerdag:
        tur.avganger = alle
    return tur


def vinduer_resten_av_dagen(innst: Innstillinger, naa: datetime) -> list[Tidsvindu]:
    """Pendlervinduene i dag som ikke har startet ennå. Tom liste når i dag ikke er en pendlerdag."""
    if naa.weekday() not in innst.pendling.dager:
        return []
    return sorted((v for v in innst.pendling.vinduer if v.fra > naa.time()), key=lambda v: v.fra)


async def beregn(entur: EnturKlient, innst: Innstillinger, naa: datetime) -> FremoverSvar:
    vinduer = sorted(innst.pendling.vinduer, key=lambda v: v.fra)
    i_dag = naa.date()
    dager = dager_fremover(innst, naa)
    oppgaver = [(i_dag, True, v) for v in vinduer_resten_av_dagen(innst, naa)]
    oppgaver += [(d, d.weekday() in innst.pendling.dager, v) for d in dager for v in vinduer]
    turer = await asyncio.gather(*(_tur(entur, innst, v, d, p) for d, p, v in oppgaver))
    ut = []
    for d in ([i_dag] if oppgaver and oppgaver[0][0] == i_dag else []) + dager:
        pendlerdag = d == i_dag or d.weekday() in innst.pendling.dager
        mine = [t for (dd, _, _), t in zip(oppgaver, turer) if dd == d and t is not None]
        ut.append(Dag(dato=d, navn="I dag" if d == i_dag else dagnavn(d), pendlerdag=pendlerdag,
                      i_dag=d == i_dag, turer=mine, varsel=any(t.varsel for t in mine)))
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
