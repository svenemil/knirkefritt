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

import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__
from .entur import EnturFeil, EnturKlient
from .innstillinger import (
    Innstillinger, lagre_innstillinger, lagre_tilstand, les_innstillinger, les_tilleggsvalg,
    les_tilstand,
)
from .profil import AktivStrekning, aktiv_strekning, velg_strekning
from .status import (
    Avgang, Dom, Melding, ikke_gaatt, lag_dom, maa_skynde, paa_vei, rolig_alternativ, til_avgang,
    velg_avganger,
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
    yield
    await app.state.entur.lukk()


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


class NaaSvar(BaseModel):
    strekning: AktivSvar
    dom: Dom
    avganger: list[Avgang]
    senere: list[Avgang]
    meldinger: list[Melding]
    oppdatert: datetime


class VelgStrekning(BaseModel):
    strekning: str | None


def _aktiv_svar(innst: Innstillinger, aktiv: AktivStrekning) -> AktivSvar:
    s = innst.strekning(aktiv.strekning_id)
    return AktivSvar(strekning=s.id, navn=s.navn, modus=aktiv.modus, vindu=aktiv.vindu,
                     manuell_til=aktiv.manuell_til, gangtid_min=s.gangtid_min,
                     gangtid_rask_min=s.gangtid_rask_min)


async def _hent_naa(request: Request, strekning_id: str | None) -> NaaSvar:
    innst = les_innstillinger()
    tid = naa()
    aktiv = aktiv_strekning(innst, les_tilstand(), tid)
    if strekning_id and strekning_id != aktiv.strekning_id:
        if not innst.strekning(strekning_id):
            raise HTTPException(404, f"Ukjent strekning: {strekning_id}")
        aktiv = AktivStrekning(strekning_id, "manuell")

    s = innst.strekning(aktiv.strekning_id)
    mine = [t for v in innst.pendling.vinduer if v.strekning == s.id for t in v.mine_avganger]

    try:
        legs = await request.app.state.entur.direkte_reiser(s.fra, s.til)
    except EnturFeil as e:
        log.warning("%s", e)
        raise HTTPException(502, str(e)) from e

    alle = [til_avgang(leg, innst.terskel_forsinkelse_min, mine,
                       s.gangtid_min, s.gangtid_rask_min) for leg in legs]
    hoved, senere = velg_avganger(ikke_gaatt(alle, tid))

    meldinger: dict[str, Melding] = {}
    for a in hoved:
        for m in a.meldinger:
            meldinger.setdefault(m.id, m)

    return NaaSvar(
        strekning=_aktiv_svar(innst, aktiv),
        dom=lag_dom(hoved, s.gangtid_min, tid, senere),
        avganger=hoved,
        senere=senere,
        meldinger=list(meldinger.values()),
        oppdatert=tid,
    )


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


@app.get("/api/ha")
async def api_ha(request: Request):
    """Flat struktur som er lett å bruke i `rest:`-sensorer i Home Assistant."""
    try:
        svar = await _hent_naa(request, None)
    except HTTPException as e:
        return JSONResponse(status_code=e.status_code, content={"status": "ukjent", "feil": e.detail})

    neste = svar.avganger[0] if svar.avganger else None
    anbefalt = next((a for a in svar.avganger + svar.senere if a.tid == svar.dom.anbefalt), None)
    underveis = paa_vei(svar.avganger, svar.oppdatert) if svar.strekning.gangtid_min else None
    gangtid = bool(anbefalt and svar.strekning.gangtid_min)
    skynd = gangtid and maa_skynde(anbefalt, svar.oppdatert)
    rolig = rolig_alternativ(anbefalt, svar.avganger + svar.senere, svar.oppdatert) if gangtid else None

    beskrivelse = svar.dom.undertekst
    if rolig:
        beskrivelse = (
            f"Skynd deg til {anbefalt.tid} (gå senest {anbefalt.gaa_senest_rask:%H:%M}, "
            f"fremme {anbefalt.forventet_ankomst:%H:%M}), eller gå rolig til {rolig.tid} "
            f"(gå {rolig.gaa_senest:%H:%M}, fremme {rolig.forventet_ankomst:%H:%M})"
        )
    elif gangtid:
        beskrivelse += (f" · skynd deg, gå senest {anbefalt.gaa_senest_rask:%H:%M}" if skynd
                        else f" · gå {anbefalt.gaa_senest:%H:%M}")
    return {
        "strekning": svar.strekning.navn,
        "strekning_id": svar.strekning.strekning,
        "modus": svar.strekning.modus,
        "status": svar.dom.status,
        "tittel": svar.dom.tittel,
        "anbefalt": svar.dom.anbefalt,
        "gangtid_min": svar.strekning.gangtid_min,
        "gaa_senest": anbefalt.gaa_senest.isoformat() if anbefalt else None,
        "gaa_om_min": _min_til(anbefalt.gaa_senest, svar.oppdatert) if anbefalt else None,
        "gaa_senest_rask": anbefalt.gaa_senest_rask.isoformat() if anbefalt else None,
        "skynd_deg": skynd,
        "fremme": anbefalt.forventet_ankomst.strftime("%H:%M") if anbefalt else None,
        "paa_vei": {
            "tid": underveis.tid,
            "forventet": underveis.forventet_avgang.strftime("%H:%M"),
            "gaar_om_min": _min_til(underveis.forventet_avgang, svar.oppdatert),
            "forsinkelse_min": underveis.forsinkelse_min,
            "innstilt": underveis.innstilt,
            "status": underveis.status,
            "spor": underveis.spor,
        } if underveis else None,
        "rolig_alternativ": {
            "tid": rolig.tid,
            "gaa_senest": rolig.gaa_senest.isoformat(),
            "gaa_om_min": _min_til(rolig.gaa_senest, svar.oppdatert),
            "fremme": rolig.forventet_ankomst.strftime("%H:%M"),
            "senere_fremme_min": int((rolig.forventet_ankomst - anbefalt.forventet_ankomst).total_seconds() // 60),
            "status": rolig.status,
        } if rolig else None,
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
             "gaa_senest_rask": a.gaa_senest_rask.strftime("%H:%M")}
            for a in svar.avganger
        ],
        "meldinger": [m.tittel for m in svar.meldinger],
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
