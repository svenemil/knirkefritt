"""Klient for Entur Journey Planner v3 (GraphQL)."""

from __future__ import annotations

import time as _time
from datetime import datetime

import httpx

URL = "https://api.entur.io/journey-planner/v3/graphql"
GEOCODER = "https://api.entur.io/geocoder/v1/autocomplete"

# Transportmidlene vi støtter, i fast rekkefølge (Entur-navn)
MODUSER = ("rail", "metro", "tram", "bus", "water")

# Holdeplasskategorier i Entur Geocoder → transportmiddel
KATEGORIER = {
    "railStation": "rail",
    "metroStation": "metro",
    "tramStation": "tram", "onstreetTram": "tram",
    "busStation": "bus", "onstreetBus": "bus", "coachStation": "bus",
    "ferryStop": "water", "ferryPort": "water", "harbourPort": "water",
}

SPORRING = """
query Reiser($fra: String!, $til: String!, $antall: Int!, $tid: DateTime, $vindu: Int) {
  trip(
    from: {place: $fra}
    to: {place: $til}
    dateTime: $tid
    numTripPatterns: $antall
    searchWindow: $vindu
    modes: {transportModes: [MODUSER]}
    includeRealtimeCancellations: true
    includePlannedCancellations: true
  ) {
    tripPatterns {
      legs {
        mode
        transportSubmode
        duration
        fromPlace { name }
        toPlace { name }
        line { id publicCode }
        serviceJourney { id }
        intermediateQuays { name stopPlace { id parent { id } } }
        fromEstimatedCall {
          aimedDepartureTime expectedDepartureTime realtime cancellation occupancyStatus
          quay { publicCode }
          destinationDisplay { frontText }
        }
        toEstimatedCall { aimedArrivalTime expectedArrivalTime cancellation }
        situations {
          id
          reportType
          summary { value language }
          description { value language }
        }
      }
    }
  }
}
"""


VARSLER = """
query Varsler($kodeomraader: [String!]) {
  situations(codespaces: $kodeomraader) {
    id version creationTime versionedAtTime
    summary { value language }
    description { value language }
    affects {
      ... on AffectedLine { line { id } }
      ... on AffectedServiceJourney { serviceJourney { ...Tur } }
      ... on AffectedStopPlaceOnLine { line { id } stopPlace { id parent { id } } }
      ... on AffectedStopPlaceOnServiceJourney { serviceJourney { ...Tur } stopPlace { id parent { id } } }
    }
  }
}

fragment Tur on ServiceJourney {
  line { id publicCode }
  passingTimes { departure { time } quay { stopPlace { id parent { id } } } }
}
"""

# Linje-id-er har operatørens kodeområde («VYG:Line:R13»), men Vy sine varsler ligger under NSB.
VARSEL_KODEOMRAADER = {"VYG": ["NSB", "VYG"]}


def kodeomraader(linjer: set[str]) -> list[str]:
    """Kodeområdene vi må spørre om varsler for. Eksempel: {"VYG:Line:R13", "RUT:Line:1"} → ["NSB", "RUT", "VYG"]."""
    ut = set()
    for linje in linjer:
        kode = linje.split(":", 1)[0]
        ut.update(VARSEL_KODEOMRAADER.get(kode, [kode]))
    return sorted(ut)


BUSS_FOR_TOG = "{transportMode: rail}, {transportMode: bus, transportSubModes: [railReplacementBus]}"


def _er_buss_for_tog(leg: dict) -> bool:
    return leg["mode"] == "bus" and leg.get("transportSubmode") == "railReplacementBus"


class EnturFeil(Exception):
    pass


class EnturKlient:
    def __init__(self, klientnavn: str, cache_sekunder: int = 30):
        self._http = httpx.AsyncClient(
            timeout=10,
            headers={"ET-Client-Name": klientnavn, "Content-Type": "application/json"},
        )
        self._cache: dict[tuple, tuple[float, list[dict]]] = {}
        self._cache_sekunder = cache_sekunder

    async def lukk(self) -> None:
        await self._http.aclose()

    async def direkte_reiser(self, fra: str, til: str, antall: int = 12,
                             tid: datetime | None = None, modus: str | None = "rail",
                             vindu: int = 240) -> list[dict]:
        """Reiser uten bytte, som liste av «legs» (én avgang per reise).

        `modus` er ett av MODUSER, eller None for alle (brukes når du legger til en strekning).
        """
        moduser = MODUSER if modus is None else (modus,)
        if any(m not in MODUSER for m in moduser):
            raise ValueError(f"Ukjent transportmiddel: {modus}")
        moduser_gql = ", ".join(f"{{transportMode: {m}}}" for m in moduser)
        reiser = []
        for moenster in await self._reiser(fra, til, antall, tid, moduser_gql, vindu):
            kjoring = [leg for leg in moenster["legs"] if leg["mode"] != "foot"]
            if len(kjoring) == 1 and kjoring[0]["mode"] in moduser:
                reiser.append(kjoring[0])
        return reiser

    async def buss_for_tog(self, fra: str, til: str, tid: datetime | None = None) -> list[dict] | None:
        """Går det buss for tog på strekningen? None hvis ikke, ellers Entur-situasjonene (kan være tom)."""
        moenstre = await self._reiser(fra, til, 6, tid, BUSS_FOR_TOG, med_innstilte=False)
        legs = [leg for m in moenstre for leg in m["legs"]]
        if not any(leg.get("transportSubmode") == "railReplacementBus" for leg in legs):
            return None
        situasjoner: dict[str, dict] = {}
        for leg in legs:
            for sit in leg.get("situations") or []:
                situasjoner.setdefault(sit.get("id") or str(sit.get("summary")), sit)
        return list(situasjoner.values())

    async def bussreiser(self, fra: str, til: str, antall: int = 12,
                         tid: datetime | None = None, vindu: int = 240) -> list[list[dict]]:
        """Reiser med buss for tog på minst én del, som lister av «legs» (gange medregnet).

        Her er bytte lov, siden det er Vy som har bestemt det: buss Sande → Drammen og R13 videre.
        Reiser med bare tog og bytte er ikke med.

        Innstilte tog tas ikke med i søket. Ellers svarer Entur med det innstilte toget i stedet
        for tog, gange og buss, når bare en del av strekningen er stengt (R12 Drammen → Hokksund
        med Mjøndalen–Vestfossen stengt: «R12 til Mjøndalen, gå 103 m, buss 09:04 videre»).
        """
        reiser = []
        for moenster in await self._reiser(fra, til, antall, tid, BUSS_FOR_TOG, vindu, med_innstilte=False):
            kjoring = [leg for leg in moenster["legs"] if leg["mode"] != "foot"]
            if (any(_er_buss_for_tog(leg) for leg in kjoring)
                    and all(leg["mode"] == "rail" or _er_buss_for_tog(leg) for leg in kjoring)):
                reiser.append(moenster["legs"])
        return reiser

    async def varsler(self, kodeomraader: list[str]) -> list[dict]:
        """Alle aktive avviksvarsler (SX) i kodeområdene, med linjene de gjelder."""
        if not kodeomraader:
            return []
        try:
            svar = await self._http.post(URL, json={"query": VARSLER, "variables": {"kodeomraader": kodeomraader}})
            svar.raise_for_status()
            data = svar.json()
        except (httpx.HTTPError, ValueError) as e:
            raise EnturFeil(f"Fikk ikke kontakt med Entur: {e}") from e
        if data.get("errors"):
            raise EnturFeil(f"Entur svarte med feil: {data['errors'][0].get('message')}")
        return data["data"]["situations"]

    async def _reiser(self, fra: str, til: str, antall: int, tid: datetime | None,
                      moduser_gql: str, vindu: int = 240, med_innstilte: bool = True) -> list[dict]:
        """Rå tripPatterns fra Entur, mellomlagret noen sekunder. `vindu` er søkevinduet i minutter."""
        noekkel = (fra, til, antall, tid.isoformat() if tid else None, moduser_gql, vindu, med_innstilte)
        # Rutetider mange timer frem endrer seg sjelden: hold dem lenger
        levetid = 600 if tid and (tid - datetime.now(tid.tzinfo)).total_seconds() > 3600 else self._cache_sekunder
        treff = self._cache.get(noekkel)
        if treff and _time.monotonic() - treff[0] < levetid:
            return treff[1]

        # Uten søkevindu velger Entur et kort vindu selv (bare tre tog fra Brakerøya). Fire timer
        # dekker listen frem til pendlervinduet slutter; antall begrenser når det går ofte.
        variabler = {"fra": fra, "til": til, "antall": antall,
                     "tid": tid.isoformat() if tid else None, "vindu": vindu}
        try:
            sporring = SPORRING.replace("MODUSER", moduser_gql)
            if not med_innstilte:
                sporring = sporring.replace("    includeRealtimeCancellations: true\n", "").replace(
                    "    includePlannedCancellations: true\n", "")
            svar = await self._http.post(URL, json={"query": sporring, "variables": variabler})
            svar.raise_for_status()
            data = svar.json()
        except (httpx.HTTPError, ValueError) as e:
            raise EnturFeil(f"Fikk ikke kontakt med Entur: {e}") from e
        if data.get("errors"):
            raise EnturFeil(f"Entur svarte med feil: {data['errors'][0].get('message')}")

        moenstre = data["data"]["trip"]["tripPatterns"]
        self._cache[noekkel] = (_time.monotonic(), moenstre)
        return moenstre

    async def sok_stasjoner(self, tekst: str, antall: int = 8) -> list[dict]:
        """Holdeplasser som passer med søketeksten, med transportmidlene som stopper der.

        Eksempel: «Majorstuen» → [{"id": "NSR:StopPlace:58381", "navn": "Majorstuen", "sted": "Oslo",
                                   "transporter": ["metro", "tram", "bus"]}]
        """
        tekst = tekst.strip()
        if len(tekst) < 2:
            return []
        noekkel = ("sok", tekst.lower(), antall)
        treff = self._cache.get(noekkel)
        if treff and _time.monotonic() - treff[0] < 3600:
            return treff[1]
        try:
            svar = await self._http.get(GEOCODER, params={
                "text": tekst, "size": antall, "layers": "venue", "lang": "no",
            })
            svar.raise_for_status()
            data = svar.json()
        except (httpx.HTTPError, ValueError) as e:
            raise EnturFeil(f"Fikk ikke søkt hos Entur: {e}") from e

        stasjoner = []
        for f in data.get("features", []):
            p = f["properties"]
            typer = {KATEGORIER[k] for k in p.get("category") or [] if k in KATEGORIER}
            if p.get("id", "").startswith("NSR:StopPlace:") and typer:
                stasjoner.append({"id": p["id"], "navn": p["name"],
                                  "sted": p.get("locality") or p.get("county"),
                                  "transporter": [m for m in MODUSER if m in typer]})
        self._cache[noekkel] = (_time.monotonic(), stasjoner)
        return stasjoner
