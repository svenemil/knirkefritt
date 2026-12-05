"""Innstillinger og tilstand som lagres som JSON i datamappen.

- innstillinger.json: strekninger og pendlerprofil (redigeres fra appen)
- tilstand.json: manuell overstyring og sist valgte strekning
- options.json: tilleggsvalg fra Home Assistant (bare lesing)
"""

from __future__ import annotations

import json
import os
from datetime import datetime, time
from pathlib import Path

from pydantic import BaseModel, Field, field_validator, model_validator

DATA_DIR = Path(os.environ.get("KNIRKEFRITT_DATA", "./data"))


class Strekning(BaseModel):
    id: str
    fra: str = Field(description="NSR-ID for avgangsstasjon")
    fra_navn: str
    til: str = Field(description="NSR-ID for ankomststasjon")
    til_navn: str
    gangtid_min: int = Field(default=0, ge=0, le=120,
                             description="Minutter fra du går til du står på perrongen, i vanlig tempo")
    gangtid_rask_min: int | None = Field(default=None, ge=0, le=120,
                                         description="Minutter når du skynder deg (standard: som vanlig)")

    @model_validator(mode="after")
    def _rask_er_ikke_tregere(self) -> "Strekning":
        if self.gangtid_rask_min is None or self.gangtid_rask_min > self.gangtid_min:
            self.gangtid_rask_min = self.gangtid_min
        return self

    @property
    def navn(self) -> str:
        return f"{self.fra_navn} → {self.til_navn}"


class Tidsvindu(BaseModel):
    navn: str
    strekning: str
    fra: time
    til: time
    mine_avganger: list[str] = []

    @model_validator(mode="after")
    def _fra_foer_til(self) -> "Tidsvindu":
        if self.fra >= self.til:
            raise ValueError(f"Tidsvinduet «{self.navn}» må starte før det slutter")
        return self

    @field_validator("mine_avganger")
    @classmethod
    def _hh_mm(cls, verdier: list[str]) -> list[str]:
        for v in verdier:
            time.fromisoformat(v)  # kaster ValueError ved feil format
        return sorted(verdier)


class Pendling(BaseModel):
    vinduer: list[Tidsvindu]
    dager: list[int] = Field(default=[0, 1, 2, 3, 4], description="0 = mandag")


class Innstillinger(BaseModel):
    strekninger: list[Strekning]
    pendling: Pendling
    terskel_forsinkelse_min: int = 3

    @model_validator(mode="after")
    def _gyldige_referanser(self) -> "Innstillinger":
        ider = {s.id for s in self.strekninger}
        for v in self.pendling.vinduer:
            if v.strekning not in ider:
                raise ValueError(f"Ukjent strekning «{v.strekning}» i vinduet «{v.navn}»")
        return self

    def strekning(self, strekning_id: str) -> Strekning | None:
        return next((s for s in self.strekninger if s.id == strekning_id), None)


BRAKEROYA = "NSR:StopPlace:58830"
OSLO_S = "NSR:StopPlace:59872"

STANDARD = Innstillinger(
    strekninger=[
        Strekning(id="brakeroya-oslo", fra=BRAKEROYA, fra_navn="Brakerøya", til=OSLO_S, til_navn="Oslo S",
                  gangtid_min=18, gangtid_rask_min=11),
        Strekning(id="oslo-brakeroya", fra=OSLO_S, fra_navn="Oslo S", til=BRAKEROYA, til_navn="Brakerøya",
                  gangtid_min=12),
    ],
    pendling=Pendling(
        vinduer=[
            Tidsvindu(navn="morgen", strekning="brakeroya-oslo", fra=time(5, 0), til=time(11, 0),
                      mine_avganger=["08:08", "08:38"]),
            Tidsvindu(navn="ettermiddag", strekning="oslo-brakeroya", fra=time(11, 0), til=time(23, 59)),
        ],
    ),
)


class Overstyring(BaseModel):
    strekning: str
    gyldig_til: datetime | None = None  # None = til brukeren velger Auto igjen


class Tilstand(BaseModel):
    overstyring: Overstyring | None = None
    siste_valgte: str | None = None


def _les(fil: Path):
    try:
        return json.loads(fil.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def _skriv(fil: Path, data: BaseModel) -> None:
    fil.parent.mkdir(parents=True, exist_ok=True)
    tmp = fil.with_suffix(".tmp")
    tmp.write_text(data.model_dump_json(indent=2), encoding="utf-8")
    tmp.replace(fil)


def les_innstillinger() -> Innstillinger:
    data = _les(DATA_DIR / "innstillinger.json")
    return Innstillinger.model_validate(data) if data else STANDARD


def lagre_innstillinger(innst: Innstillinger) -> None:
    _skriv(DATA_DIR / "innstillinger.json", innst)


def les_tilstand() -> Tilstand:
    data = _les(DATA_DIR / "tilstand.json")
    return Tilstand.model_validate(data) if data else Tilstand()


def lagre_tilstand(tilstand: Tilstand) -> None:
    _skriv(DATA_DIR / "tilstand.json", tilstand)


def les_tilleggsvalg() -> dict:
    """Valg satt i Home Assistant under tilleggets «Konfigurasjon»."""
    return _les(DATA_DIR / "options.json") or {}
