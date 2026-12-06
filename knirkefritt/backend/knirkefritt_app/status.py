"""Gjør Entur-data om til avganger med status, og velger hvilket tog du bør ta."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel

Status = Literal["knirkefritt", "knirk", "innstilt"]

TITLER: dict[Status, str] = {
    "knirkefritt": "Knirkefritt",
    "knirk": "Litt knirk",
    "innstilt": "Stopp",
}


class Melding(BaseModel):
    id: str
    tittel: str
    tekst: str | None = None
    hendelse: bool  # True = akutt hendelse, False = generell info


class Avgang(BaseModel):
    id: str
    linje: str | None
    spor: str | None
    retning: str | None
    planlagt_avgang: datetime
    forventet_avgang: datetime
    planlagt_ankomst: datetime
    forventet_ankomst: datetime
    forsinkelse_min: int
    sanntid: bool
    innstilt: bool
    status: Status
    grunner: list[str]
    min_avgang: bool
    meldinger: list[Melding]
    gaa_senest: datetime  # forventet avgang minus gangtid i vanlig tempo
    gaa_senest_rask: datetime  # forventet avgang minus gangtid når du skynder deg

    @property
    def tid(self) -> str:
        return self.planlagt_avgang.strftime("%H:%M")


class Dom(BaseModel):
    status: Status
    tittel: str
    anbefalt: str | None
    undertekst: str
    gaa_senest: str | None = None  # HH:MM, når gangtid er satt
    gaa_senest_rask: str | None = None


def _norsk(tekster: list[dict] | None) -> str | None:
    if not tekster:
        return None
    for spraak in ("nob", "no", "nor", "nno"):
        for t in tekster:
            if t.get("language") == spraak:
                return t["value"]
    return tekster[0]["value"]


def _minutter(fra: datetime, til: datetime) -> int:
    return round((til - fra).total_seconds() / 60)


def til_avgang(leg: dict, terskel_min: int, mine_avganger: list[str],
               gangtid_min: int = 0, gangtid_rask_min: int | None = None) -> Avgang:
    fra, til = leg["fromEstimatedCall"], leg["toEstimatedCall"]
    planlagt = datetime.fromisoformat(fra["aimedDepartureTime"])
    forventet = datetime.fromisoformat(fra["expectedDepartureTime"])
    planlagt_ank = datetime.fromisoformat(til["aimedArrivalTime"])
    forventet_ank = datetime.fromisoformat(til["expectedArrivalTime"])

    forsinkelse = max(0, _minutter(planlagt, forventet))
    forsinkelse_ank = max(0, _minutter(planlagt_ank, forventet_ank))
    innstilt = bool(fra.get("cancellation") or til.get("cancellation"))

    meldinger = []
    for s in leg.get("situations") or []:
        tittel = _norsk(s.get("summary"))
        if tittel:
            meldinger.append(Melding(
                id=s.get("id") or tittel,
                tittel=tittel,
                tekst=_norsk(s.get("description")),
                hendelse=s.get("reportType") == "incident",
            ))

    grunner: list[str] = []
    if innstilt:
        status: Status = "innstilt"
        grunner.append("Innstilt")
    else:
        if forsinkelse >= terskel_min:
            grunner.append(f"+{forsinkelse} min")
        elif forsinkelse_ank >= terskel_min:
            grunner.append(f"+{forsinkelse_ank} min ved ankomst")
        if any(m.hendelse for m in meldinger):
            grunner.append(next(m.tittel for m in meldinger if m.hendelse))
        status = "knirk" if grunner else "knirkefritt"

    return Avgang(
        id=(leg.get("serviceJourney") or {}).get("id") or planlagt.isoformat(),
        linje=(leg.get("line") or {}).get("publicCode"),
        spor=(fra.get("quay") or {}).get("publicCode"),
        retning=(fra.get("destinationDisplay") or {}).get("frontText"),
        planlagt_avgang=planlagt,
        forventet_avgang=forventet,
        planlagt_ankomst=planlagt_ank,
        forventet_ankomst=forventet_ank,
        forsinkelse_min=forsinkelse,
        sanntid=bool(fra.get("realtime")),
        innstilt=innstilt,
        status=status,
        grunner=grunner,
        min_avgang=planlagt.strftime("%H:%M") in mine_avganger,
        meldinger=meldinger,
        gaa_senest=forventet - timedelta(minutes=gangtid_min),
        gaa_senest_rask=forventet - timedelta(
            minutes=gangtid_min if gangtid_rask_min is None else gangtid_rask_min),
    )


def kan_rekkes(avganger: list[Avgang], naa: datetime) -> list[Avgang]:
    """Fjerner avganger du ikke rekker å gå til, selv om du skynder deg.

    Bruker forventet avgang, så et forsinket tog du ellers ville ha mistet, blir stående.
    """
    return [a for a in avganger if a.gaa_senest_rask >= naa.replace(second=0, microsecond=0)]


def ikke_gaatt(avganger: list[Avgang], naa: datetime) -> list[Avgang]:
    """Avganger som ikke har gått fra perrongen ennå (etter forventet avgang).

    Brukes for listen: er du allerede på vei, vil du følge med på toget helt til det går,
    også om det blir forsinket eller innstilt mens du går.
    """
    return [a for a in avganger if a.forventet_avgang >= naa.replace(second=0, microsecond=0)]


def paa_vei(avganger: list[Avgang], naa: datetime) -> Avgang | None:
    """Første avgang det er for sent å gå hjemmefra til, men som ikke har gått ennå."""
    hel = naa.replace(second=0, microsecond=0)
    return next((a for a in avganger if a.gaa_senest_rask < hel <= a.forventet_avgang), None)


def maa_skynde(a: Avgang, naa: datetime) -> bool:
    """Er det for sent å gå i vanlig tempo?

    Sann helt til avgangen forsvinner fra listen (se `kan_rekkes`), også det siste minuttet.
    """
    return a.gaa_senest <= naa.replace(second=0, microsecond=0)


def rolig_alternativ(valgt: Avgang, kandidater: list[Avgang], naa: datetime) -> Avgang | None:
    """Første senere avgang du rekker i vanlig tempo, når `valgt` krever at du skynder deg.

    Gir deg det du trenger for å velge selv: skynde deg nå, eller gå rolig og være fremme senere.
    """
    if not maa_skynde(valgt, naa):
        return None
    hel = naa.replace(second=0, microsecond=0)
    return next((a for a in kandidater
                 if a.planlagt_avgang > valgt.planlagt_avgang and not a.innstilt and a.gaa_senest >= hel),
                None)


def velg_avganger(avganger: list[Avgang], antall: int = 2) -> tuple[list[Avgang], list[Avgang]]:
    """Returnerer (hovedavganger, senere).

    Har du egne avganger blant de kommende, er det dem som vises øverst.
    Ellers vises de neste `antall` avgangene.
    """
    mine = [a for a in avganger if a.min_avgang]
    if mine:
        hoved = mine[:antall]
        # Bare én av dine avganger igjen? Fyll på med toget etter, så du har et alternativ.
        etter = [a for a in avganger if a.planlagt_avgang > hoved[-1].planlagt_avgang]
        hoved += etter[: antall - len(hoved)]
    else:
        hoved = avganger[:antall]
    if not hoved:
        return [], []
    senere = [a for a in avganger if a.planlagt_avgang > hoved[-1].planlagt_avgang]
    return hoved, senere[:4]


def lag_dom(hoved: list[Avgang], gangtid_min: int = 0, naa: datetime | None = None,
            senere: list[Avgang] | None = None) -> Dom:
    """Samlet vurdering og anbefaling.

    Med gangtid og `naa` anbefales bare tog du rekker hjemmefra. Tog du allerede er
    på vei til (se `paa_vei`), vises i listen, men anbefales ikke.
    """
    if gangtid_min and naa is not None:
        hoved = kan_rekkes(hoved + (senere or []), naa)[:2]
    if not hoved:
        return Dom(status="knirk", tittel="Ingen avganger", anbefalt=None,
                   undertekst="Fant ingen direkte tog akkurat nå")

    ok = [a for a in hoved if a.status == "knirkefritt"]
    if ok:
        valgt = ok[0]
    else:
        gaar = [a for a in hoved if not a.innstilt]
        if not gaar:
            return Dom(status="innstilt", tittel=TITLER["innstilt"], anbefalt=None,
                       undertekst="Begge avgangene er innstilt")
        valgt = min(gaar, key=lambda a: a.forventet_ankomst)

    undertekst = f"Ta {valgt.tid}"
    if valgt is not hoved[0]:
        undertekst += f" · {hoved[0].tid} har avvik"
    return Dom(status=valgt.status, tittel=TITLER[valgt.status], anbefalt=valgt.tid,
               undertekst=undertekst,
               gaa_senest=valgt.gaa_senest.strftime("%H:%M") if gangtid_min else None,
               gaa_senest_rask=valgt.gaa_senest_rask.strftime("%H:%M") if gangtid_min else None)
