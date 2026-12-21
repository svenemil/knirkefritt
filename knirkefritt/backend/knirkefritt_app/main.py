"""Knirkefritt: API og webapp.

Endepunkter:
  GET  /api/naa                  status for aktiv (eller valgt) strekning
  GET  /api/aktiv-strekning      hvilken strekning som vises nå, og hvorfor
  POST /api/aktiv-strekning      velg strekning manuelt ({"strekning": id} eller null = Auto)
  GET  /api/innstillinger        strekninger og pendlerprofil
  PUT  /api/innstillinger        lagre strekninger og pendlerprofil
  GET  /api/ha                   flat JSON for REST-sensorer i Home Assistant
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__
from .entur import EnturFeil, EnturKlient, kodeomraader
from statistics import median

from . import fremover, historikk, statistikk
from .historikk import Hendelse
from .forhandsvis import oppsummer_per_modus
from .innstillinger import (
    TRANSPORT_NAVN, Innstillinger, NyStrekning, Strekning, lagre_innstillinger, lagre_tilstand, legg_til,
    les_innstillinger, les_tilleggsvalg, les_tilstand, slett,
)
from .profil import AktivStrekning, aktiv_strekning, velg_strekning
from .status import (
    Avgang, Dom, Melding, del_opp, lag_dom, nyttige_bussreiser, paa_vei, samle_meldinger, skynd_deg, staaplass,
    marker_usikre, til_avgang, til_bussreise, til_melding, trang_tittel, uten_felles_hendelser,
)

TZ = ZoneInfo("Europe/Oslo")
STATIC_DIR = Path(os.environ.get("KNIRKEFRITT_STATIC", Path(__file__).parents[2] / "frontend" / "dist"))

log = logging.getLogger("knirkefritt")


def naa() -> datetime:
    return datetime.now(TZ)


@asynccontextmanager
async def levetid(app: FastAPI):
    valg = les_tilleggsvalg()
    klientnavn = valg.get("et_client_name") or os.environ.get("ET_CLIENT_NAME") or "privat-knirkefritt"
    app.state.entur = EnturKlient(klientnavn)
    log.info("Knirkefritt %s startet (ET-Client-Name: %s)", __version__, klientnavn)
    app.state.bft_test = None
    jobber = [asyncio.create_task(_samle_varsler(app)),
              asyncio.create_task(_samle_statistikk(app)),
              asyncio.create_task(_se_etter_buss_for_tog(app))]  # MIDLERTIDIG
    yield
    for jobb in jobber:
        jobb.cancel()
    await app.state.entur.lukk()


VARSEL_INTERVALL = 300  # sekunder


async def _samle_varsler(app: FastAPI) -> None:
    """Henter avviksvarsler hvert 5. minutt og tar vare på historikken (se historikk.py)."""
    while True:
        try:
            await hent_varsler(app.state.entur)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 – jobben skal aldri stoppe
            log.exception("Henting av varsler feilet")
        await asyncio.sleep(VARSEL_INTERVALL)


STATISTIKK_INTERVALL = 600  # sekunder


async def _samle_statistikk(app: FastAPI) -> None:
    """Lagrer hvordan pendleravgangene gikk, hvert 10. minutt (se statistikk.py)."""
    while True:
        try:
            con = statistikk.koble()
            try:
                antall = await statistikk.samle(app.state.entur, les_innstillinger(), naa(), con)
            finally:
                con.close()
            if antall:
                log.info("Statistikk: lagret %d avganger", antall)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 – jobben skal aldri stoppe
            log.exception("Innsamling av statistikk feilet")
        await asyncio.sleep(STATISTIKK_INTERVALL)


# ---------- MIDLERTIDIG: testvarsel for buss for tog ----------
# Buss for tog (0.5.7) er bygget med egne testdata. Denne jobben ser etter ekte buss for tog i Entur
# på togstrekningene, så appen kan si fra når det går an å teste. Fjernes når det er testet.

BFT_INTERVALL = 2 * 3600  # sekunder


def bft_tider(tid: datetime, dager: int = 7) -> list[datetime]:
    """Nå, og kl. 10 og 23 hver dag den neste uka (planlagt arbeid er ofte kvelder og helger)."""
    tider = [tid]
    for d in range(dager + 1):
        dag = tid.date() + timedelta(days=d)
        tider += [t for k in (10, 23) if (t := datetime.combine(dag, time(k), TZ)) > tid]
    return tider


async def finn_buss_for_tog(entur: EnturKlient, strekninger, tid: datetime) -> tuple[str, datetime] | None:
    """Teksten til testvarselet og avgangstiden for første treff, eller None."""
    sett: set[str] = set()
    for s in strekninger:
        if s.transport != "rail" or s.par in sett:
            continue
        sett.add(s.par)
        for t in bft_tider(tid):
            try:
                reiser = await entur.bussreiser(s.fra, s.til, antall=3, tid=t)
            except EnturFeil as e:
                log.warning("Testsjekk buss for tog: %s", e)
                continue
            if reiser:
                start = next((l for l in reiser[0] if l.get("mode") != "foot"), reiser[0][0])
                avg = datetime.fromisoformat(start["fromEstimatedCall"]["expectedDepartureTime"]).astimezone(TZ)
                return (f"Buss for tog i Entur for {s.fra_navn} → {s.til_navn}, "
                        f"{_dagnavn(avg)} {avg:%H:%M}. Si fra til Claude.", avg)
    return None


def aktivt_testvarsel(funn: tuple[str, datetime] | None, tid: datetime) -> str | None:
    """Teksten, men bare til bussen har gått. Neste sjekk finner eventuelt en ny."""
    return funn[0] if funn and funn[1] >= tid else None


async def _se_etter_buss_for_tog(app: FastAPI) -> None:
    while True:
        try:
            app.state.bft_test = await finn_buss_for_tog(app.state.entur, les_innstillinger().strekninger, naa())
            if app.state.bft_test:
                log.info("Testvarsel: %s", app.state.bft_test[0])
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("Testsjekk for buss for tog feilet")
        # Har bussen gått før neste vanlige sjekk, se etter en ny rett etter at den gikk
        vent = BFT_INTERVALL
        if app.state.bft_test:
            vent = min(vent, max(60, (app.state.bft_test[1] - naa()).total_seconds() + 60))
        await asyncio.sleep(vent)

# ---------- slutt MIDLERTIDIG ----------


async def hent_varsler(entur: EnturKlient) -> None:
    """Én runde: finn linjene og stasjonene på strekningene, hent varslene og oppdater historikken."""
    innst, tid = les_innstillinger(), naa()
    lager = historikk.les()
    kjente = lager.setdefault("linjer", {})
    stopp = lager.setdefault("stopp", {})
    for s in innst.strekninger:
        try:
            legs = await entur.direkte_reiser(s.fra, s.til, antall=20, modus=s.transport)
        except EnturFeil:
            continue
        ids = {leg["line"]["id"] for leg in legs if (leg.get("line") or {}).get("id")}
        if ids:  # går det buss for tog, beholder vi linjene og stasjonene fra før
            kjente[s.id] = sorted(ids)
            stopp[s.id] = sorted({i for leg in legs for q in leg.get("intermediateQuays") or []
                                  for i in historikk.ider(q.get("stopPlace"))})
    kjente = lager["linjer"] = {sid: l for sid, l in kjente.items() if innst.strekning(sid)}
    lager["stopp"] = {sid: l for sid, l in stopp.items() if sid in kjente}
    omraader = [historikk.Omraade(id=s.id, fra=s.fra, til=s.til, linjer=set(kjente[s.id]),
                                  stopp={s.fra, s.til, *lager["stopp"].get(s.id, [])})
                for s in innst.strekninger if s.id in kjente]
    alle = {linje for l in kjente.values() for linje in l}
    situasjoner = await entur.varsler(kodeomraader(alle))
    historikk.lagre(historikk.oppdater(lager, situasjoner, tid, omraader))


app = FastAPI(title="Knirkefritt", version=__version__, lifespan=levetid)


# ---------- modeller for svar ----------

class AktivSvar(BaseModel):
    strekning: str
    navn: str
    modus: str
    vindu: str | None
    manuell_til: datetime | None
    gangtid_min: int
    gangtid_rask_min: int
    transport: str  # rail, metro, tram, bus eller water


class NaaSvar(BaseModel):
    strekning: AktivSvar
    dom: Dom
    avganger: list[Avgang]
    senere: list[Avgang]
    meldinger: list[Melding]
    oppdatert: datetime
    intervall_min: int | None = None  # typisk tid mellom avgangene
    ofte: bool = False  # går så ofte at appen viser den enkle visningen (se innstillingen ofte_min)
    historikk: list[Hendelse] = []  # avviksvarsler på linjene de siste 24 timene
    testvarsel: str | None = None  # MIDLERTIDIG: ekte buss for tog funnet i Entur


class VelgStrekning(BaseModel):
    strekning: str | None


def _aktiv_svar(innst: Innstillinger, aktiv: AktivStrekning) -> AktivSvar:
    s = innst.strekning(aktiv.strekning_id)
    return AktivSvar(strekning=s.id, navn=s.navn, modus=aktiv.modus, vindu=aktiv.vindu,
                     manuell_til=aktiv.manuell_til, gangtid_min=s.gangtid_min,
                     gangtid_rask_min=s.gangtid_rask_min, transport=s.transport)


async def _beregn(entur: EnturKlient, innst: Innstillinger, s: Strekning, tid: datetime):
    """Henter avganger for én strekning og gir (hovedavganger, senere, dom, intervall i minutter, meldinger)."""
    mine = [t for v in innst.pendling.vinduer if v.strekning == s.id for t in v.mine_avganger]
    legs = await entur.direkte_reiser(s.fra, s.til, antall=20, modus=s.transport)
    tog = marker_usikre([til_avgang(leg, innst.terskel_forsinkelse_min, mine, s.gangtid_min, s.gangtid_rask_min)
                         for leg in legs])
    # Buss for tog: egne avganger, også med bytte, når de er fremme før neste tog
    busser: list[Avgang] = []
    if s.transport == "rail":
        try:
            reiser = await entur.bussreiser(s.fra, s.til)
        except EnturFeil as e:
            log.warning("Buss for tog: %s", e)
            reiser = []
        busser = nyttige_bussreiser([til_bussreise(r, innst.terskel_forsinkelse_min, mine, s.gangtid_min,
                                                   s.gangtid_rask_min) for r in reiser], tog)
    alle = uten_felles_hendelser(tog + busser)
    hoved, senere = del_opp(alle, tid, til=_horisont(innst, s, tid))
    dom = lag_dom(alle, tid)
    if busser and not tog:
        # Bare buss: når går toget igjen? «Buss for tog · ta 22:54, gå 22:40 · neste vanlige tog man. 06:34»
        neste = await _buss_for_tog_dom(entur, s, tid)
        dom = dom.model_copy(update={"undertekst": f"{dom.undertekst} · {neste.undertekst}"})
    return hoved, senere, dom, _intervall(tog), samle_meldinger(hoved + senere)


HORISONT = timedelta(hours=3)


def _horisont(innst: Innstillinger, s: Strekning, tid: datetime) -> datetime:
    """Hvor langt frem listen viser avganger: til pendlervinduet for strekningen slutter, høyst 3 timer.

    Eksempel: morgenvindu 05:00–11:00, klokka er 05:30 → 08:30. Klokka er 10:00 → 11:00.
    Uten vindu for strekningen i dag: 3 timer frem.
    """
    maks = tid + HORISONT
    if tid.weekday() in innst.pendling.dager:
        for v in sorted(innst.pendling.vinduer, key=lambda v: v.fra):
            slutt = datetime.combine(tid.date(), v.til, TZ)
            if v.strekning == s.id and slutt > tid:
                return min(slutt, maks)
    return maks


async def _buss_for_tog_dom(entur: EnturKlient, s: Strekning, tid: datetime) -> Dom:
    """Går det bare buss for tog: når går neste tog? Ser opptil en uke frem, fra kl. 04 hver dag.

    Eksempel: Dom(status="knirk", tittel="Buss for tog", undertekst="neste vanlige tog man. 06:34")
    """
    for dager in range(1, 8):
        start = datetime.combine(tid.date() + timedelta(days=dager), time(4), TZ)
        legs = await entur.direkte_reiser(s.fra, s.til, antall=3, tid=start, modus="rail")
        if legs:
            avgang = datetime.fromisoformat(legs[0]["fromEstimatedCall"]["aimedDepartureTime"]).astimezone(TZ)
            dag = "i morgen" if dager == 1 else DAGER[avgang.weekday()]
            return Dom(status="knirk", tittel="Buss for tog", anbefalt=None,
                       undertekst=f"neste vanlige tog {dag} {avgang:%H:%M}")
    return Dom(status="knirk", tittel="Buss for tog", anbefalt=None, undertekst="ingen vanlige tog den neste uka")


def _intervall(alle: list[Avgang]) -> int | None:
    """Typisk antall minutter mellom avgangene (median), uten innstilte."""
    tider = sorted(a.planlagt_avgang for a in alle if not a.innstilt)
    mellom = [(b - a).total_seconds() / 60 for a, b in zip(tider, tider[1:]) if b > a]
    return round(median(mellom)) if mellom else None


async def _hent_naa(request: Request, strekning_id: str | None) -> NaaSvar:
    innst = les_innstillinger()
    tid = naa()
    aktiv = aktiv_strekning(innst, les_tilstand(), tid)
    if strekning_id and strekning_id != aktiv.strekning_id:
        if not innst.strekning(strekning_id):
            raise HTTPException(404, f"Ukjent strekning: {strekning_id}")
        aktiv = AktivStrekning(strekning_id, "manuell")

    s = innst.strekning(aktiv.strekning_id)
    try:
        hoved, senere, dom, intervall, meldinger = await _beregn(request.app.state.entur, innst, s, tid)
    except EnturFeil as e:
        log.warning("%s", e)
        raise HTTPException(502, str(e)) from e

    return NaaSvar(
        strekning=_aktiv_svar(innst, aktiv),
        dom=dom,
        avganger=hoved,
        senere=senere,
        meldinger=meldinger,
        oppdatert=tid,
        intervall_min=intervall,
        ofte=bool(innst.ofte_min and intervall and intervall <= innst.ofte_min),
        historikk=_historikk(s, hoved + senere, tid),
        testvarsel=aktivt_testvarsel(getattr(request.app.state, "bft_test", None), tid),
    )


def _historikk(s: Strekning, avganger: list[Avgang], tid: datetime) -> list[Hendelse]:
    lager = historikk.les()
    linjer = {a.linje_id for a in avganger if a.linje_id} | set(lager.get("linjer", {}).get(s.id, []))
    return historikk.for_strekning(lager, s.id, linjer, tid)


# ---------- API ----------

@app.get("/api/naa", response_model=NaaSvar)
async def api_naa(request: Request, strekning: str | None = None):
    return await _hent_naa(request, strekning)


@app.get("/api/aktiv-strekning", response_model=AktivSvar)
async def api_aktiv():
    innst = les_innstillinger()
    return _aktiv_svar(innst, aktiv_strekning(innst, les_tilstand(), naa()))


@app.post("/api/aktiv-strekning", response_model=AktivSvar)
async def api_velg(valg: VelgStrekning):
    innst = les_innstillinger()
    tid = naa()
    try:
        tilstand = velg_strekning(innst, les_tilstand(), valg.strekning, tid)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    lagre_tilstand(tilstand)
    return _aktiv_svar(innst, aktiv_strekning(innst, tilstand, tid))


@app.get("/api/innstillinger", response_model=Innstillinger)
async def api_innstillinger():
    return les_innstillinger()


@app.put("/api/innstillinger", response_model=Innstillinger)
async def api_lagre_innstillinger(innst: Innstillinger):
    lagre_innstillinger(innst)
    return innst


def _hel(t: datetime) -> datetime:
    return t.replace(second=0, microsecond=0)


def _min_til(maal: datetime, fra: datetime) -> int:
    return max(0, int((maal - _hel(fra)).total_seconds() // 60))


# ---------- strekninger: søk, forhåndsvisning, legg til, slett, oversikt ----------

@app.get("/api/sok")
async def api_sok(request: Request, q: str = ""):
    """Jernbanestasjoner som passer med `q`."""
    try:
        return await request.app.state.entur.sok_stasjoner(q)
    except EnturFeil as e:
        raise HTTPException(502, str(e)) from e


DAGER = ("man.", "tir.", "ons.", "tor.", "fre.", "lør.", "søn.")
MAANEDER = ("jan.", "feb.", "mars", "apr.", "mai", "juni", "juli", "aug.", "sep.", "okt.", "nov.", "des.")


def _neste_hverdagsmorgener(fra: datetime) -> list[datetime]:
    """Neste hverdag kl. 07, og samme dag uka etter (for lengre stengninger)."""
    dag = fra.date() + timedelta(days=1)
    while dag.weekday() >= 5:
        dag += timedelta(days=1)
    morgen = datetime.combine(dag, time(7), TZ)
    return [morgen, morgen + timedelta(days=7)]


def _dagnavn(t: datetime) -> str:
    return f"{DAGER[t.weekday()]} {t.day}. {MAANEDER[t.month - 1]}"


@app.get("/api/forhandsvis")
async def api_forhandsvis(request: Request, fra: str, til: str):
    """Hvilke transportmidler går direkte, med hvilke linjer, hvor ofte og hvor lenge tar det?

    Går det buss for tog nå, ser vi på neste hverdag i stedet, så du kan legge til strekningen likevel.
    Eksempel: {"direkte": True, "transporter": [{"transport": "rail", "linjer": ["RE11", "RX11"], ...,
               "dag": "man. 7. des."}], "buss_for_tog": ["Planlagt arbeid: Drammen–Stokke"]}
    """
    if fra == til:
        raise HTTPException(400, "Fra og til må være to forskjellige stasjoner")
    entur = request.app.state.entur
    try:
        legs = await entur.direkte_reiser(fra, til, antall=20, modus=None)
        svar = oppsummer_per_modus(legs) | {"buss_for_tog": None}
        if any(leg["mode"] == "rail" for leg in legs):
            return svar
        bft = await entur.buss_for_tog(fra, til)
        if bft is None and legs:
            return svar
        svar["buss_for_tog"] = None if bft is None else [m.tittel for sit in bft if (m := til_melding(sit))]
        # Ingenting nå, eller buss for tog: hvordan ser det ut på en vanlig hverdag?
        for tid in _neste_hverdagsmorgener(naa()):
            senere = await entur.direkte_reiser(fra, til, antall=20, tid=tid,
                                                modus="rail" if bft is not None else None)
            if senere:
                kjente = {t["transport"] for t in svar["transporter"]}
                svar["transporter"] += [t | {"dag": _dagnavn(tid)}
                                        for t in oppsummer_per_modus(senere)["transporter"]
                                        if t["transport"] not in kjente]
                svar["direkte"] = True
                break
        return svar
    except EnturFeil as e:
        raise HTTPException(502, str(e)) from e


@app.post("/api/strekninger")
async def api_ny_strekning(ny: NyStrekning):
    try:
        innst, ny_strekning = legg_til(les_innstillinger(), ny)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    lagre_innstillinger(innst)
    return {"strekning": ny_strekning, "innstillinger": innst}


@app.delete("/api/strekninger/{strekning_id}", response_model=Innstillinger)
async def api_slett_strekning(strekning_id: str, begge: bool = True):
    try:
        innst = slett(les_innstillinger(), strekning_id, begge)
    except KeyError as e:
        raise HTTPException(404, f"Ukjent strekning: {strekning_id}") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    lagre_innstillinger(innst)
    return innst


@app.get("/api/oversikt")
async def api_oversikt(request: Request):
    """Status for hver favoritt, i retningen du ville åpnet den: aktiv, sist brukt eller første."""
    innst, tilstand, tid = les_innstillinger(), les_tilstand(), naa()
    aktiv = aktiv_strekning(innst, tilstand, tid).strekning_id
    valgte: list[Strekning] = []
    for par in dict.fromkeys(s.par for s in innst.strekninger if s.favoritt):
        gruppe = [s for s in innst.strekninger if s.par == par]
        foretrukket = aktiv if any(s.id == aktiv for s in gruppe) else tilstand.sist_brukt.get(par)
        valgte.append(next((s for s in gruppe if s.id == foretrukket), gruppe[0]))

    async def en(s: Strekning) -> dict:
        try:
            _, _, dom, _, _ = await _beregn(request.app.state.entur, innst, s, tid)
            return {"par": s.par, "strekning": s.id, "status": dom.status, "anbefalt": dom.anbefalt}
        except EnturFeil:
            return {"par": s.par, "strekning": s.id, "status": "ukjent", "anbefalt": None}

    return await asyncio.gather(*(en(s) for s in valgte))


def _periode(h: Hendelse) -> str:
    """«17:09–nå Normal hastighet: Skøyen»"""
    til = h.til.astimezone(TZ).strftime("%H:%M") if h.til else "nå"
    return f"{h.fra.astimezone(TZ):%H:%M}–{til} {h.tittel}"


FREMOVER_CACHE = 300  # sekunder; rutetider og prognoser for i morgen endrer seg sjelden


async def _hent_fremover(request: Request) -> fremover.FremoverSvar:
    tid = naa()
    lagret = getattr(request.app.state, "fremover", None)
    if lagret and (tid - lagret.oppdatert).total_seconds() < FREMOVER_CACHE:
        return lagret
    try:
        svar = await fremover.beregn(request.app.state.entur, les_innstillinger(), tid)
    except EnturFeil as e:
        log.warning("%s", e)
        raise HTTPException(502, str(e)) from e
    request.app.state.fremover = svar
    return svar


@app.get("/api/statistikk", response_model=statistikk.StatistikkSvar)
async def api_statistikk(strekning: str | None = None, periode: int = 20):
    """Punktlighet for én pendlerstrekning, de siste `periode` pendlerdagene med data (20 eller 60)."""
    innst = les_innstillinger()
    if strekning is None:
        strekning = aktiv_strekning(innst, les_tilstand(), naa()).strekning_id
    con = statistikk.koble()
    try:
        return statistikk.svar(con, innst, strekning, naa(), max(1, min(periode, 260)))
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    finally:
        con.close()


@app.get("/api/fremover", response_model=fremover.FremoverSvar)
async def api_fremover(request: Request):
    """Pendlerturene fra i morgen til og med neste pendlerdag (fanen Fremover)."""
    return await _hent_fremover(request)


async def _ha_fremover(request: Request) -> dict | None:
    """Varsler for neste pendlerdag, til et varsel kvelden før. None når Entur ikke svarer."""
    try:
        f = await _hent_fremover(request)
    except HTTPException:
        return None
    return {"varsel": f.varsel, "dager": [d.navn for d in f.dager], "varsler": fremover.oppsummer(f)}


@app.get("/api/ha")
async def api_ha(request: Request):
    """Flat struktur som er lett å bruke i `rest:`-sensorer i Home Assistant."""
    try:
        svar = await _hent_naa(request, None)
    except HTTPException as e:
        return JSONResponse(status_code=e.status_code, content={"status": "ukjent", "feil": e.detail})

    liste = svar.avganger + svar.senere
    neste = svar.avganger[0] if svar.avganger else None
    anbefalt = next((a for a in liste if a.tid == svar.dom.anbefalt), None)
    gangtid = bool(svar.strekning.gangtid_min)
    underveis = paa_vei(svar.avganger, svar.oppdatert) if gangtid else None
    skynd = svar.dom.tittel == "Skynd deg" and anbefalt is not None
    # Er det et tidligere tog du rekker hvis du skynder deg? Da får du begge valgene.
    raske = skynd_deg(liste, svar.oppdatert) if gangtid and not skynd else []
    raskt = raske[0] if raske else None
    # Et tidligere tog med ståplass, hvis du heller vil være fremme tidligere enn å sitte
    trange = staaplass(liste, svar.oppdatert) if svar.dom.status in ("knirkefritt", "halvknirk") else []
    trangt = trange[0] if trange else None

    beskrivelse = svar.dom.undertekst
    if trangt:
        beskrivelse += (f" · {trangt.tid}: {trangt.linje} ({trangt.avvik.lower()})" if trangt.buss_for_tog
                        else f" · {trangt.tid}: {trangt.avvik}" if trangt.avvik
                        else f" · {trangt.tid} har bare ståplass" if trangt.belegg in ("staaplass", "fullt")
                        else f" · {trangt.tid} er et kort tog")
    if raskt:
        beskrivelse += (f" · eller skynd deg til {raskt.tid} (gå senest {raskt.gaa_senest_rask:%H:%M}, "
                        f"fremme {raskt.forventet_ankomst:%H:%M})")
    return {
        "strekning": svar.strekning.navn,
        "strekning_id": svar.strekning.strekning,
        "transportmiddel": TRANSPORT_NAVN.get(svar.strekning.transport, svar.strekning.transport),
        "intervall_min": svar.intervall_min,
        "modus": svar.strekning.modus,
        "status": svar.dom.status,
        "tittel": svar.dom.tittel,
        "anbefalt": svar.dom.anbefalt,
        "gangtid_min": svar.strekning.gangtid_min,
        "gaa_senest": (anbefalt.gaa_senest_rask if skynd else anbefalt.gaa_senest).isoformat() if anbefalt else None,
        "gaa_om_min": _min_til(anbefalt.gaa_senest_rask if skynd else anbefalt.gaa_senest, svar.oppdatert)
        if anbefalt else None,
        "gaa_senest_rask": anbefalt.gaa_senest_rask.isoformat() if anbefalt else None,
        "skynd_deg": bool(skynd),
        "fremme": anbefalt.forventet_ankomst.strftime("%H:%M") if anbefalt else None,
        "belegg": anbefalt.belegg if anbefalt else None,
        "kort_tog": anbefalt.kort_tog if anbefalt else None,
        "vogner": anbefalt.vogner if anbefalt else None,
        "buss_for_tog": anbefalt.buss_for_tog if anbefalt else False,
        "bytter": [d.til for d in anbefalt.deler[:-1]] if anbefalt else [],
        "fremover": await _ha_fremover(request),
        "paa_vei": {
            "tid": underveis.tid,
            "forventet": underveis.forventet_avgang.strftime("%H:%M"),
            "gaar_om_min": _min_til(underveis.forventet_avgang, svar.oppdatert),
            "forsinkelse_min": underveis.forsinkelse_min,
            "innstilt": underveis.innstilt,
            "status": underveis.status,
            "spor": underveis.spor,
        } if underveis else None,
        "skynd_alternativ": {
            "tid": raskt.tid,
            "gaa_senest": raskt.gaa_senest_rask.isoformat(),
            "gaa_om_min": _min_til(raskt.gaa_senest_rask, svar.oppdatert),
            "fremme": raskt.forventet_ankomst.strftime("%H:%M"),
            "tidligere_fremme_min": int((anbefalt.forventet_ankomst - raskt.forventet_ankomst).total_seconds() // 60),
            "status": raskt.status,
        } if raskt and anbefalt else None,
        "staaplass_alternativ": {
            "tid": trangt.tid,
            "gaa_senest": trangt.gaa_senest.isoformat(),
            "fremme": trangt.forventet_ankomst.strftime("%H:%M"),
            "belegg": trangt.belegg,
            "kort_tog": trangt.kort_tog,
            "grunn": trang_tittel(trangt),
        } if trangt else None,
        "beskrivelse": beskrivelse,
        "avvik": any(a.status != "knirkefritt" for a in svar.avganger) or bool(svar.meldinger),
        "neste_tid": neste.tid if neste else None,
        "neste_status": neste.status if neste else None,
        "neste_forsinkelse_min": neste.forsinkelse_min if neste else None,
        "avganger": [
            {"tid": a.tid, "status": a.status, "forsinkelse_min": a.forsinkelse_min,
             "innstilt": a.innstilt, "spor": a.spor, "linje": a.linje,
             "forventet": a.forventet_avgang.strftime("%H:%M"), "grunner": a.grunner,
             "gaa_senest": a.gaa_senest.strftime("%H:%M"),
             "gaa_senest_rask": a.gaa_senest_rask.strftime("%H:%M"), "knirkefri": a.tid == svar.dom.anbefalt,
             "belegg": a.belegg, "kort_tog": a.kort_tog, "vogner": a.vogner, "avvik": a.avvik,
             "buss_for_tog": a.buss_for_tog, "bytter": [d.til for d in a.deler[:-1]]}
            for a in svar.avganger
        ],
        "meldinger": [f"{m.tittel} ({', '.join(m.avganger)})" if m.avganger else m.tittel
                      for m in svar.meldinger],
        "historikk": [_periode(h) for h in svar.historikk],
        "oppdatert": svar.oppdatert.isoformat(),
    }


@app.get("/api/helse")
async def api_helse():
    return {"ok": True, "versjon": __version__}


# ---------- webapp ----------

if STATIC_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets", check_dir=False), name="assets")

    @app.get("/{sti:path}", include_in_schema=False)
    async def webapp(sti: str):
        fil = (STATIC_DIR / sti).resolve()
        if sti and fil.is_file() and STATIC_DIR.resolve() in fil.parents:
            headers = {"Cache-Control": "no-cache"} if fil.name in ("sw.js", "manifest.webmanifest") else None
            return FileResponse(fil, headers=headers)
        return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})
else:
    log.warning("Fant ikke frontend i %s, serverer bare API", STATIC_DIR)
