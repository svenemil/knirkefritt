"""Hvilken strekning skal vises akkurat nå?

Regler, i prioritert rekkefølge:
1. Manuell overstyring som fortsatt er gyldig.
2. Pendlerdag og innenfor et tidsvindu: vinduets strekning.
3. Pendlerdag utenfor vinduene: strekningen i neste vindu samme dag
   (kl. 04:30 vises altså morgenstrekningen).
4. Ellers (helg, kveld etter siste vindu): sist valgte strekning.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from .innstillinger import Innstillinger, Overstyring, Tidsvindu, Tilstand

Modus = Literal["auto", "manuell", "siste"]


@dataclass
class AktivStrekning:
    strekning_id: str
    modus: Modus
    vindu: str | None = None
    manuell_til: datetime | None = None


def _vinduer_i_dag(innst: Innstillinger, naa: datetime) -> list[Tidsvindu]:
    if naa.weekday() not in innst.pendling.dager:
        return []
    return sorted(innst.pendling.vinduer, key=lambda v: v.fra)


def aktiv_strekning(innst: Innstillinger, tilstand: Tilstand, naa: datetime) -> AktivStrekning:
    ov = tilstand.overstyring
    if ov and innst.strekning(ov.strekning) and (ov.gyldig_til is None or naa < ov.gyldig_til):
        return AktivStrekning(ov.strekning, "manuell", manuell_til=ov.gyldig_til)

    klokke = naa.time()
    for v in _vinduer_i_dag(innst, naa):
        if v.fra <= klokke < v.til:
            return AktivStrekning(v.strekning, "auto", vindu=v.navn)
        if klokke < v.fra:
            return AktivStrekning(v.strekning, "auto", vindu=v.navn)

    siste = tilstand.siste_valgte if innst.strekning(tilstand.siste_valgte or "") else None
    return AktivStrekning(siste or innst.strekninger[0].id, "siste")


def neste_vindusgrense(innst: Innstillinger, naa: datetime) -> datetime | None:
    """Første start eller slutt på et tidsvindu etter `naa` (inntil en uke frem)."""
    for dag in range(8):
        dato = (naa + timedelta(days=dag)).date()
        if dato.weekday() not in innst.pendling.dager:
            continue
        grenser = sorted({t for v in innst.pendling.vinduer for t in (v.fra, v.til)})
        for t in grenser:
            kandidat = datetime.combine(dato, t, tzinfo=naa.tzinfo)
            if kandidat > naa:
                return kandidat
    return None


def velg_strekning(innst: Innstillinger, tilstand: Tilstand, strekning_id: str | None,
                   naa: datetime) -> Tilstand:
    """Brukeren velger strekning manuelt. `None` betyr «Auto»."""
    if strekning_id is None:
        return tilstand.model_copy(update={"overstyring": None})
    s = innst.strekning(strekning_id)
    if not s:
        raise ValueError(f"Ukjent strekning: {strekning_id}")
    return Tilstand(
        overstyring=Overstyring(strekning=strekning_id, gyldig_til=neste_vindusgrense(innst, naa)),
        siste_valgte=strekning_id,
        sist_brukt={**tilstand.sist_brukt, s.par: strekning_id},
    )
