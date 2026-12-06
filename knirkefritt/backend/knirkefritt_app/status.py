"""Gjør Entur-data om til avganger med status, og velger hvilket tog du bør ta."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel

Status = Literal["knirkefritt", "knirk", "innstilt"]
Belegg = Literal["mye_plass", "faa_seter", "staaplass", "fullt"]

# Entur/SIRI occupancyStatus → vårt belegg. noData og ukjente verdier blir None.
BELEGG: dict[str, Belegg] = {
    "empty": "mye_plass",
    "manySeatsAvailable": "mye_plass",
    "fewSeatsAvailable": "faa_seter",
    "standingRoomOnly": "staaplass",
    "crushedStandingRoomOnly": "staaplass",
    "full": "fullt",
    "notAcceptingPassengers": "fullt",
}
TRANGT: set[str] = {"staaplass", "fullt"}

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
    belegg: Belegg | None = None  # der du går på; avgjør om du får sitteplass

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


def til_melding(s: dict) -> Melding | None:
    """Entur-situasjon → Melding, eller None hvis den mangler tittel."""
    tittel = _norsk(s.get("summary"))
    if not tittel:
        return None
    return Melding(id=s.get("id") or tittel, tittel=tittel, tekst=_norsk(s.get("description")),
                   hendelse=s.get("reportType") == "incident")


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

    meldinger = [m for s in leg.get("situations") or [] if (m := til_melding(s))]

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
        belegg=BELEGG.get(fra.get("occupancyStatus") or ""),
        gaa_senest_rask=forventet - timedelta(
            minutes=gangtid_min if gangtid_rask_min is None else gangtid_rask_min),
    )


def _hel(naa: datetime) -> datetime:
    return naa.replace(second=0, microsecond=0)


def kan_rekkes(avganger: list[Avgang], naa: datetime) -> list[Avgang]:
    """Avganger du rekker hjemmefra, i hvert fall hvis du skynder deg.

    Bruker forventet avgang, så et forsinket tog du ellers ville ha mistet, regnes med.
    """
    return [a for a in avganger if a.gaa_senest_rask >= _hel(naa)]


def ikke_gaatt(avganger: list[Avgang], naa: datetime) -> list[Avgang]:
    """Avganger som ikke har gått fra perrongen ennå (etter forventet avgang).

    Er du allerede på vei, vil du følge med på toget helt til det går,
    også om det blir forsinket eller innstilt mens du går.
    """
    return [a for a in avganger if a.forventet_avgang >= _hel(naa)]


def paa_vei(avganger: list[Avgang], naa: datetime) -> Avgang | None:
    """Første avgang det er for sent å gå hjemmefra til, men som ikke har gått ennå."""
    hel = _hel(naa)
    return next((a for a in avganger if a.gaa_senest_rask < hel <= a.forventet_avgang), None)


def maa_skynde(a: Avgang, naa: datetime) -> bool:
    """Er det for sent å gå i vanlig tempo? («Gå 07:50 · om 0 min» betyr at du må skynde deg.)"""
    return a.gaa_senest <= _hel(naa)


def _rekkes_rolig(a: Avgang, naa: datetime) -> bool:
    return not a.innstilt and not maa_skynde(a, naa)


def knirkefri(avganger: list[Avgang], naa: datetime) -> Avgang | None:
    """Den tidligste avgangen du rekker uten å løpe, som ikke er innstilt, og der du får sitteplass.

    Litt forsinkelse gjør ikke morgenen knirkete: den vises i listen, men endrer ikke valget.
    Ståplass gjør det: 30 minutter stående er en dårlig start på dagen.
    """
    return next((a for a in avganger if _rekkes_rolig(a, naa) and a.belegg not in TRANGT), None)


def skynd_deg(avganger: list[Avgang], naa: datetime) -> list[Avgang]:
    """Avganger før den knirkefrie som du bare rekker hvis du skynder deg."""
    rolig = knirkefri(avganger, naa)
    hel = _hel(naa)
    return [a for a in avganger
            if not a.innstilt and a.gaa_senest <= hel <= a.gaa_senest_rask
            and (rolig is None or a.planlagt_avgang < rolig.planlagt_avgang)]


def staaplass(avganger: list[Avgang], naa: datetime) -> list[Avgang]:
    """Avganger før den knirkefrie som du rekker (rolig eller ved å skynde deg), men med ståplass."""
    rolig = knirkefri(avganger, naa)
    hel = _hel(naa)
    return [a for a in avganger
            if not a.innstilt and a.belegg in TRANGT and a.gaa_senest_rask >= hel
            and (rolig is None or a.planlagt_avgang < rolig.planlagt_avgang)]


def del_opp(avganger: list[Avgang], naa: datetime, antall_senere: int = 4) -> tuple[list[Avgang], list[Avgang]]:
    """Deler avganger som ikke har gått i (hovedliste, senere), sortert etter avgangstid.

    Hovedlisten går til og med den knirkefrie avgangen, så alt før den vises med detaljer:
    tog du er på vei til, tog du må skynde deg til, tog med ståplass og innstilte tog.
    Senere vises kompakt.
    """
    alle = sorted(ikke_gaatt(avganger, naa), key=lambda a: a.planlagt_avgang)
    rolig = knirkefri(alle, naa)
    if rolig is None:
        return alle[:6], []
    i = alle.index(rolig) + 1
    return alle[:i], alle[i:i + antall_senere]


def _gaa_tekst(a: Avgang) -> str:
    return f"Ta {a.tid}, gå {a.gaa_senest:%H:%M}" if a.gaa_senest != a.forventet_avgang else f"Ta {a.tid}"


def lag_dom(avganger: list[Avgang], naa: datetime) -> Dom:
    """Samlet vurdering: går morgenen din uten knirk?

    - knirkefritt: det finnes et tog du rekker uten å løpe og får sitteplass på («få seter» nevnes)
    - knirk: bare tog med ståplass, eller tog du må skynde deg til
    - innstilt: ingen tog du rekker
    """
    alle = ikke_gaatt(avganger, naa)
    rolig = knirkefri(alle, naa)
    if rolig:
        tekst = _gaa_tekst(rolig) + (" · få seter" if rolig.belegg == "faa_seter" else "")
        return Dom(status="knirkefritt", tittel=TITLER["knirkefritt"], anbefalt=rolig.tid, undertekst=tekst,
                   gaa_senest=f"{rolig.gaa_senest:%H:%M}", gaa_senest_rask=f"{rolig.gaa_senest_rask:%H:%M}")
    trangt = next((a for a in alle if _rekkes_rolig(a, naa)), None)
    if trangt:
        return Dom(status="knirk", tittel="Fullt" if trangt.belegg == "fullt" else "Ståplass",
                   anbefalt=trangt.tid, undertekst=_gaa_tekst(trangt),
                   gaa_senest=f"{trangt.gaa_senest:%H:%M}", gaa_senest_rask=f"{trangt.gaa_senest_rask:%H:%M}")
    raske = skynd_deg(alle, naa)
    if raske:
        a = raske[0]
        return Dom(status="knirk", tittel="Skynd deg", anbefalt=a.tid,
                   undertekst=f"Ta {a.tid}, gå senest {a.gaa_senest_rask:%H:%M}",
                   gaa_senest=f"{a.gaa_senest:%H:%M}", gaa_senest_rask=f"{a.gaa_senest_rask:%H:%M}")
    if any(a.innstilt for a in alle):
        return Dom(status="innstilt", tittel=TITLER["innstilt"], anbefalt=None,
                   undertekst="Ingen tog du rekker går som planlagt")
    return Dom(status="innstilt", tittel="Ingen avganger", anbefalt=None,
               undertekst="Fant ingen direkte tog akkurat nå")
