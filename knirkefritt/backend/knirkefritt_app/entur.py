"""Klient for Entur Journey Planner v3 (GraphQL)."""

from __future__ import annotations

import time as _time
from datetime import datetime

import httpx

URL = "https://api.entur.io/journey-planner/v3/graphql"

SPORRING = """
query Reiser($fra: String!, $til: String!, $antall: Int!, $tid: DateTime) {
  trip(
    from: {place: $fra}
    to: {place: $til}
    dateTime: $tid
    numTripPatterns: $antall
    modes: {transportModes: [{transportMode: rail}]}
    includeRealtimeCancellations: true
    includePlannedCancellations: true
  ) {
    tripPatterns {
      legs {
        mode
        line { publicCode }
        serviceJourney { id }
        fromEstimatedCall {
          aimedDepartureTime expectedDepartureTime realtime cancellation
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
                             tid: datetime | None = None) -> list[dict]:
        """Reiser uten bytte, som liste av «legs» (ett tog per reise)."""
        noekkel = (fra, til, antall, tid.isoformat() if tid else None)
        treff = self._cache.get(noekkel)
        if treff and _time.monotonic() - treff[0] < self._cache_sekunder:
            return treff[1]

        variabler = {"fra": fra, "til": til, "antall": antall,
                     "tid": tid.isoformat() if tid else None}
        try:
            svar = await self._http.post(URL, json={"query": SPORRING, "variables": variabler})
            svar.raise_for_status()
            data = svar.json()
        except (httpx.HTTPError, ValueError) as e:
            raise EnturFeil(f"Fikk ikke kontakt med Entur: {e}") from e
        if data.get("errors"):
            raise EnturFeil(f"Entur svarte med feil: {data['errors'][0].get('message')}")

        reiser = []
        for moenster in data["data"]["trip"]["tripPatterns"]:
            tog = [leg for leg in moenster["legs"] if leg["mode"] != "foot"]
            if len(tog) == 1 and tog[0]["mode"] == "rail":
                reiser.append(tog[0])

        self._cache[noekkel] = (_time.monotonic(), reiser)
        return reiser
