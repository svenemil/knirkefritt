"""Gjør Entur-data om til avganger med status, og velger hvilket tog du bør ta."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["knirkefritt", "halvknirk", "knirk", "innstilt"]  # halvknirk brukes bare i Dom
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

# Vy melder kortere tog som en situasjon på avgangen: «Færre vogner», med
# «… kjører dessverre med 5 vogner i stedet for 10 vogner» i beskrivelsen.
KORT_TOG_TITLER = {"færre vogner", "fewer carriages"}
_VOGNER = re.compile(r"(\d+)\s+vogner\s+i stedet for\s+(\d+)", re.IGNORECASE)

TITLER: dict[Status, str] = {
    "knirkefritt": "Knirkefritt",
    "halvknirk": "Halvknirk",
    "knirk": "Litt knirk",
    "innstilt": "Stopp",
}


class Melding(BaseModel):
    id: str
    tittel: str
    tekst: str | None = None
    hendelse: bool  # True = akutt hendelse, False = generell info
    avganger: list[str] = []  # avgangene meldingen gjelder, «HH:MM»


class Del(BaseModel):
    """Én del av en reise med buss for tog. Eksempel: buss Sande → Drammen 22:54–23:25."""
    buss: bool
    linje: str | None = None  # «R13»; None for buss
    fra: str  # «Sande» (uten «stasjon»)
    til: str
    avgang: datetime
    ankomst: datetime
    spor: str | None = None


class Avgang(BaseModel):
    id: str
    linje: str | None
    linje_id: str | None = None  # «VYG:Line:R13», for å finne varsler på linjen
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
    kort_tog: bool = False  # færre vogner enn vanlig
    vogner: str | None = None  # «5 av 10», når Vy oppgir det
    avvik: str | None = None  # pågående hendelse, f.eks. «Stengt: Ål–Geilo»; gjør avgangen knirkete
    buss_for_tog: bool = False  # minst én del av reisen er buss for tog (avvik = «Buss for tog»)
    deler: list[Del] = []  # delene av reisen, bare for buss for tog
    stopp: list[str] = Field(default=[], exclude=True)  # stasjonene toget stopper på, fra og til medregnet
    bytter: int = 0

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


_TOM_GRUNN = re.compile(r"\s+på grunn av\s*\.", re.IGNORECASE)


def _rens(tekst: str | None) -> str | None:
    """Fjerner «på grunn av .» når Vy ikke har fylt inn grunnen, og gir None for tom tekst.

    Eksempel: «Toget er innstilt mellom Oslo S og Kongsberg på grunn av .» → «… og Kongsberg.»
    """
    if not tekst:
        return None
    tekst = _TOM_GRUNN.sub(".", tekst).strip()
    return tekst or None


def til_melding(s: dict) -> Melding | None:
    """Entur-situasjon → Melding, eller None hvis den mangler tittel."""
    tittel = _rens(_norsk(s.get("summary")))
    if not tittel:
        return None
    return Melding(id=s.get("id") or tittel, tittel=tittel, tekst=_rens(_norsk(s.get("description"))),
                   hendelse=s.get("reportType") == "incident")


def _alvor(tittel: str) -> int:
    """Hvilken hendelse som skal stå på raden når det er flere: lavest først.

    «Buss for tog …» sier hva du gjør, så «Stengt: …», «Innstilt …», andre, og til sist
    «Planlegger …», som bare sier at Vy jobber med saken.
    """
    t = tittel.strip().lower()
    for i, start in enumerate(("buss for tog", "stengt", "innstilt")):
        if t.startswith(start):
            return i
    return 4 if t.startswith("planlegger") else 3



def _minutter(fra: datetime, til: datetime) -> int:
    """Minutter mellom to klokkeslett slik de vises, uten sekunder.

    Eksempel: 12:38:00 → 12:39:40 er 1 minutt («12:38 +1 min → 12:39»), ikke 2.
    """
    hel = lambda t: t.replace(second=0, microsecond=0)  # noqa: E731
    return round((hel(til) - hel(fra)).total_seconds() / 60)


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
    kort_tog, vogner = _kort_tog(meldinger)
    # Akutte hendelser (ikke «Færre vogner», som har egen regel)
    hendelser = sorted((m.tittel for m in meldinger if m.hendelse
                        and m.tittel.strip().lower() not in KORT_TOG_TITLER), key=_alvor)
    avvik = None if innstilt else next(iter(hendelser), None)

    grunner: list[str] = []
    if innstilt:
        status: Status = "innstilt"
        grunner.append("Innstilt")
    else:
        if forsinkelse >= terskel_min:
            grunner.append(f"+{forsinkelse} min")
        elif forsinkelse_ank >= terskel_min:
            grunner.append(f"+{forsinkelse_ank} min ved ankomst")
        if avvik:
            grunner.append(avvik)
        status = "knirk" if grunner else "knirkefritt"

    return Avgang(
        id=(leg.get("serviceJourney") or {}).get("id") or planlagt.isoformat(),
        linje=(leg.get("line") or {}).get("publicCode"),
        linje_id=(leg.get("line") or {}).get("id"),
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
        kort_tog=kort_tog,
        avvik=avvik,
        vogner=vogner,
        gaa_senest_rask=forventet - timedelta(
            minutes=gangtid_min if gangtid_rask_min is None else gangtid_rask_min),
        stopp=[_sted(leg.get("fromPlace")), *(_sted(q) for q in leg.get("intermediateQuays") or []),
               _sted(leg.get("toPlace"))],
    )


BUSS_FOR_TOG = "Buss for tog"


def _sted(plass: dict | None) -> str:
    """«Drammen stasjon» → «Drammen», «Sande stasjon (buss)» → «Sande (buss)»."""
    navn = (plass or {}).get("name") or "?"
    return re.sub(r" [Ss]tasjon\b", "", navn)


def _er_buss(leg: dict) -> bool:
    return leg["mode"] == "bus"


def _del(leg: dict) -> Del:
    fra, til = leg["fromEstimatedCall"], leg["toEstimatedCall"]
    buss = _er_buss(leg)
    return Del(buss=buss, linje=(leg.get("line") or {}).get("publicCode"),  # «R13», eller «R23x» for bussen
               fra=_sted(leg.get("fromPlace")), til=_sted(leg.get("toPlace")),
               avgang=datetime.fromisoformat(fra["expectedDepartureTime"]),
               ankomst=datetime.fromisoformat(til["expectedArrivalTime"]),
               spor=None if buss else (fra.get("quay") or {}).get("publicCode"))


def _reisenavn(deler: list[Del]) -> str:
    """«Buss R23x», «Buss til Drammen, R13 videre» eller «R13 til Ål, buss videre · 2 bytter»."""
    navn = lambda d, stor: ("Buss" if stor else "buss") if d.buss else (d.linje or "tog")  # noqa: E731
    if len(deler) == 1:
        return f"Buss {deler[0].linje}" if deler[0].linje else "Buss"
    tekst = f"{navn(deler[0], True)} til {deler[0].til}, {navn(deler[1], False)} videre"
    return tekst + (f" · {len(deler) - 1} bytter" if len(deler) > 2 else "")


def til_bussreise(legs: list[dict], terskel_min: int, mine_avganger: list[str],
                  gangtid_min: int = 0, gangtid_rask_min: int | None = None) -> Avgang:
    """En reise med buss for tog (kanskje med bytte) som én avgang.

    Tidene er fra første avgang til siste ankomst. Går du fra stasjonen til en bussholdeplass,
    legges gangtiden Entur oppgir til din egen. Avgangen er alltid knirk, med avviket «Buss for tog».
    """
    kjoring = [leg for leg in legs if leg["mode"] != "foot"]
    forst, sist = kjoring[0], kjoring[-1]
    gange = sum(leg.get("duration") or 0 for leg in legs[:legs.index(forst)] if leg["mode"] == "foot")
    ekstra = -(-gange // 60)  # hele minutter, rundet opp
    # Gange etter siste del, f.eks. fra bussen på Strømsø torg til Drammen stasjon: kommer med i ankomsten
    gange_etter = sum(leg.get("duration") or 0 for leg in legs[legs.index(sist) + 1:] if leg["mode"] == "foot")
    etter = timedelta(minutes=-(-gange_etter // 60))
    situasjoner = {(sit.get("id") or str(sit.get("summary"))): sit
                   for leg in kjoring for sit in leg.get("situations") or []}
    samlet = forst | {"toEstimatedCall": sist["toEstimatedCall"], "situations": list(situasjoner.values())}
    rask = gangtid_min if gangtid_rask_min is None else gangtid_rask_min
    a = til_avgang(samlet, terskel_min, mine_avganger, gangtid_min + ekstra, rask + ekstra)
    deler = [_del(leg) for leg in kjoring]
    tog = next((leg for leg in kjoring if not _er_buss(leg)), None)
    grunner = [g for g in a.grunner if g == "Innstilt" or g.startswith("+")]
    return a.model_copy(update={
        "id": "+".join((leg.get("serviceJourney") or {}).get("id") or "?" for leg in kjoring),
        "linje": _reisenavn(deler),
        "linje_id": (tog.get("line") or {}).get("id") if tog else None,
        "spor": deler[0].spor,
        "retning": None,
        "buss_for_tog": True,
        "deler": deler,
        "bytter": len(deler) - 1,
        "avvik": None if a.innstilt else BUSS_FOR_TOG,
        "grunner": grunner if a.innstilt else grunner + [BUSS_FOR_TOG],
        "status": a.status if a.innstilt else "knirk",
        "kort_tog": False,
        "vogner": None,
        "planlagt_ankomst": a.planlagt_ankomst + etter,
        "forventet_ankomst": a.forventet_ankomst + etter,
    })


def nyttige_bussreiser(busser: list[Avgang], tog: list[Avgang]) -> list[Avgang]:
    """Alle bussreisene, uten dobbelt (samme avgang og ankomst).

    Står du på stasjonen og det går en buss for tog, skal den stå i listen, også når toget er
    raskere. Bussen er alltid knirk, så toget anbefales foran den. (`tog` brukes ikke lenger,
    men beholdes så kallene er like.)
    """
    ut, sett = [], set()
    for b in sorted(busser, key=lambda b: (b.forventet_avgang, b.forventet_ankomst)):
        noekkel = (b.forventet_avgang, b.forventet_ankomst)
        if noekkel not in sett:
            ut.append(b)
            sett.add(noekkel)
    return ut


def _kort_tog(meldinger: list[Melding]) -> tuple[bool, str | None]:
    """Kjører avgangen med færre vogner enn vanlig? Gir (kort_tog, «5 av 10» eller None)."""
    for m in meldinger:
        if m.tittel.strip().lower() in KORT_TOG_TITLER:
            treff = _VOGNER.search(m.tekst or "")
            return True, f"{treff[1]} av {treff[2]}" if treff else None
    return False, None


def trangt(a: Avgang) -> bool:
    """Gir avgangen en knirkete tur? Ståplass eller fullt, kort tog uten mye plass, eller et avvik
    som «Stengt: Ål–Geilo» eller «Færre spor: Oslo S».

    Kort tog med mye plass er bare halvknirk: det kan fortsatt anbefales.
    """
    return bool(a.avvik) or a.belegg in TRANGT or (a.kort_tog and a.belegg != "mye_plass")


def trang_tittel(a: Avgang) -> str:
    """Avviket («Stengt: Ål–Geilo»), ellers «Fullt», «Ståplass» eller «Kort tog»: det verste som gjelder."""
    return a.avvik or {"fullt": "Fullt", "staaplass": "Ståplass"}.get(a.belegg or "", "Kort tog")


def halvknirk(a: Avgang) -> bool:
    return a.kort_tog and a.belegg == "mye_plass"


def uten_felles_hendelser(avganger: list[Avgang]) -> list[Avgang]:
    """Fjerner hendelser som gjelder alle avgangene fra grunnene på hver avgang.

    «Færre spor: Oslo S» på alle togene sier noe om strekningen, ikke om ett tog. Den vises
    én gang øverst (via meldingene), og radene viser «I rute» eller forsinkelsen.
    """
    if len(avganger) < 2:
        return avganger
    felles = set.intersection(*({m.tittel for m in a.meldinger if m.hendelse} for a in avganger))
    if not felles:
        return avganger
    ut = []
    for a in avganger:
        grunner = [g for g in a.grunner if g not in felles]
        status = a.status if a.innstilt else ("knirk" if grunner else "knirkefritt")
        ut.append(a.model_copy(update={"grunner": grunner, "status": status}))
    return ut


_STENGT = re.compile(r"^\s*stengt:\s*(.+?)\s*[–—-]\s*(.+?)\s*$", re.IGNORECASE)
USIKKER = "Usikker"


def _stengte(tog: list[Avgang]) -> list[tuple[str, str, str]]:
    """Stengte strekninger som ligger på din strekning: [(tittel, fra, til)].

    «Stengt: Vestfossen–Mjøndalen» regnes med når minst ett tog på strekningen stopper på begge
    stasjonene (R12 Kongsberg → Oslo S), ikke når varselet bare følger linjen (R12 Drammen → Oslo S).
    """
    funnet: dict[str, tuple[str, str, str]] = {}
    for a in tog:
        stopp = {x.lower() for x in a.stopp}
        for m in a.meldinger:
            treff = _STENGT.match(m.tittel) if m.hendelse else None
            if treff and treff[1].lower() in stopp and treff[2].lower() in stopp:
                funnet.setdefault(m.tittel, (m.tittel, treff[1], treff[2]))
    return list(funnet.values())


def marker_usikre(tog: list[Avgang]) -> list[Avgang]:
    """Tog uten eget varsel blir usikre når en del av strekningen er stengt.

    Eksempel: Vestfossen–Mjøndalen er stengt, og R12 har varselet. F5 11:17 Kongsberg → Oslo S
    kjører samme vei uten å stoppe der, og har ikke fått varselet ennå. Den skal ikke vises som
    knirkefri: «Usikker: Vestfossen–Mjøndalen stengt».
    """
    stengte = _stengte(tog)
    if not stengte:
        return tog
    tekst = f"{USIKKER}: {stengte[0][1]}–{stengte[0][2]} stengt"
    ut = []
    for a in tog:
        if a.innstilt or a.buss_for_tog or any(m.tittel == s[0] for m in a.meldinger for s in stengte):
            ut.append(a)
            continue
        ut.append(a.model_copy(update={
            "avvik": a.avvik or tekst,
            "grunner": a.grunner + [tekst],
            "status": "knirk",
        }))
    return ut


def samle_meldinger(avganger: list[Avgang]) -> list[Melding]:
    """Én melding per tittel, med avgangene den gjelder.

    Eksempel: to «Færre vogner»-situasjoner på 05:38 og 06:38 → Melding(tittel="Færre vogner",
              avganger=["05:38", "06:38"])
    """
    samlet: dict[str, Melding] = {}
    for a in avganger:
        for m in a.meldinger:
            felles = samlet.setdefault(m.tittel, m.model_copy(update={"avganger": []}))
            if a.tid not in felles.avganger:
                felles.avganger.append(a.tid)
    # Gjelder den alle avgangene, er det ingen vits å liste dem
    alle = {a.tid for a in avganger}
    return [m.model_copy(update={"avganger": []}) if len(alle) > 1 and set(m.avganger) == alle else m
            for m in samlet.values()]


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
    return sorted((a for a in avganger if a.forventet_avgang >= _hel(naa)), key=rekkefolge)


def rekkefolge(a: Avgang) -> tuple:
    """Sorter som en avgangstavle: etter forventet avgang, så ankomst.

    Eksempel: 4 Vestli planlagt 13:10, nå 13:14, kommer etter 2 Østerås 13:13.
    Da anbefales Østerås, som går først og er fremme like tidlig.
    """
    return (a.forventet_avgang, a.forventet_ankomst)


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
    return next((a for a in avganger if _rekkes_rolig(a, naa) and not trangt(a)), None)


def skynd_deg(avganger: list[Avgang], naa: datetime) -> list[Avgang]:
    """Avganger før den knirkefrie som du bare rekker hvis du skynder deg."""
    rolig = knirkefri(avganger, naa)
    hel = _hel(naa)
    return [a for a in avganger
            if not a.innstilt and a.gaa_senest <= hel <= a.gaa_senest_rask
            and (rolig is None or a.planlagt_avgang < rolig.planlagt_avgang)]


def staaplass(avganger: list[Avgang], naa: datetime) -> list[Avgang]:
    """Avganger før den knirkefrie som du rekker (rolig eller ved å skynde deg), men med ståplass
    eller kort tog uten mye plass."""
    rolig = knirkefri(avganger, naa)
    hel = _hel(naa)
    return [a for a in avganger
            if not a.innstilt and trangt(a) and a.gaa_senest_rask >= hel
            and (rolig is None or a.planlagt_avgang < rolig.planlagt_avgang)]


def del_opp(avganger: list[Avgang], naa: datetime, antall_senere: int = 4,
            til: datetime | None = None, maks_senere: int = 8) -> tuple[list[Avgang], list[Avgang]]:
    """Deler avganger som ikke har gått i (hovedliste, senere), sortert etter avgangstid.

    Hovedlisten går til og med den knirkefrie avgangen, så alt før den vises med detaljer:
    tog du er på vei til, tog du må skynde deg til, tog med ståplass og innstilte tog.
    Senere vises kompakt: minst `antall_senere`, og alle som går før `til`, men høyst `maks_senere`
    (går det ofte, blir listen ellers veldig lang).
    """
    alle = ikke_gaatt(avganger, naa)
    rolig = knirkefri(alle, naa)
    if rolig is None:
        return alle[:6], []
    i = alle.index(rolig) + 1
    senere = [a for n, a in enumerate(alle[i:])
              if n < antall_senere or (til is not None and a.planlagt_avgang <= til)]
    return alle[:i], senere[:maks_senere]


def _gaa_tekst(a: Avgang) -> str:
    return f"Ta {a.tid}, gå {a.gaa_senest:%H:%M}" if a.gaa_senest != a.forventet_avgang else f"Ta {a.tid}"


def lag_dom(avganger: list[Avgang], naa: datetime) -> Dom:
    """Samlet vurdering: går morgenen din uten knirk?

    - knirkefritt: det finnes et tog du rekker uten å løpe og får sitteplass på («få seter» nevnes)
    - halvknirk: som knirkefritt, men toget er kort (færre vogner), selv om det er mye plass
    - knirk: bare tog med ståplass eller kort tog uten mye plass, eller tog du må skynde deg til
    - innstilt: ingen tog du rekker
    """
    alle = ikke_gaatt(avganger, naa)
    rolig = knirkefri(alle, naa)
    if rolig and halvknirk(rolig):
        vogner = f" ({rolig.vogner} vogner)" if rolig.vogner else ""
        return Dom(status="halvknirk", tittel=TITLER["halvknirk"], anbefalt=rolig.tid,
                   undertekst=f"{_gaa_tekst(rolig)} · kort tog{vogner}, mye plass",
                   gaa_senest=f"{rolig.gaa_senest:%H:%M}", gaa_senest_rask=f"{rolig.gaa_senest_rask:%H:%M}")
    if rolig:
        tekst = _gaa_tekst(rolig) + (" · få seter" if rolig.belegg == "faa_seter" else "")
        return Dom(status="knirkefritt", tittel=TITLER["knirkefritt"], anbefalt=rolig.tid, undertekst=tekst,
                   gaa_senest=f"{rolig.gaa_senest:%H:%M}", gaa_senest_rask=f"{rolig.gaa_senest_rask:%H:%M}")
    trang = next((a for a in alle if _rekkes_rolig(a, naa)), None)
    if trang:
        return Dom(status="knirk", tittel=trang_tittel(trang),
                   anbefalt=trang.tid, undertekst=_gaa_tekst(trang),
                   gaa_senest=f"{trang.gaa_senest:%H:%M}", gaa_senest_rask=f"{trang.gaa_senest_rask:%H:%M}")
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
