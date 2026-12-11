"""Historikk over avviksvarsler de siste 24 timene.

Entur viser bare varslene slik de er nå. Når Vy eller Bane NOR oppdaterer et varsel, for eksempel
fra «Redusert hastighet: Skøyen» til «Normal hastighet: Skøyen», byttes teksten ut, og når det er
over, forsvinner det. Derfor henter vi varslene jevnlig og tar vare på hver versjon selv.

Lagret i historikk.json:
    {"varsler": {<id>: {"id", "linjer": [...], "versjoner": [{"versjon", "tid", "tittel", "tekst"}],
                        "opprettet", "sist_sett", "forsvant"}}}
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta

from pydantic import BaseModel

from .innstillinger import DATA_DIR
from .status import _norsk

log = logging.getLogger("knirkefritt")

FIL = "historikk.json"
VARIGHET = timedelta(hours=24)


class Versjon(BaseModel):
    tid: datetime
    tittel: str
    tekst: str | None = None


class Hendelse(BaseModel):
    """Én linje i tidslinjen: varsler med samme tittel slått sammen.

    Eksempel: tittel «Innstilt Skøyen–Stabekk», fra 15:29, til None (pågår), antall 4 varsler.
    """
    tittel: str
    fra: datetime
    til: datetime | None  # None = pågår
    antall: int  # antall varsler med denne tittelen
    versjoner: list[Versjon]  # nyeste først


def les() -> dict:
    fil = DATA_DIR / FIL
    try:
        return json.loads(fil.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"varsler": {}}
    except (OSError, ValueError) as e:
        log.warning("Kunne ikke lese %s, starter på nytt: %s", fil, e)
        return {"varsler": {}}


def lagre(lager: dict) -> None:
    fil = DATA_DIR / FIL
    fil.parent.mkdir(parents=True, exist_ok=True)
    tmp = fil.with_suffix(".tmp")
    tmp.write_text(json.dumps(lager, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(fil)


def _linjer(sit: dict) -> set[str]:
    """Linjene et varsel gjelder, fra «affects» (linje, eller avgang på en linje)."""
    ut = set()
    for a in sit.get("affects") or []:
        linje = a.get("line") or (a.get("serviceJourney") or {}).get("line")
        if linje and linje.get("id"):
            ut.add(linje["id"])
    return ut


def oppdater(lager: dict, situasjoner: list[dict], naa: datetime, linjer: set[str]) -> dict:
    """Tar med nye varsler og nye versjoner for `linjer`, og merker varsler som er borte.

    `situasjoner` er Entur-situasjoner med id, version, versionedAtTime, creationTime,
    summary, description og affects.
    """
    varsler = lager.setdefault("varsler", {})
    sett = set()
    for sit in situasjoner:
        berort = _linjer(sit) & linjer
        tittel = _norsk(sit.get("summary"))
        if not berort or not tittel:
            continue
        sid = sit["id"]
        sett.add(sid)
        tid = sit.get("versionedAtTime") or sit.get("creationTime") or naa.isoformat()
        tekst = _norsk(sit.get("description"))
        v = varsler.get(sid)
        if v is None:
            v = varsler[sid] = {"id": sid, "linjer": [], "versjoner": [],
                                "opprettet": sit.get("creationTime") or tid, "forsvant": None}
        v["linjer"] = sorted(set(v["linjer"]) | berort)
        v["sist_sett"] = naa.isoformat()
        v["forsvant"] = None
        siste = v["versjoner"][-1] if v["versjoner"] else None
        if not siste or (siste["tittel"], siste["tekst"]) != (tittel, tekst):
            v["versjoner"].append({"versjon": sit.get("version"), "tid": tid, "tittel": tittel, "tekst": tekst})

    for sid, v in varsler.items():
        if sid not in sett and not v.get("forsvant") and set(v["linjer"]) & linjer:
            v["forsvant"] = naa.isoformat()
    return rydd(lager, naa)


def rydd(lager: dict, naa: datetime) -> dict:
    """Fjerner varsler som har vært borte i mer enn 24 timer."""
    grense = naa - VARIGHET
    lager["varsler"] = {sid: v for sid, v in lager.get("varsler", {}).items()
                        if not v.get("forsvant") or datetime.fromisoformat(v["forsvant"]) > grense}
    return lager


def for_linjer(lager: dict, linjer: set[str], naa: datetime) -> list[Hendelse]:
    """Tidslinjen for en strekning: varslene på linjene, gruppert på tittel, nyeste først."""
    grense = naa - VARIGHET
    grupper: dict[str, list[dict]] = {}
    for v in lager.get("varsler", {}).values():
        if not (set(v["linjer"]) & linjer) or not v["versjoner"]:
            continue
        if v.get("forsvant") and datetime.fromisoformat(v["forsvant"]) <= grense:
            continue
        grupper.setdefault(v["versjoner"][-1]["tittel"], []).append(v)

    ut = []
    for tittel, vs in grupper.items():
        fra = min(datetime.fromisoformat(v["opprettet"]) for v in vs)
        borte = [v.get("forsvant") for v in vs]
        til = None if None in borte else max(datetime.fromisoformat(b) for b in borte)
        versjoner = sorted((Versjon(tid=datetime.fromisoformat(x["tid"]), tittel=x["tittel"], tekst=x["tekst"])
                            for v in vs for x in v["versjoner"]), key=lambda x: x.tid, reverse=True)
        ut.append(Hendelse(tittel=tittel, fra=fra, til=til, antall=len(vs), versjoner=versjoner))
    # Pågående først, så etter når de startet
    ut.sort(key=lambda h: (h.til is not None, -h.fra.timestamp()))
    return ut
