"""Historikk over avviksvarsler de siste 24 timene.

Entur viser bare varslene slik de er nå. Når Vy eller Bane NOR oppdaterer et varsel, for eksempel
fra «Redusert hastighet: Skøyen» til «Normal hastighet: Skøyen», byttes teksten ut, og når det er
over, forsvinner det. Derfor henter vi varslene jevnlig og tar vare på hver versjon selv.

Vi tar bare vare på varsler som angår en strekning: hele linjen, en stasjon på strekningen, eller et
tog som stopper på strekningen, der problemet er før du er fremme. «Innstilt Hauerseter–Dal» på R13
angår altså ikke Brakerøya → Oslo S, mens «Forsinket» ved Drammen gjør det.

Lagret i historikk.json:
    {"varsler": {<id>: {"id", "strekninger": {<strekning-id>: ["R13 12:08", ...]},
                        "versjoner": [{"versjon", "tid", "tittel", "tekst"}],
                        "opprettet", "sist_sett", "forsvant"}}}
Eldre oppføringer har "linjer" i stedet for "strekninger".
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from pydantic import BaseModel

from .innstillinger import DATA_DIR
from .status import _norsk, _rens

log = logging.getLogger("knirkefritt")

FIL = "historikk.json"
VARIGHET = timedelta(hours=24)


class Versjon(BaseModel):
    tid: datetime
    tittel: str
    tekst: str | None = None
    avganger: list[str] = []  # avgangene varselet gjelder, f.eks. ["R13 12:08"]; tom = hele linjen


class Hendelse(BaseModel):
    """Én linje i tidslinjen: varsler med samme tittel slått sammen.

    Eksempel: tittel «Innstilt Skøyen–Stabekk», fra 15:29, til None (pågår), antall 4 varsler.
    """
    tittel: str
    fra: datetime
    til: datetime | None  # None = pågår
    antall: int  # antall varsler med denne tittelen
    versjoner: list[Versjon]  # nyeste først
    avganger: list[str] = []  # alle avgangene varslene gjelder, f.eks. ["R13 10:05", "R13 10:35"]


@dataclass
class Omraade:
    """Det vi trenger å vite om en strekning for å se om et varsel angår den."""
    id: str
    fra: str
    til: str
    linjer: set[str] = field(default_factory=set)
    stopp: set[str] = field(default_factory=set)  # fra, til og stasjonene imellom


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


def ider(sted: dict | None) -> set[str]:
    """En stasjon har ofte to id-er: Oslo S er «NSR:StopPlace:337» (tog) med forelder «…:59872»."""
    sted = sted or {}
    return {i for i in (sted.get("id"), (sted.get("parent") or {}).get("id")) if i}


def _tur(sj: dict, omr: Omraade, stopp: set[str]) -> str | None:
    """«R13 12:08» hvis toget går fra → til og problemet (`stopp`) er før du er fremme, ellers None."""
    steder = [ider((p.get("quay") or {}).get("stopPlace")) for p in sj.get("passingTimes") or []]
    plass = lambda m: next((n for n, s in enumerate(steder) if s & m), None)  # noqa: E731
    i, j = plass({omr.fra}), plass({omr.til})
    if i is None or j is None or i >= j:
        return None
    if stopp and ((k := plass(stopp)) is None or k > j):
        return None
    avgang = ((sj["passingTimes"][i].get("departure") or {}).get("time") or "")[:5]
    return " ".join(x for x in ((sj.get("line") or {}).get("publicCode"), avgang) if x)


def treff(sit: dict, omr: Omraade) -> list[str] | None:
    """Angår varselet strekningen? None hvis ikke, ellers avgangene det gjelder (tom liste = hele linjen).

    Eksempel: «Forsinket» på R13 som går fra Drammen 10:05, ved Lillestrøm → None for Brakerøya → Oslo S.
    Samme tog ved Drammen → ["R13 10:08"] (tiden er avgangen fra Brakerøya).
    """
    avganger, hele = [], False
    for a in sit.get("affects") or []:
        stopp = ider(a.get("stopPlace"))
        if sj := a.get("serviceJourney"):
            if (navn := _tur(sj, omr, stopp)) and navn not in avganger:
                avganger.append(navn)
        elif (a.get("line") or {}).get("id") in omr.linjer and (not stopp or stopp & omr.stopp):
            hele = True
    if hele or avganger:
        return [] if hele else sorted(avganger, key=lambda x: x.split()[-1])
    return None


def oppdater(lager: dict, situasjoner: list[dict], naa: datetime, omraader: list[Omraade]) -> dict:
    """Tar med nye varsler og nye versjoner for strekningene, og merker varsler som er borte.

    `situasjoner` er Entur-situasjoner med id, version, versionedAtTime, creationTime,
    summary, description og affects.
    """
    varsler = lager.setdefault("varsler", {})
    sett = set()
    for sit in situasjoner:
        tittel = _rens(_norsk(sit.get("summary")))
        berort = {o.id: t for o in omraader if (t := treff(sit, o)) is not None}
        if not berort or not tittel:
            continue
        sid = sit["id"]
        sett.add(sid)
        tid = sit.get("versionedAtTime") or sit.get("creationTime") or naa.isoformat()
        tekst = _rens(_norsk(sit.get("description")))
        v = varsler.get(sid)
        if v is None:
            v = varsler[sid] = {"id": sid, "strekninger": {}, "versjoner": [],
                                "opprettet": sit.get("creationTime") or tid, "forsvant": None}
        v.setdefault("strekninger", {}).update(berort)
        v["sist_sett"] = naa.isoformat()
        v["forsvant"] = None
        siste = v["versjoner"][-1] if v["versjoner"] else None
        if not siste or (siste["tittel"], siste["tekst"]) != (tittel, tekst):
            v["versjoner"].append({"versjon": sit.get("version"), "tid": tid, "tittel": tittel, "tekst": tekst})

    for sid, v in varsler.items():
        if sid not in sett and not v.get("forsvant"):
            v["forsvant"] = naa.isoformat()
    return rydd(lager, naa)


def rydd(lager: dict, naa: datetime) -> dict:
    """Fjerner varsler som har vært borte i mer enn 24 timer."""
    grense = naa - VARIGHET
    lager["varsler"] = {sid: v for sid, v in lager.get("varsler", {}).items()
                        if not v.get("forsvant") or datetime.fromisoformat(v["forsvant"]) > grense}
    return lager


def for_strekning(lager: dict, strekning: str, linjer: set[str], naa: datetime) -> list[Hendelse]:
    """Tidslinjen for en strekning, gruppert på tittel, pågående først.

    `linjer` brukes bare for eldre oppføringer som ikke vet hvilke strekninger de angår.
    """
    grense = naa - VARIGHET
    grupper: dict[str, list[dict]] = {}
    for v in lager.get("varsler", {}).values():
        if "strekninger" in v:
            if strekning not in v["strekninger"]:
                continue
        elif not (set(v.get("linjer", [])) & linjer):
            continue
        if not v["versjoner"] or (v.get("forsvant") and datetime.fromisoformat(v["forsvant"]) <= grense):
            continue
        grupper.setdefault(v["versjoner"][-1]["tittel"], []).append(v)

    ut = []
    for tittel, vs in grupper.items():
        fra = min(datetime.fromisoformat(v["opprettet"]) for v in vs)
        borte = [v.get("forsvant") for v in vs]
        til = None if None in borte else max(datetime.fromisoformat(b) for b in borte)
        hvilke = {id(v): v.get("strekninger", {}).get(strekning, []) for v in vs}
        versjoner = sorted((Versjon(tid=datetime.fromisoformat(x["tid"]), tittel=x["tittel"], tekst=x["tekst"],
                                    avganger=hvilke[id(v)])
                            for v in vs for x in v["versjoner"]), key=lambda x: x.tid, reverse=True)
        avganger = sorted({a for a in hvilke.values() for a in a}, key=lambda x: x.split()[-1])
        ut.append(Hendelse(tittel=tittel, fra=fra, til=til, antall=len(vs), versjoner=versjoner,
                           avganger=avganger))
    # Pågående først, så etter når de startet
    ut.sort(key=lambda h: (h.til is not None, -h.fra.timestamp()))
    return ut
