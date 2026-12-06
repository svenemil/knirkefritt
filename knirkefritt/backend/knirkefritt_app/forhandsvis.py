"""Kort oppsummering av en strekning før du legger den til."""

from __future__ import annotations

from datetime import datetime
from statistics import median


def _tid(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


def oppsummer(legs: list[dict]) -> dict:
    """Linjer, hvor ofte det går, reisetid og de neste avgangene.

    Eksempel: {"direkte": True, "linjer": ["R11", "L12"], "intervall_min": 15, "reisetid_min": 35,
               "neste": ["08:04", "08:19", "08:34"]}
    """
    if not legs:
        return {"direkte": False, "linjer": [], "intervall_min": None, "reisetid_min": None, "neste": []}

    avganger = sorted(_tid(leg["fromEstimatedCall"]["aimedDepartureTime"]) for leg in legs)
    reisetider = [
        (_tid(leg["toEstimatedCall"]["aimedArrivalTime"])
         - _tid(leg["fromEstimatedCall"]["aimedDepartureTime"])).total_seconds() / 60
        for leg in legs
    ]
    mellom = [(b - a).total_seconds() / 60 for a, b in zip(avganger, avganger[1:]) if b > a]
    linjer = sorted({(leg.get("line") or {}).get("publicCode") for leg in legs} - {None})
    return {
        "direkte": True,
        "linjer": linjer,
        "intervall_min": round(median(mellom)) if mellom else None,
        "reisetid_min": round(median(reisetider)),
        "neste": [a.strftime("%H:%M") for a in avganger[:3]],
    }


def oppsummer_per_modus(legs: list[dict]) -> dict:
    """Som `oppsummer`, men én oppsummering per transportmiddel, det som går oftest først.

    Eksempel: {"direkte": True, "transporter": [{"transport": "metro", "linjer": ["1", "2", "3", "4", "5"],
               "intervall_min": 3, ...}, {"transport": "tram", ...}]}
    """
    grupper: dict[str, list[dict]] = {}
    for leg in legs:
        grupper.setdefault(leg["mode"], []).append(leg)
    transporter = [{"transport": m, **oppsummer(g)} for m, g in grupper.items()]
    transporter.sort(key=lambda o: (o["intervall_min"] or 999, o["reisetid_min"] or 999))
    return {"direkte": bool(transporter), "transporter": transporter}
