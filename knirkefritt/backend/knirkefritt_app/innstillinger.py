"""Innstillinger og tilstand som lagres som JSON i datamappen.

- innstillinger.json: strekninger og pendlerprofil (redigeres fra appen)
- tilstand.json: manuell overstyring og sist valgte strekning
- options.json: tilleggsvalg fra Home Assistant (bare lesing)
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime, time
from pathlib import Path

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

DATA_DIR = Path(os.environ.get("KNIRKEFRITT_DATA", "./data"))

Transport = Literal["rail", "metro", "tram", "bus", "water"]
TRANSPORT_NAVN = {"rail": "tog", "metro": "bane", "tram": "trikk", "bus": "buss", "water": "båt"}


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
    favoritt: bool | None = Field(default=None, description="Vises øverst i strekningsvelgeren")
    transport: Transport = Field(default="rail", description="Transportmiddel: tog, bane, trikk, buss eller båt")

    @property
    def par(self) -> str:
        """Lik for en strekning og motsatt retning, f.eks. «NSR:StopPlace:1|NSR:StopPlace:2».

        Andre transportmidler enn tog får det med i nøkkelen («…|metro»), så samme holdeplasser
        med bane og trikk blir to par.
        """
        return par_noekkel(self.fra, self.til, self.transport)

    @model_validator(mode="after")
    def _rask_er_ikke_tregere(self) -> "Strekning":
        if self.gangtid_rask_min is None or self.gangtid_rask_min > self.gangtid_min:
            self.gangtid_rask_min = self.gangtid_min
        return self

    @property
    def navn(self) -> str:
        return f"{self.fra_navn} → {self.til_navn}"


def par_noekkel(fra: str, til: str, transport: str = "rail") -> str:
    grunn = "|".join(sorted((fra, til)))
    return grunn if transport == "rail" else f"{grunn}|{transport}"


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
    ofte_min: int = Field(default=10, ge=0, le=60,
                          description="Går det avgang minst så ofte, vises strekningen som «går ofte». 0 = av")

    @model_validator(mode="after")
    def _gyldige_referanser(self) -> "Innstillinger":
        ider = {s.id for s in self.strekninger}
        for v in self.pendling.vinduer:
            if v.strekning not in ider:
                raise ValueError(f"Ukjent strekning «{v.strekning}» i vinduet «{v.navn}»")
        return self

    @model_validator(mode="after")
    def _favoritter(self) -> "Innstillinger":
        """En strekning og motsatt retning er favoritt sammen.

        Eldre innstillinger uten favorittfelt: strekninger som pendlerprofilen bruker, blir favoritter.
        """
        i_pendling = {self.strekning(v.strekning).par for v in self.pendling.vinduer}
        for par in {s.par for s in self.strekninger}:
            gruppe = [s for s in self.strekninger if s.par == par]
            satt = [s.favoritt for s in gruppe if s.favoritt is not None]
            fav = any(satt) if satt else par in i_pendling
            for s in gruppe:
                s.favoritt = fav
        return self

    def strekning(self, strekning_id: str) -> Strekning | None:
        return next((s for s in self.strekninger if s.id == strekning_id), None)

    def finn(self, fra: str, til: str, transport: str = "rail") -> Strekning | None:
        return next((s for s in self.strekninger
                     if s.fra == fra and s.til == til and s.transport == transport), None)


def kort_navn(navn: str) -> str:
    """«Asker stasjon» → «Asker»."""
    return re.sub(r"\s+stasjon$", "", navn.strip(), flags=re.IGNORECASE)


def _slug(tekst: str) -> str:
    tekst = tekst.lower().replace("æ", "ae").replace("ø", "o").replace("å", "a")
    tekst = unicodedata.normalize("NFKD", tekst).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", tekst).strip("-") or "strekning"


def ny_id(innst: Innstillinger, fra_navn: str, til_navn: str) -> str:
    grunn = f"{_slug(fra_navn)}-{_slug(til_navn)}"
    brukt = {s.id for s in innst.strekninger}
    kandidat, n = grunn, 2
    while kandidat in brukt:
        kandidat, n = f"{grunn}-{n}", n + 1
    return kandidat


class Stasjon(BaseModel):
    id: str
    navn: str
    gangtid_min: int = Field(default=0, ge=0, le=120)
    gangtid_rask_min: int | None = Field(default=None, ge=0, le=120)


class NyStrekning(BaseModel):
    fra: Stasjon
    til: Stasjon
    begge_retninger: bool = True
    favoritt: bool = True
    transport: Transport = "rail"


def legg_til(innst: Innstillinger, ny: NyStrekning) -> tuple[Innstillinger, str]:
    """Legger til strekningen (og motsatt retning). Returnerer innstillingene og id-en for fra → til."""
    if ny.fra.id == ny.til.id:
        raise ValueError("Fra og til må være to forskjellige stasjoner")
    fra_navn, til_navn = kort_navn(ny.fra.navn), kort_navn(ny.til.navn)
    m = ny.transport
    if innst.finn(ny.fra.id, ny.til.id, m) and (not ny.begge_retninger or innst.finn(ny.til.id, ny.fra.id, m)):
        raise ValueError(f"{fra_navn} → {til_navn} med {TRANSPORT_NAVN[m]} finnes allerede")

    kopi = innst.model_copy(deep=True)
    par = par_noekkel(ny.fra.id, ny.til.id, m)
    retninger = [(ny.fra, ny.til, fra_navn, til_navn)]
    if ny.begge_retninger:
        retninger.append((ny.til, ny.fra, til_navn, fra_navn))
    for a, b, a_navn, b_navn in retninger:
        if kopi.finn(a.id, b.id, m):
            continue
        s = Strekning(id=ny_id(kopi, a_navn, b_navn), fra=a.id, fra_navn=a_navn, til=b.id, til_navn=b_navn,
                      gangtid_min=a.gangtid_min, gangtid_rask_min=a.gangtid_rask_min, favoritt=ny.favoritt,
                      transport=m)
        kopi.strekninger.append(s)
    # Favoritt gjelder hele paret, også en retning som fantes fra før
    for s in kopi.strekninger:
        if s.par == par:
            s.favoritt = ny.favoritt
    hoved = kopi.finn(ny.fra.id, ny.til.id, m)
    return Innstillinger.model_validate(kopi.model_dump()), hoved.id


def slett(innst: Innstillinger, strekning_id: str, begge_retninger: bool = True) -> Innstillinger:
    s = innst.strekning(strekning_id)
    if not s:
        raise KeyError(strekning_id)
    borte = {x.id for x in innst.strekninger if x.id == s.id or (begge_retninger and x.par == s.par)}
    brukt = [v.navn for v in innst.pendling.vinduer if v.strekning in borte]
    if brukt:
        raise ValueError(f"{s.fra_navn} ⇄ {s.til_navn} brukes i pendlerprofilen ({', '.join(brukt)}). "
                         "Bytt strekning der først.")
    if len(borte) == len(innst.strekninger):
        raise ValueError("Du må ha minst én strekning")
    kopi = innst.model_copy(deep=True)
    kopi.strekninger = [x for x in kopi.strekninger if x.id not in borte]
    return Innstillinger.model_validate(kopi.model_dump())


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
    sist_brukt: dict[str, str] = Field(default={}, description="Sist brukte retning per par")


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
